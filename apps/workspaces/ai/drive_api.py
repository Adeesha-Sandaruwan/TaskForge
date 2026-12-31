import re

import requests

from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from apps.automations.secrets import unseal
from apps.workspaces.models import (
    GoogleDriveConnection,
    GoogleDriveCredential,
)

from .drive_oauth import (
    DRIVE_API_URL,
    GoogleDriveError,
    GoogleDriveAuthError,
    request_tokens,
    save_credentials,
)


FOLDER_MIME = "application/vnd.google-apps.folder"

SUPPORTED_MIME_TYPES = {
    "application/vnd.google-apps.document",
    "text/plain",
    "text/markdown",
    "text/x-markdown",
    "text/csv",
    "application/csv",
    "text/tab-separated-values",
}

FILE_FIELDS = (
    "id,name,mimeType,trashed,modifiedTime,"
    "owners(displayName,emailAddress),"
    "parents,webViewLink,size,"
    "capabilities(canDownload)"
)


class DriveAPIError(GoogleDriveError):

    def __init__(self, message, status_code=0):
        super().__init__(message)
        self.status_code = status_code


def valid_file_id(file_id):
    return (
        isinstance(file_id, str)
        and re.fullmatch(
            r"[A-Za-z0-9_-]{1,255}",
            file_id,
        ) is not None
    )


def file_kind(metadata):
    mime_type = metadata.get("mimeType")

    if mime_type == FOLDER_MIME:
        return "folder"

    if mime_type in SUPPORTED_MIME_TYPES:
        return "file"

    return "unsupported"


@sensitive_variables()
def get_access_token(connection, force_refresh=False):
    # Call within a transaction holding the connection row lock.
    if connection.status != GoogleDriveConnection.Status.CONNECTED:
        raise GoogleDriveError(
            "Google Drive is not connected."
        )

    credential = GoogleDriveCredential.objects.filter(
        connection=connection
    ).first()

    if not credential:
        raise GoogleDriveAuthError(
            "Google Drive credentials are missing. Please reconnect."
        )

    try:
        tokens = unseal(credential.ciphertext)
    except ImproperlyConfigured:
        raise GoogleDriveError(
            "Unable to read stored credentials."
        ) from None

    if not isinstance(tokens, dict):
        raise GoogleDriveError(
            "Stored credentials are invalid."
        )

    if (
        not force_refresh
        and credential.expires_at
        and credential.expires_at > timezone.now()
        and tokens.get("access_token")
    ):
        return tokens["access_token"]

    refresh_token = tokens.get("refresh_token")

    if not refresh_token:
        raise GoogleDriveAuthError(
            "Refresh credentials are missing. Please reconnect."
        )

    fresh_tokens = request_tokens({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    })

    fresh_tokens["refresh_token"] = (
        fresh_tokens.get("refresh_token")
        or refresh_token
    )

    save_credentials(connection, fresh_tokens)

    return fresh_tokens["access_token"]


@sensitive_variables()
def _get_json(access_token, path, params):
    try:
        response = requests.get(
            f"{DRIVE_API_URL}{path}",
            headers={
                "Authorization": f"Bearer {access_token}"
            },
            params=params,
            timeout=(5, 20),
            allow_redirects=False,
        )

    except requests.RequestException:
        raise DriveAPIError(
            "Unable to contact Google Drive."
        ) from None

    if response.status_code == 401:
        raise GoogleDriveAuthError(
            "Google Drive authorization expired."
        )

    if response.status_code != 200:
        errors = {
            403: "Google Drive permission denied.",
            404: "The Drive file is missing or unavailable.",
            429: "Google Drive rate limit reached.",
        }

        try:
            reasons = {
                item.get("reason")
                for item in response.json()
                .get("error", {})
                .get("errors", [])
            }
        except (ValueError, TypeError, AttributeError):
            reasons = set()

        if reasons & {
            "rateLimitExceeded",
            "userRateLimitExceeded",
            "downloadQuotaExceeded",
        }:
            raise DriveAPIError(
                "Google Drive rate limit reached.",
                429,
            )

        raise DriveAPIError(
            errors.get(
                response.status_code,
                "Google Drive request failed.",
            ),
            response.status_code,
        )

    try:
        result = response.json()
    except ValueError:
        raise DriveAPIError(
            "Invalid response from Google Drive."
        ) from None

    if not isinstance(result, dict):
        raise DriveAPIError(
            "Unexpected Google Drive response."
        )

    return result


@sensitive_variables()
def drive_get_json(connection, path, params):
    token = get_access_token(connection)

    try:
        return _get_json(token, path, params)

    except GoogleDriveAuthError:
        token = get_access_token(
            connection,
            force_refresh=True,
        )

        return _get_json(token, path, params)


def list_drive_files(
    connection,
    page_token="",
    parent_id=None,
    search="",
):
    filters = ["trashed = false"]

    if parent_id:
        if not valid_file_id(parent_id):
            raise DriveAPIError("Invalid folder ID.")

        filters.append(
            f"'{parent_id}' in parents"
        )

    if search:
        term = (
            search[:100]
            .replace("\\", "\\\\")
            .replace("'", "\\'")
        )

        filters.append(
            f"name contains '{term}'"
        )

    params = {
        "q": " and ".join(filters),
        "spaces": "drive",
        "corpora": "user",
        "pageSize": 100,
        "orderBy": "name",
        "fields": (
            f"nextPageToken,incompleteSearch,"
            f"files({FILE_FIELDS})"
        ),
        "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
    }

    if page_token:
        params["pageToken"] = page_token

    result = drive_get_json(
        connection,
        "/files",
        params,
    )

    if result.get("incompleteSearch"):
        raise DriveAPIError(
            "Google returned incomplete file results."
        )

    return result


def get_file_metadata(connection, file_id):
    if not valid_file_id(file_id):
        raise DriveAPIError("Invalid Google Drive file ID.")

    metadata = drive_get_json(
        connection,
        f"/files/{file_id}",
        {
            "fields": FILE_FIELDS,
            "supportsAllDrives": "true",
        },
    )

    if metadata.get("trashed"):
        raise DriveAPIError(
            "This Google Drive file has been deleted.",
            404,
        )

    return metadata