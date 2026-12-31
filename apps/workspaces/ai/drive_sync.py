import time
from collections import deque

from .drive_api import (
    DriveAPIError,
    FOLDER_MIME,
    file_kind,
    get_file_metadata,
    list_drive_files,
    valid_file_id,
)


MAX_SELECTED_ROOTS = 25
MAX_DISCOVERY_ITEMS = 200
MAX_FOLDER_PAGES = 50
SYNC_TIME_LIMIT_SECONDS = 90


def check_sync_deadline(deadline):
    if time.monotonic() >= deadline:
        raise DriveAPIError(
            "Synchronization time limit reached. "
            "Select fewer sources and try again."
        )


def discover_sync_files(connection, deadline=None):
    """
    Discover files reachable through active workspace selections.

    Call while holding the workspace connection row lock.
    This function retrieves metadata only.
    """

    if deadline is None:
        deadline = (
            time.monotonic() + SYNC_TIME_LIMIT_SECONDS
        )

    selections = list(
        connection.selections.filter(
            active=True
        ).values(
            "remote_id",
            "name",
            "kind",
        )[:MAX_SELECTED_ROOTS + 1]
    )

    if not selections:
        raise DriveAPIError(
            "Select at least one Google Drive source first."
        )

    if len(selections) > MAX_SELECTED_ROOTS:
        raise DriveAPIError(
            "Select no more than 25 sources per sync."
        )

    selected_ids = {
        selection["remote_id"]
        for selection in selections
    }

    pending = deque()

    files = {}
    failures = {}

    scanned_ids = set()
    folder_ids = set()

    page_count = 0
    discovered_count = len(selections)

    # Resolve the selected roots using server-side credentials.
    for selection in selections:

        check_sync_deadline(deadline)

        remote_id = selection["remote_id"]

        try:
            metadata = get_file_metadata(
                connection,
                remote_id,
            )

            if metadata.get("id") != remote_id:
                raise DriveAPIError(
                    "Unexpected Google Drive file ID."
                )

            pending.append(metadata)

        except DriveAPIError as exc:

            if exc.status_code not in {403, 404}:
                raise

            failures[remote_id] = {
                "metadata": {
                    "id": remote_id,
                    "name": selection["name"],
                    "mimeType": (
                        FOLDER_MIME
                        if selection["kind"] == "folder"
                        else ""
                    ),
                },
                "error": str(exc),
            }

    # Traverse folders and their child folders.
    while pending:

        check_sync_deadline(deadline)

        metadata = pending.popleft()

        remote_id = metadata.get("id")

        if not valid_file_id(remote_id):
            raise DriveAPIError(
                "Google Drive returned invalid file metadata."
            )

        if remote_id in scanned_ids:
            continue

        scanned_ids.add(remote_id)

        if len(scanned_ids) > MAX_DISCOVERY_ITEMS:
            raise DriveAPIError(
                "Too many Drive items. "
                "Select a smaller folder."
            )

        if file_kind(metadata) != "folder":

            # Keep unsupported formats too, so that the sync
            # engine can record a clear unsupported status.
            files[remote_id] = metadata
            continue

        children = []
        page_token = ""

        seen_page_tokens = set()

        try:
            while True:

                check_sync_deadline(deadline)

                page_count += 1

                if page_count > MAX_FOLDER_PAGES:
                    raise DriveAPIError(
                        "Folder browsing limit reached. "
                        "Select fewer folders."
                    )

                result = list_drive_files(
                    connection,
                    page_token=page_token,
                    parent_id=remote_id,
                )

                page_files = result.get("files", [])

                if not isinstance(page_files, list):
                    raise DriveAPIError(
                        "Invalid Google Drive folder response."
                    )

                for child in page_files:

                    discovered_count += 1

                    if discovered_count > MAX_DISCOVERY_ITEMS:
                        raise DriveAPIError(
                            "Folder contains too many items. "
                            "Select a smaller folder."
                        )

                    if not valid_file_id(child.get("id")):
                        raise DriveAPIError(
                            "Invalid child file ID."
                        )

                    if child.get("trashed"):
                        continue

                    if remote_id not in (
                        child.get("parents") or []
                    ):
                        # Do not import items outside the folder.
                        continue

                    children.append(child)

                next_token = result.get("nextPageToken")

                if not next_token:
                    break

                if next_token in seen_page_tokens:
                    raise DriveAPIError(
                        "Google Drive returned repeated pages."
                    )

                seen_page_tokens.add(next_token)
                page_token = next_token

        except DriveAPIError as exc:

            if exc.status_code not in {403, 404}:
                raise

            failures[remote_id] = {
                "metadata": metadata,
                "error": str(exc),
            }

            # Do not trust an incomplete folder scan.
            continue

        folder_ids.add(remote_id)

        pending.extend(children)

    return {
        "files": files,
        "folder_ids": folder_ids,
        "selected_ids": selected_ids,
        "failures": failures,
    }