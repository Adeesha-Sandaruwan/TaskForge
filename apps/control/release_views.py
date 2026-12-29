from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from apps.automations.models import Workflow
from apps.operations.dashboard_views import membership
from apps.workspaces.views import require_manager
from .forms import ScheduleForm
from .models import Environment, Release, Schedule
from .releases import audit, propose_release, review_release
from .scheduling import next_slot


@login_required
@never_cache
def releases(request):
    member = membership(request)
    ws = member.workspace
    if request.method == "POST":
        require_manager(member)
        action = request.POST.get("action")
        try:
            if action == "initialize":
                for kind in ("development","staging","production"):
                    Environment.objects.get_or_create(workspace=ws, kind=kind, defaults={"name":kind.title()})
                audit(ws, request.user, "environment.initialized", ws.name)
            elif action == "toggle":
                env = get_object_or_404(Environment, pk=request.POST.get("environment"), workspace=ws)
                env.enabled = not env.enabled
                env.save(update_fields=["enabled"])
                audit(ws, request.user, "environment.toggled", env.name, enabled=env.enabled)
            elif action in ("propose","rollback"):
                env = get_object_or_404(Environment, pk=request.POST.get("environment"), workspace=ws)
                workflow = get_object_or_404(Workflow, pk=request.POST.get("workflow"), workspace=ws)
                summary = request.POST.get("summary","").strip()
                if not summary: raise ValidationError("Enter a release summary.")
                previous = get_object_or_404(Release, pk=request.POST.get("release"), environment=env, workflow=workflow) if action == "rollback" else None
                propose_release(env, workflow, request.user, summary, previous)
            elif action in ("approve","reject"):
                reason = request.POST.get("reason","").strip()
                get_object_or_404(Release, pk=request.POST.get("release"), environment__workspace=ws)
                review_release(int(request.POST["release"]), ws, request.user, action == "approve", reason)
            else: raise ValidationError("Unknown action.")
            messages.success(request, "Environment settings updated.")
        except ValidationError as exc: messages.error(request, exc.messages[0])
        return redirect("control_releases")
    return render(request, "control/releases.html", {"current":member,
        "environments":ws.environments.all(), "workflows":Workflow.objects.filter(workspace=ws, state="published"),
        "releases":Release.objects.filter(environment__workspace=ws).select_related("environment","workflow","proposed_by","reviewed_by")[:100]})


@login_required
@never_cache
def schedules(request, pk=None):
    member = membership(request)
    ws = member.workspace
    item = get_object_or_404(Schedule, pk=pk, workspace=ws) if pk else None
    form = ScheduleForm(instance=item, workspace=ws)
    if request.method == "POST":
        require_manager(member)
        action = request.POST.get("action")
        if action == "toggle":
            rule = get_object_or_404(Schedule, pk=request.POST.get("schedule"), workspace=ws)
            if rule.enabled:
                rule.enabled = False
            else:
                if rule.release.state != "active" or not rule.release.environment.enabled:
                    messages.error(request, "Choose an active release before enabling."); return redirect("control_schedules")
                rule.enabled = True
                rule.next_run = next_slot(rule, timezone.now())
                rule.last_error = ""
            rule.save()
            audit(ws, request.user, "schedule.toggled", rule.name, enabled=rule.enabled)
            return redirect("control_schedules")
        form = ScheduleForm(request.POST, instance=item, workspace=ws)
        if form.is_valid():
            rule = form.save(commit=False)
            rule.workspace, rule.owner, rule.enabled = ws, request.user, False
            rule.next_run = next_slot(rule, timezone.now())
            rule.last_error = ""
            rule.save()
            audit(ws, request.user, "schedule.saved", rule.name)
            messages.success(request, "Schedule saved. Enable it when ready.")
            return redirect("control_schedules")
    return render(request, "control/schedules.html", {"current":member, "form":form, "editing":item,
        "schedules":ws.schedules.select_related("release__workflow","release__environment").order_by("name")})

