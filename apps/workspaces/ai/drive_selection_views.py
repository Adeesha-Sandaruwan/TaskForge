import secrets
import time
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from apps.workspaces.models import (
    AuditEvent,
    GoogleDriveConnection,
    GoogleDriveCredential,
    GoogleDriveFile,
    GoogleDriveSelection,
    KnowledgeDocument,
)

from .drive_views import _manager, _disable_sources

from .drive_oauth import (
    GoogleDriveError,
    GoogleDriveAuthError,
)

from .drive_api import (
    list_drive_files,
    get_file_metadata,
    file_kind,
    valid_file_id,
)


CURSOR_SESSION_KEY = "drive_browser_cursors"


def _browser_url(folder="", search="", cursor=""):
    params = {}

    if folder:
        params["folder"] = folder

    if search:
        params["q"] = search

    if cursor:
        params["cursor"] = cursor

    url = reverse("drive_files")

    if params:
        url += "?" + urlencode(params)

    return url


def _locked_connection(member):
    return (
        GoogleDriveConnection.objects
        .select_for_update()
        .filter(
            workspace_id=member.workspace_id,
            status=GoogleDriveConnection.Status.CONNECTED,
        )
        .first()
    )


def _require_reconnect(connection, user):
    GoogleDriveCredential.objects.filter(
        connection=connection
    ).delete()

    _disable_sources(connection)

    connection.status = (
        GoogleDriveConnection.Status.REAUTH_REQUIRED
    )

    connection.last_error = (
        "Google Drive authorization expired or was revoked. "
        "Please reconnect."
    )

    connection.save()

    AuditEvent.objects.create(
        workspace_id=connection.workspace_id,
        actor=user,
        action="ai.drive_reauth_required",
        target=f"drive:{connection.pk}",
    )


def _save_cursor(request, connection, folder, search, token):
    cursor = secrets.token_urlsafe(24)

    entries = request.session.get(CURSOR_SESSION_KEY, {})

    entries[cursor] = {
        "connection_id": connection.pk,
        "workspace_id": connection.workspace_id,
        "version": connection.updated_at.isoformat(),
        "folder": folder,
        "search": search,
        "page_token": token,
        "created_at": int(time.time()),
    }

    request.session[CURSOR_SESSION_KEY] = dict(
        list(entries.items())[-10:]
    )

    return cursor


def _read_cursor(request, connection, folder, search, cursor):
    entries = request.session.get(CURSOR_SESSION_KEY, {})
    entry = entries.get(cursor)

    if not entry:
        return None

    if (
        entry["connection_id"] != connection.pk
        or entry["workspace_id"] != connection.workspace_id
        or entry["version"] != connection.updated_at.isoformat()
        or entry["folder"] != folder
        or entry["search"] != search
        or not 0 <= (
            int(time.time()) - entry["created_at"]
        ) <= 600
    ):
        return None

    return entry["page_token"]


def _file_row(metadata, selected_ids):
    remote_id = metadata.get("id")

    if not valid_file_id(remote_id):
        return None

    kind = file_kind(metadata)

    owners = metadata.get("owners") or []
    owner = owners[0] if owners else {}

    capabilities = metadata.get("capabilities") or {}

    selectable = (
        kind == "folder"
        or (
            kind == "file"
            and capabilities.get("canDownload") is not False
        )
    )

    return {
        "id": remote_id,
        "name": metadata.get("name") or "Untitled",
        "kind": kind,
        "mime_type": metadata.get("mimeType", ""),
        "owner": (
            owner.get("displayName")
            or owner.get("emailAddress")
            or "Not available"
        ),
        "selected": remote_id in selected_ids,
        "selectable": selectable,
    }


@login_required
@require_GET
@never_cache
def drive_files(request):
    member = _manager(request)

    search = request.GET.get("q", "").strip()[:100]
    folder = request.GET.get("folder", "")
    cursor = request.GET.get("cursor", "")

    if folder and not valid_file_id(folder):
        messages.error(request, "Invalid folder.")
        return redirect("drive_files")

    with transaction.atomic():
        connection = _locked_connection(member)

        if not connection:
            messages.warning(
                request,
                "Connect Google Drive first.",
            )
            return redirect("ai_knowledge")

        selections = list(
            GoogleDriveSelection.objects.filter(
                connection=connection,
                active=True,
            ).order_by("name").values(
                "remote_id",
                "name",
                "kind",
            )
        )

        selected_ids = {
            item["remote_id"]
            for item in selections
        }

        files = []
        next_url = None
        folder_name = "All Drive files"
        page_token = ""
        load_failed = False

        if cursor:
            page_token = _read_cursor(
                request,
                connection,
                folder,
                search,
                cursor,
            )

            if page_token is None:
                messages.warning(
                    request,
                    "File page expired. Please browse again.",
                )

                return redirect(
                    _browser_url(folder, search)
                )

        try:
            if folder:
                metadata = get_file_metadata(
                    connection,
                    folder,
                )

                if file_kind(metadata) != "folder":
                    raise GoogleDriveError(
                        "This item is not a folder."
                    )

                folder_name = metadata.get(
                    "name",
                    "Google Drive folder",
                )

            result = list_drive_files(
                connection,
                page_token=page_token,
                parent_id=folder or None,
                search=search,
            )

            for metadata in result.get("files", []):
                row = _file_row(
                    metadata,
                    selected_ids,
                )

                if row:
                    files.append(row)

            next_token = result.get("nextPageToken")

            if next_token:
                next_cursor = _save_cursor(
                    request,
                    connection,
                    folder,
                    search,
                    next_token,
                )

                next_url = _browser_url(
                    folder,
                    search,
                    next_cursor,
                )

        except GoogleDriveAuthError:
            _require_reconnect(
                connection,
                request.user,
            )

            messages.error(
                request,
                "Google Drive access expired. Please reconnect.",
            )

            return redirect("ai_knowledge")

        except GoogleDriveError as exc:
            load_failed = True
            messages.error(request, str(exc))

        except ImproperlyConfigured:
            load_failed = True

            messages.error(
                request,
                "Google Drive configuration is incomplete.",
            )

        context = {
            "current": member,
            "connection_id": connection.pk,
            "files": files,
            "selections": selections,
            "folder_id": folder,
            "folder_name": folder_name,
            "search": search,
            "next_url": next_url,
            "load_failed": load_failed,
        }

    return render(
        request,
        "ai/drive_files.html",
        context,
    )


@login_required
@require_POST
@never_cache
def drive_selection(request):
    member = _manager(request)

    action = request.POST.get("action")
    remote_id = request.POST.get("remote_id", "")

    folder = request.POST.get("folder", "")
    search = request.POST.get("q", "").strip()[:100]

    if folder and not valid_file_id(folder):
        folder = ""

    return_url = _browser_url(folder, search)

    if (
        action not in {"select", "remove"}
        or not valid_file_id(remote_id)
    ):
        messages.error(
            request,
            "Invalid Google Drive selection.",
        )

        return redirect(return_url)

    with transaction.atomic():
        connection = _locked_connection(member)

        if not connection:
            messages.warning(
                request,
                "Connect Google Drive first.",
            )

            return redirect("ai_knowledge")

        if request.POST.get("connection_id") != str(
            connection.pk
        ):
            messages.error(
                request,
                "Workspace connection has changed.",
            )

            return redirect("drive_files")

        if action == "select":

            try:
                metadata = get_file_metadata(
                    connection,
                    remote_id,
                )

                if metadata.get("id") != remote_id:
                    raise GoogleDriveError(
                        "Invalid Google Drive file."
                    )

                kind = file_kind(metadata)

                if kind == "unsupported":
                    raise GoogleDriveError(
                        "This file format is not supported."
                    )

                capabilities = (
                    metadata.get("capabilities") or {}
                )

                if (
                    kind == "file"
                    and capabilities.get("canDownload") is False
                ):
                    raise GoogleDriveError(
                        "Downloading this file is restricted."
                    )

            except GoogleDriveAuthError:
                _require_reconnect(
                    connection,
                    request.user,
                )

                messages.error(
                    request,
                    "Google Drive access expired. Please reconnect.",
                )

                return redirect("ai_knowledge")

            except GoogleDriveError as exc:
                messages.error(request, str(exc))
                return redirect(return_url)

            except ImproperlyConfigured:
                messages.error(
                    request,
                    "Google Drive configuration is incomplete.",
                )

                return redirect(return_url)

            selection, _ = (
                GoogleDriveSelection.objects.update_or_create(
                    connection=connection,
                    remote_id=remote_id,
                    defaults={
                        "name": (
                            metadata.get("name")
                            or "Untitled"
                        )[:255],
                        "kind": kind,
                        "active": True,
                        "selected_by": request.user,
                    },
                )
            )

            AuditEvent.objects.create(
                workspace_id=member.workspace_id,
                actor=request.user,
                action="ai.drive_source_selected",
                target=f"drive-selection:{selection.pk}",
                details={"kind": kind},
            )

            messages.success(
                request,
                "Google Drive source selected.",
            )

        else:
            selection = GoogleDriveSelection.objects.filter(
                connection=connection,
                remote_id=remote_id,
                active=True,
            ).first()

            if not selection:
                messages.warning(
                    request,
                    "Source is not selected.",
                )

                return redirect(return_url)

            selection.active = False
            selection.save(update_fields=["active"])

            # Fail closed until the next complete synchronization.
            connection.files.update(
                status=GoogleDriveFile.Status.UNAVAILABLE,
                last_error="Source selection changed. Sync again.",
            )

            KnowledgeDocument.objects.filter(
                workspace_id=member.workspace_id,
                drive_source__connection=connection,
            ).update(approved_for_ai=False)

            AuditEvent.objects.create(
                workspace_id=member.workspace_id,
                actor=request.user,
                action="ai.drive_source_removed",
                target=f"drive-selection:{selection.pk}",
            )

            messages.success(
                request,
                "Google Drive source removed.",
            )

        connection.save(update_fields=["updated_at"])

    return redirect(return_url)