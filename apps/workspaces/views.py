import csv
import io
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import json
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from .models import AuditEvent, BusinessProcess, ImportBatch, Invitation, Membership, ProcessVersion, Workspace


def active_workspace(request):
    qs = Membership.objects.filter(user=request.user).select_related("workspace")
    selected = request.session.get("workspace_id")
    membership = qs.filter(workspace_id=selected).first() if selected else None
    return membership or qs.order_by("workspace__name").first()

def require_manager(membership):
    if not membership or not membership.can_manage:
        raise PermissionDenied

@login_required
def dashboard(request):
    memberships = Membership.objects.filter(user=request.user).select_related("workspace").order_by("workspace__name")
    current = active_workspace(request)
    from apps.automations.summary import dashboard_summary
    context={"memberships": memberships, "current": current, "team": current.workspace.memberships.select_related("user") if current else [], "activity": current.workspace.audit_events.select_related("actor")[:5] if current else []}
    if current:
        ws = current.workspace
        context.update(dashboard_summary(ws))
        context["process_count"] = ws.processes.count()
        context["opportunity_count"] = ws.opportunities.count()
        checks = [
            bool(ws.name),
            bool(ws.industry),
            bool(ws.company_size),
            bool(ws.regions),
            bool(ws.working_hours),
            bool(ws.business_goals),
            context["process_count"] > 0,
            len(context["team"]) > 1,
        ]
        done = sum(checks)
        context["setup_progress"] = int(round((done / len(checks)) * 100)) if checks else 0
        context["setup_done"] = done
        context["setup_total"] = len(checks)
    return render(request, "workspaces/dashboard.html", context)

@login_required
def switch_workspace(request, workspace_id):
    if request.method != "POST":
        return HttpResponseBadRequest("POST required")
    membership = get_object_or_404(Membership, user=request.user, workspace_id=workspace_id)
    request.session["workspace_id"] = membership.workspace_id
    request.session["brand_color"] = membership.workspace.brand_color
    return redirect("workspace_dashboard")


@login_required
@require_http_methods(["GET", "POST"])
def create_workspace(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        industry = request.POST.get("industry", "").strip()
        if not name or len(name) > 160:
            messages.error(request, "Enter a workspace name under 160 characters.")
        else:
            with transaction.atomic():
                workspace = Workspace.objects.create(name=name, industry=industry[:120])
                Membership.objects.create(workspace=workspace, user=request.user, role=Membership.Role.OWNER)
            request.session["workspace_id"] = workspace.pk
            request.session["brand_color"] = workspace.brand_color
            return redirect("workspace_profile")
    return render(request, "workspaces/create.html")

@login_required
@require_http_methods(["POST"])
def update_member(request, membership_id):
    current = active_workspace(request)
    require_manager(current)
    target = get_object_or_404(Membership, pk=membership_id, workspace=current.workspace)
    action = request.POST.get("action")
    if action == "team":
        target.team=request.POST.get("team", "").strip()[:120];target.save(update_fields=["team"])
        AuditEvent.objects.create(workspace=current.workspace,actor=request.user,action="team.group_changed",target=target.user.email,details={"team":target.team})
        messages.success(request,"Team assignment updated.")
    elif target.role == Membership.Role.OWNER:
        messages.error(request, "The workspace owner cannot be changed here.")
    elif action == "remove":
        AuditEvent.objects.create(workspace=current.workspace, actor=request.user, action="team.member_removed", target=target.user.email)
        target.delete()
        messages.success(request, "Workspace access removed.")
    elif action == "role":
        role = request.POST.get("role")
        if role in {Membership.Role.ADMIN, Membership.Role.MEMBER, Membership.Role.VIEWER}:
            target.role = role
            target.save(update_fields=["role"])
            AuditEvent.objects.create(workspace=current.workspace, actor=request.user, action="team.role_changed", target=target.user.email, details={"role": role})
            messages.success(request, "Team role updated.")
        else:
            messages.error(request, "Choose a valid role.")
    return redirect("workspace_invite")

@login_required
@require_http_methods(["GET", "POST"])
def profile(request):
    membership = active_workspace(request)
    require_manager(membership)
    workspace = membership.workspace
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        brand = request.POST.get("brand_color", "#4f7cff")
        if not name or len(name) > 160:
            messages.error(request, "Enter a workspace name under 160 characters.")
        elif not re.fullmatch(r"#[0-9A-Fa-f]{6}", brand):
            messages.error(request, "Choose a valid six-digit brand color.")
        else:
            timezone_name = request.POST.get("timezone", "UTC")[:64]
            try:
                ZoneInfo(timezone_name)
            except ZoneInfoNotFoundError:
                messages.error(request, "Choose a valid IANA timezone such as Asia/Colombo.")
                return render(request, "workspaces/profile.html", {"workspace": workspace, "sizes": Workspace.Size.choices})
            workspace.name = name
            workspace.industry = request.POST.get("industry", "").strip()[:120]
            if request.POST.get("currency_code") in {"LKR", "USD", "EUR", "GBP", "AUD"}:
                workspace.currency_code = request.POST["currency_code"]
            workspace.company_size = request.POST.get("company_size", "")
            workspace.regions = [x.strip() for x in request.POST.get("regions", "").split(",") if x.strip()][:30]
            workspace.working_hours = request.POST.get("working_hours", "").strip()[:120]
            workspace.languages = [x.strip() for x in request.POST.getlist("languages") if x in {"en", "si"}]
            workspace.business_goals = [x.strip() for x in request.POST.get("business_goals", "").splitlines() if x.strip()][:20]
            workspace.timezone = timezone_name
            workspace.brand_color = brand
            workspace.onboarding_complete = bool(workspace.industry and workspace.company_size and workspace.regions and workspace.business_goals)
            workspace.save()
            request.session["brand_color"] = brand
            AuditEvent.objects.create(workspace=workspace, actor=request.user, action="workspace.profile_updated")
            messages.success(request, "Company profile saved.")
            return redirect("workspace_profile")
    return render(request, "workspaces/profile.html", {"workspace": workspace, "sizes": Workspace.Size.choices})

@login_required
@require_http_methods(["GET", "POST"])
def invite_member(request):
    membership = active_workspace(request)
    require_manager(membership)
    invitation = None
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        role = request.POST.get("role", Membership.Role.MEMBER)
        if role not in {Membership.Role.ADMIN, Membership.Role.MEMBER, Membership.Role.VIEWER}:
            messages.error(request, "Choose a valid team role.")
        elif Membership.objects.filter(workspace=membership.workspace, user__email__iexact=email).exists():
            messages.error(request, "That person is already in this workspace.")
        elif not email:
            messages.error(request, "Enter an email address.")
        else:
            invitation, created = Invitation.objects.get_or_create(workspace=membership.workspace, email=email, accepted_at__isnull=True, defaults={"role": role, "invited_by": request.user, "expires_at": timezone.now() + timedelta(days=7)})
            if created:
                AuditEvent.objects.create(workspace=membership.workspace, actor=request.user, action="team.invitation_created", target=email, details={"role": role})
            messages.success(request, "Invitation link created. Share it with your teammate.")
    return render(request, "workspaces/invite.html", {"roles": Membership.Role.choices, "invitation": invitation, "invitations": membership.workspace.invitations.filter(accepted_at__isnull=True).order_by("-created_at"), "current": membership, "team": membership.workspace.memberships.select_related("user")})

@login_required
@require_http_methods(["GET", "POST"])
def accept_invitation(request, token):
    invitation = get_object_or_404(Invitation.objects.select_related("workspace"), token=token)
    if request.user.email.casefold() != invitation.email.casefold():
        return render(request, "workspaces/invitation_error.html", status=403)
    if not invitation.is_usable:
        return render(request, "workspaces/invitation_error.html", {"expired": True}, status=410)
    if request.method == "POST":
        with transaction.atomic():
            Membership.objects.get_or_create(workspace=invitation.workspace, user=request.user, defaults={"role": invitation.role})
            invitation.accepted_at = timezone.now()
            invitation.save(update_fields=["accepted_at"])
            AuditEvent.objects.create(workspace=invitation.workspace, actor=request.user, action="team.invitation_accepted", target=request.user.email)
        request.session["workspace_id"] = invitation.workspace_id
        return redirect("workspace_dashboard")
    return render(request, "workspaces/accept_invitation.html", {"invitation": invitation})

@login_required
def sample_csv(request):
    from django.conf import settings
    return FileResponse(open(settings.BASE_DIR / "samples" / "business_processes.csv", "rb"), as_attachment=True, filename="business_processes_sample.csv", content_type="text/csv")

@login_required
@require_http_methods(["GET", "POST"])
def import_csv(request):
    membership = active_workspace(request)
    require_manager(membership)
    batch = None
    if request.method == "POST":
        upload = request.FILES.get("file")
        target = request.POST.get("target", ImportBatch.Target.BUSINESS_DATA)
        if target not in {ImportBatch.Target.BUSINESS_DATA, ImportBatch.Target.PROCESS_CATALOG}:
            target = ImportBatch.Target.BUSINESS_DATA
        extension = upload.name.rsplit(".", 1)[-1].lower() if upload and "." in upload.name else ""
        if not upload or upload.size > 2 * 1024 * 1024 or extension not in {"csv", "xlsx"}:
            messages.error(request, "Choose a CSV or XLSX spreadsheet no larger than 2 MB.")
        else:
            try:
                if extension == "csv":
                    reader = csv.DictReader(io.StringIO(upload.read().decode("utf-8-sig")))
                    headers = [str(h or "").strip()[:100] for h in (reader.fieldnames or [])]
                    rows = list(reader)
                else:
                    from openpyxl import load_workbook
                    book = load_workbook(upload, read_only=True, data_only=True)
                    sheet = book.active
                    iterator = sheet.iter_rows(values_only=True)
                    headers = [str(h or "").strip()[:100] for h in next(iterator, [])]
                    rows = [dict(zip(headers, ["" if value is None else str(value) for value in values])) for values in iterator]
                    book.close()
                if not headers or len(headers) > 50 or len(rows) > 1000:
                    raise ValueError("File must have 1–50 columns and at most 1,000 rows.")
                if any(not header for header in headers):
                    raise ValueError("Every column needs a non-empty heading.")
                if len({header.casefold() for header in headers}) != len(headers):
                    raise ValueError("Column headings must be unique (ignoring letter case).")
                errors = []
                safe_rows = []
                for index, row in enumerate(rows, start=2):
                    clean = {str(k).strip().casefold(): str(v or "").strip()[:2000] for k, v in row.items() if k}
                    if not any(clean.values()):
                        errors.append({"row": index, "message": "Row is empty and will be skipped"})
                    elif target == ImportBatch.Target.PROCESS_CATALOG and not (clean.get("process_name") or clean.get("title") or clean.get("process") or clean.get("name")):
                        errors.append({"row": index, "message": "Process import needs a process_name, title, process, or name column"})
                    else:
                        safe_rows.append(clean)
                batch = ImportBatch.objects.create(workspace=membership.workspace, created_by=request.user, filename=upload.name[:255], target=target, headers=headers, preview_rows=safe_rows[:10], records=safe_rows, row_count=len(rows), valid_count=len(safe_rows), errors=errors[:100])
            except (UnicodeDecodeError, csv.Error, ValueError) as exc:
                messages.error(request, f"Could not read this CSV: {exc}")
    return render(request, "workspaces/import.html", {"batch": batch, "batches": membership.workspace.imports.order_by("-created_at")[:10]})

@login_required
@require_http_methods(["POST"])
def confirm_import(request, batch_id):
    membership = active_workspace(request)
    require_manager(membership)
    batch = get_object_or_404(ImportBatch, pk=batch_id, workspace=membership.workspace)
    if not batch.committed_at:
        with transaction.atomic():
            if batch.target == ImportBatch.Target.PROCESS_CATALOG:
                from .process_views import process_snapshot
                created = 0
                for row in batch.records:
                    title = (row.get("process_name") or row.get("title") or row.get("process") or row.get("name") or "").strip()[:180]
                    if not title or BusinessProcess.objects.filter(workspace=membership.workspace, title__iexact=title).exists():
                        continue
                    try:
                        weekly = int(row.get("weekly_volume") or ({"daily": "5", "weekly": "1", "hourly": "40"}.get(row.get("frequency", "").lower(), "0")))
                        minutes = int(row.get("manual_minutes") or row.get("minutes_per_run") or "0")
                        if min(weekly, minutes) < 0: raise ValueError
                    except ValueError:
                        batch.errors.append({"row": "?", "message": f"Skipped {title}: volume and minutes must be non-negative numbers."})
                        continue
                    team = row.get("team") or row.get("owner") or ""
                    process = BusinessProcess.objects.create(workspace=membership.workspace, title=title, purpose=row.get("purpose") or row.get("pain_points", ""), team=team[:120], systems=[x.strip() for x in (row.get("systems", "").replace(";", ",").split(",")) if x.strip()][:50], inputs=[x.strip() for x in row.get("inputs", "").split(",") if x.strip()][:50], outputs=[x.strip() for x in row.get("outputs", "").split(",") if x.strip()][:50], steps=[{"name": x.strip(), "owner": team[:120]} for x in re.split(r"[;|]", row.get("manual_steps", row.get("steps", ""))) if x.strip()][:60], weekly_volume=weekly, cycle_minutes=minutes, manual_minutes=minutes, created_by=request.user, updated_by=request.user, current_version=1)
                    ProcessVersion.objects.create(process=process, version=1, editor=request.user, snapshot=process_snapshot(process), change_note="Imported from " + batch.filename[:200])
                    created += 1
                batch.valid_count = created
            batch.committed_at = timezone.now()
            batch.save(update_fields=["committed_at", "valid_count", "errors"])
        AuditEvent.objects.create(workspace=membership.workspace, actor=request.user, action="data.import_committed", target=batch.filename, details={"rows": batch.valid_count})
        messages.success(request, f"Import saved with {batch.valid_count} valid rows for review.")
    return redirect("workspace_import")

@login_required
@require_http_methods(["POST"])
def preferences(request):
    language = request.POST.get("language")
    theme = request.POST.get("theme")
    if language in {"en", "si"}:
        request.session["language"] = language
    if theme in {"light", "dark", "system"}:
        request.session["theme"] = theme
    return redirect(request.POST.get("next") or "workspace_dashboard")
