import secrets
from datetime import timedelta
from urllib.parse import urlsplit
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from apps.workspaces.models import Membership
from .models import AlertPreference, Notification


def deliver_one():
    now = timezone.now()
    with transaction.atomic():
        item = Notification.objects.select_for_update(skip_locked=True).filter(
            Q(email_state="queued", email_due_at__lte=now) |
            Q(email_state="sending", email_lease_until__lt=now)
        ).order_by("email_due_at").first()
        if not item: return False
        token = secrets.token_hex(24)
        item.email_state = "sending"
        item.email_lease_token = token
        item.email_lease_until = now + timedelta(minutes=5)
        item.email_attempts += 1
        item.save()
    allowed = Membership.objects.filter(workspace=item.workspace_id, user=item.recipient_id).exists()
    pref = AlertPreference.objects.filter(workspace=item.workspace_id, user=item.recipient_id).first()
    allowed = allowed and pref and pref.email_enabled and item.kind in pref.kinds
    state = "skipped"
    if allowed and item.recipient.email:
        base = getattr(settings, "PUBLIC_BASE_URL", "").rstrip("/")
        parsed = urlsplit(base)
        link = chr(10) + base + item.path if parsed.scheme in ("https", "http") and parsed.netloc else ""
        try:
            send_mail("TaskForge: " + item.title, item.body + link, settings.DEFAULT_FROM_EMAIL,
                      [item.recipient.email], fail_silently=False)
            state = "sent"
        except Exception:
            state = "failed" if item.email_attempts >= 5 else "queued"
    updates = {"email_state": state, "email_lease_token": "", "email_lease_until": None}
    if state == "sent": updates["email_sent_at"] = timezone.now()
    if state == "queued": updates["email_due_at"] = timezone.now() + timedelta(minutes=min(60, 2 ** item.email_attempts))
    Notification.objects.filter(pk=item.pk, email_lease_token=token).update(**updates)
    return True

