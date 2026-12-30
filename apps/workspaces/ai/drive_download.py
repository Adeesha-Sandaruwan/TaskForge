import json
import time

import requests

from django.views.decorators.debug import sensitive_variables

from .drive_api import (
    DriveAPIError,
    get_access_token,
    valid_file_id,
    file_kind,
)

from .drive_oauth import (
    DRIVE_API_URL,
    GoogleDriveAuthError,
)


GOOGLE_DOC_MIME = "application/vnd.google-apps.document"

MAX_CONTENT_BYTES = 512 * 1024

MAX_DOWNLOAD_SECONDS = 30


class DriveUnsupportedContent(DriveAPIError):
    """File content cannot be imported."""


def _check_file_size(metadata):
    if metadata.get("mimeType") == GOOGLE_DOC_MIME:
        return

    size = metadata.get("size")

    if size is not None:
        try:
            size = int(size)
        except (ValueError, TypeError):
            return

        if size > MAX_CONTENT_BYTES:
            raise DriveUnsupportedContent(
                "File exceeds the 512 KB import limit.",
                413,
            )


def _error_status(response):
    status = response.status_code

    if status != 403:
        return status

    # Read only a bounded error response.
    data = bytearray()

    for chunk in response.iter_content(chunk_size=4096):
        data.extend(chunk)

        if len(data) > 16384:
            return status

    try:
        payload = json.loads(data)

        reasons = {
            item.get("reason")
            for item in payload
            .get("error", {})
            .get("errors", [])
        }

    except (ValueError, TypeError, AttributeError):
        return status

    if reasons & {
        "rateLimitExceeded",
        "userRateLimitExceeded",
        "downloadQuotaExceeded",
    }:
        return 429

    return status


@sensitive_variables()
def _download_bytes(access_token, path, params):
    started_at = time.monotonic()

    try:
        with requests.get(
            f"{DRIVE_API_URL}{path}",
            headers={
                "Authorization": f"Bearer {access_token}"
            },
            params=params,
            timeout=(5, 20),
            allow_redirects=False,
            stream=True,
        ) as response:

            if response.status_code == 401:
                raise GoogleDriveAuthError(
                    "Google Drive authorization expired."
                )

            if response.status_code != 200:
                status = _error_status(response)

                errors = {
                    403: "Permission to download this file was denied.",
                    404: "The file is missing or no longer accessible.",
                    429: "Google Drive rate limit reached.",
                }

                raise DriveAPIError(
                    errors.get(
                        status,
                        "Google Drive document download failed.",
                    ),
                    status,
                )

            content_length = response.headers.get(
                "Content-Length",
                "",
            )

            if (
                content_length.isdigit()
                and int(content_length) > MAX_CONTENT_BYTES
            ):
                raise DriveUnsupportedContent(
                    "File exceeds the 512 KB import limit.",
                    413,
                )

            content = bytearray()

            for chunk in response.iter_content(
                chunk_size=8192
            ):
                if (
                    time.monotonic() - started_at
                    > MAX_DOWNLOAD_SECONDS
                ):
                    raise DriveAPIError(
                        "Document download timed out."
                    )

                if not chunk:
                    continue

                if (
                    len(content) + len(chunk)
                    > MAX_CONTENT_BYTES
                ):
                    raise DriveUnsupportedContent(
                        "File exceeds the 512 KB import limit.",
                        413,
                    )

                content.extend(chunk)

            return bytes(content)

    except requests.RequestException:
        raise DriveAPIError(
            "Unable to download Google Drive document."
        ) from None


@sensitive_variables()
def download_drive_text(connection, metadata):
    """
    Download text from a previously validated selected file.

    The caller must hold the workspace connection row lock
    and verify that the file belongs to an active selection.
    """

    remote_id = metadata.get("id")
    mime_type = metadata.get("mimeType")

    if not valid_file_id(remote_id):
        raise DriveAPIError(
            "Invalid Google Drive file ID."
        )

    if metadata.get("trashed"):
        raise DriveAPIError(
            "The Google Drive file has been deleted.",
            404,
        )

    if file_kind(metadata) != "file":
        raise DriveUnsupportedContent(
            "This file format is not supported.",
            415,
        )

    capabilities = metadata.get("capabilities") or {}

    if capabilities.get("canDownload") is not True:
        raise DriveAPIError(
            "Permission to download this file is unavailable.",
            403,
        )

    _check_file_size(metadata)

    if mime_type == GOOGLE_DOC_MIME:

        path = f"/files/{remote_id}/export"

        params = {
            "mimeType": "text/plain",
        }

    else:

        path = f"/files/{remote_id}"

        params = {
            "alt": "media",
            "supportsAllDrives": "true",
        }

    access_token = get_access_token(connection)

    try:
        content = _download_bytes(
            access_token,
            path,
            params,
        )

    except GoogleDriveAuthError:

        access_token = get_access_token(
            connection,
            force_refresh=True,
        )

        content = _download_bytes(
            access_token,
            path,
            params,
        )

    try:
        text = content.decode("utf-8-sig")

    except UnicodeDecodeError:
        raise DriveUnsupportedContent(
            "The file must contain valid UTF-8 text.",
            415,
        ) from None

    if "\x00" in text:
        raise DriveUnsupportedContent(
            "Binary file content is not supported.",
            415,
        )

    if not text.strip():
        raise DriveUnsupportedContent(
            "The document does not contain readable text.",
            422,
        )

    return text