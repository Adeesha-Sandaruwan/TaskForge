import base64
import hashlib
import os
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

import requests

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from apps.automations.secrets import cipher, seal
from apps.workspaces.models import GoogleDriveCredential


DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DRIVE_API_URL = "https://www.googleapis.com/drive/v3"


class GoogleDriveError(RuntimeError):
    """Safe error message for Google Drive operations."""

class GoogleDriveAuthError(GoogleDriveError):
    """Google authorization must be renewed."""

@sensitive_variables()
def oauth_config():
    client_id = os.environ.get("GOOGLE_DRIVE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_DRIVE_CLIENT_SECRET", "").strip()
    redirect_uri = os.environ.get("GOOGLE_DRIVE_REDIRECT_URI", "").strip()

    if not all([client_id, client_secret, redirect_uri]):
        raise ImproperlyConfigured(
            "Google Drive OAuth configuration is incomplete."
        )

    parsed = urlsplit(redirect_uri)

    local_redirect = (
        settings.DEBUG
        and parsed.scheme == "http"
        and parsed.hostname in {"127.0.0.1", "localhost"}
    )

    if (
        not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path != "/workspace/ai/drive/callback/"
        or (parsed.scheme != "https" and not local_redirect)
    ):
        raise ImproperlyConfigured(
            "Google Drive redirect URI is invalid."
        )

    # Verify that the existing encryption key is valid.
    cipher()

    return client_id, client_secret, redirect_uri


@sensitive_variables()
def authorization_url(state, verifier):
    client_id, _, redirect_uri = oauth_config()

    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).decode().rstrip("=")

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": DRIVE_SCOPE,
        "access_type": "offline",
        "prompt": "consent select_account",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }

    return AUTHORIZE_URL + "?" + urlencode(params)


@sensitive_variables()
def request_tokens(fields):
    client_id, client_secret, _ = oauth_config()

    try:
        response = requests.post(
            TOKEN_URL,
            data={
                **fields,
                "client_id": client_id,
                "client_secret": client_secret,
            },
            timeout=(5, 20),
            allow_redirects=False,
        )
    except requests.RequestException:
        raise GoogleDriveError(
            "Unable to contact Google authentication service."
        ) from None

    if response.status_code != 200:
        try:
            error = response.json().get("error")
        except (ValueError, AttributeError):
            error = None

        if (
            fields.get("grant_type") == "refresh_token"
            and error == "invalid_grant"
        ):
            raise GoogleDriveAuthError(
                "Google Drive access expired or was revoked. "
                "Please reconnect."
            )

        raise GoogleDriveError(
            "Google authorization failed. Please try again."
        )

    try:
        tokens = response.json()
    except ValueError:
        raise GoogleDriveError(
            "Google returned an invalid authentication response."
        ) from None

    if not isinstance(tokens, dict) or not tokens.get("access_token"):
        raise GoogleDriveError(
            "Google did not return an access token."
        )

    granted_scope = tokens.get("scope")

    if granted_scope is not None and set(granted_scope.split()) != {
        DRIVE_SCOPE
    }:
        raise GoogleDriveError(
            "Google Drive permission does not match the required scope."
        )

    return tokens

@sensitive_variables()
def exchange_code(code, verifier):
    _, _, redirect_uri = oauth_config()

    tokens = request_tokens({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "code_verifier": verifier,
    })

    if not tokens.get("refresh_token"):
        raise GoogleDriveError(
            "Google did not provide offline access. Please reconnect."
        )

    return tokens


@sensitive_variables()
def get_drive_user(access_token):
    try:
        response = requests.get(
            f"{DRIVE_API_URL}/about",
            headers={
                "Authorization": f"Bearer {access_token}"
            },
            params={
                "fields": "user(emailAddress,permissionId,displayName)"
            },
            timeout=(5, 20),
            allow_redirects=False,
        )
    except requests.RequestException:
        raise GoogleDriveError(
            "Unable to contact Google Drive."
        ) from None

    if response.status_code != 200:
        raise GoogleDriveError(
            "Unable to retrieve Google Drive account information."
        )

    try:
        user = response.json().get("user", {})
    except (ValueError, AttributeError):
        raise GoogleDriveError(
            "Google returned invalid account information."
        ) from None

    if not isinstance(user, dict) or not user.get("permissionId"):
        raise GoogleDriveError(
            "Unable to identify the connected Google account."
        )

    return user


@sensitive_variables()
def save_credentials(connection, tokens):
    try:
        expires_in = int(tokens["expires_in"])
        access_token = tokens["access_token"]
        refresh_token = tokens["refresh_token"]

        if (
            expires_in <= 0
            or not access_token
            or not refresh_token
        ):
            raise ValueError

    except (KeyError, TypeError, ValueError):
        raise GoogleDriveError(
            "Google returned incomplete credentials."
        ) from None

    encrypted_tokens = seal({
        "access_token": access_token,
        "refresh_token": refresh_token,
    })

    expires_at = timezone.now() + timedelta(
        seconds=max(0, expires_in - 60)
    )

    GoogleDriveCredential.objects.update_or_create(
        connection=connection,
        defaults={
            "ciphertext": encrypted_tokens,
            "expires_at": expires_at,
        },
    )