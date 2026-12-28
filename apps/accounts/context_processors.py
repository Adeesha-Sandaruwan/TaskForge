def auth_ui(request):
    from django.conf import settings
    context = {"google_login_enabled": settings.GOOGLE_LOGIN_ENABLED}
    if getattr(request, "user", None) and request.user.is_authenticated:
        try:
            from apps.workspaces.models import Membership
            from apps.automations.models import Approval
            selected = request.session.get("workspace_id")
            qs = Membership.objects.filter(user=request.user).select_related("workspace")
            active = (qs.filter(workspace_id=selected).first() if selected else None) or qs.order_by("workspace__name").first()
            if active:
                from apps.operations.models import Notification
                context["nav_workspace"] = active.workspace
                context["nav_pending_approvals"] = Approval.objects.filter(workspace=active.workspace, state="pending").count()
                context["nav_unread_alerts"] = Notification.objects.filter(
                    workspace=active.workspace, recipient=request.user, read_at__isnull=True
                ).count()
        except Exception:
            pass
    return context

