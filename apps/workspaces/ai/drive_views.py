import secrets
import time

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_GET, require_POST

from apps.workspaces.models import (
    AuditEvent,
    GoogleDriveConnection,
    GoogleDriveCredential,
    GoogleDriveFile,
    KnowledgeDocument,
    Membership,
)
from apps.workspaces.views import (
    active_workspace,
    require_manager,
)

from .drive_oauth import (
    authorization_url,
    exchange_code,
    get_drive_user,
    save_credentials,
)


SESSION_KEY = "google_drive_oauth"
STATE_LIFETIME = 600


def _manager(request):
    member = active_workspace(request)

    if not member:
        raise PermissionDenied

    require_manager(member)
    return member


def _finish():
    response = redirect("ai_knowledge")
    response["Referrer-Policy"] = "no-referrer"
    return response


def _disable_sources(connection):
    connection.selections.update(active=False)

    connection.files.update(
        status=GoogleDriveFile.Status.UNAVAILABLE,
        last_error="Select and sync this source again.",
    )

    KnowledgeDocument.objects.filter(
        workspace_id=connection.workspace_id,
        drive_source__connection=connection,
    ).update(approved_for_ai=False)


@login_required
@require_POST
@never_cache
@sensitive_variables()
def drive_connect(request):
    member = _manager(request)

    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)

    try:
        url = authorization_url(state, verifier)
    except Exception:
        messages.error(
            request,
            "Google Drive OAuth is not configured correctly.",
        )
        return _finish()

    with transaction.atomic():
        connection, _ = (
            GoogleDriveConnection.objects
            .select_for_update()
            .get_or_create(workspace=member.workspace)
        )

        if connection.status == GoogleDriveConnection.Status.CONNECTED:
            messages.info(
                request,
                "Google Drive is already connected.",
            )
            return _finish()

        connection.last_error = ""
        connection.save(
            update_fields=["last_error", "updated_at"]
        )

        request.session[SESSION_KEY] = {
            "state": state,
            "verifier": verifier,
            "workspace_id": member.workspace_id,
            "user_id": request.user.pk,
            "connection_id": connection.pk,
            "version": connection.updated_at.isoformat(),
            "created_at": int(time.time()),
        }

    return redirect(url)


@require_GET
@never_cache
@sensitive_variables()
def drive_callback(request):
    if not request.user.is_authenticated:
        return HttpResponseForbidden(
            "Sign in and restart the connection."
        )

    saved = request.session.pop(SESSION_KEY, None)
    received_state = request.GET.get("state", "")

    member = active_workspace(request)

    if (
        not saved
        or not member
        or not member.can_manage
        or saved["user_id"] != request.user.pk
        or saved["workspace_id"] != member.workspace_id
        or not 0 <= (
            int(time.time()) - saved["created_at"]
        ) <= STATE_LIFETIME
        or not secrets.compare_digest(
            saved["state"].encode(),
            received_state.encode(),
        )
    ):
        return HttpResponseForbidden(
            "Invalid or expired Google Drive connection request."
        )

    connection = GoogleDriveConnection.objects.filter(
        pk=saved["connection_id"],
        workspace_id=member.workspace_id,
    ).first()

    if (
        not connection
        or connection.updated_at.isoformat() != saved["version"]
        or connection.status == GoogleDriveConnection.Status.CONNECTED
    ):
        messages.error(
            request,
            "This connection request is no longer valid.",
        )
        return _finish()

    code = request.GET.get("code")

    if request.GET.get("error") or not code:
        messages.warning(
            request,
            "Google Drive authorization was cancelled.",
        )
        return _finish()

    try:
        tokens = exchange_code(
            code,
            saved["verifier"],
        )

        google_user = get_drive_user(
            tokens["access_token"]
        )

        with transaction.atomic():
            connection = (
                GoogleDriveConnection.objects
                .select_for_update()
                .get(
                    pk=saved["connection_id"],
                    workspace_id=member.workspace_id,
                )
            )

            still_manager = Membership.objects.filter(
                workspace_id=member.workspace_id,
                user_id=request.user.pk,
                role__in=[
                    Membership.Role.OWNER,
                    Membership.Role.ADMIN,
                ],
            ).exists()

            if (
                not still_manager
                or connection.updated_at.isoformat() != saved["version"]
                or connection.status == GoogleDriveConnection.Status.CONNECTED
            ):
                messages.error(
                    request,
                    "Connection request is no longer valid.",
                )
                return _finish()

            # Reconnecting must not reactivate old selections.
            _disable_sources(connection)

            save_credentials(connection, tokens)

            connection.account_email = (
                google_user.get("emailAddress") or ""
            )[:254]

            connection.account_id = (
                google_user["permissionId"][:255]
            )

            connection.status = (
                GoogleDriveConnection.Status.CONNECTED
            )

            connection.connected_by = request.user
            connection.connected_at = timezone.now()
            connection.last_error = ""
            connection.save()

            AuditEvent.objects.create(
                workspace=member.workspace,
                actor=request.user,
                action="ai.drive_connected",
                target=f"drive:{connection.pk}",
                details={
                    "provider": "google_drive",
                },
            )

        messages.success(
            request,
            "Google Drive connected successfully.",
        )

    except Exception:
        # Never return provider responses or tokens to the browser.
        messages.error(
            request,
            "Google Drive connection failed. Please try again.",
        )

        GoogleDriveConnection.objects.filter(
            pk=saved["connection_id"],
            workspace_id=member.workspace_id,
            updated_at=connection.updated_at,
        ).update(
            last_error="Google Drive authorization failed."
        )

    return _finish()


@login_required
@require_POST
@never_cache
def drive_disconnect(request):
    member = _manager(request)

    request.session.pop(SESSION_KEY, None)

    with transaction.atomic():
        connection = (
            GoogleDriveConnection.objects
            .select_for_update()
            .filter(workspace_id=member.workspace_id)
            .first()
        )

        if not connection:
            messages.info(
                request,
                "Google Drive is not connected.",
            )
            return _finish()

        GoogleDriveCredential.objects.filter(
            connection=connection
        ).delete()

        _disable_sources(connection)

        connection.status = (
            GoogleDriveConnection.Status.DISCONNECTED
        )
        connection.last_error = ""
        connection.save()

        AuditEvent.objects.create(
            workspace=member.workspace,
            actor=request.user,
            action="ai.drive_disconnected",
            target=f"drive:{connection.pk}",
            details={
                "credentials_removed": True,
            },
        )

    messages.success(
        request,
        "Google Drive disconnected and stored credentials removed.",
    )

    return _finish()