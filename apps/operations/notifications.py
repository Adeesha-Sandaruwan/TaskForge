from django.db import transaction
from apps.workspaces.models import Membership
from .models import AlertPreference, Notification


def notify(workspace, users, kind, key, title, body, path):
    ids = set(users)
    members = Membership.objects.filter(workspace=workspace, user_id__in=ids).values_list("user_id", flat=True)
    created = 0
    for user_id in members:
        preference = AlertPreference.objects.filter(workspace=workspace, user_id=user_id).first()
        email = bool(preference and preference.email_enabled and kind in preference.kinds)
        _, new = Notification.objects.get_or_create(
            workspace=workspace, recipient_id=user_id, event_key=key,
            defaults={"kind": kind, "title": title[:180], "body": body[:600], "path": path[:300],
                      "email_state": "queued" if email else "skipped"},
        )
        created += int(new)
    return created

