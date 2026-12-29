from uuid import uuid4
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from allauth.mfa.signals import authenticator_added, authenticator_removed
from apps.operations.notifications import notify
from apps.workspaces.models import Membership


def security_alert(user, title):
    for member in Membership.objects.filter(user=user).select_related("workspace"):
        notify(member.workspace,[user.pk],"security",f"security:{uuid4()}",
               title,"Review your account security settings if you did not make this change.","/workspace/control/security/")


@receiver(user_logged_in)
def login_alert(sender, request, user, **kwargs):
    security_alert(user,"Account sign-in")


@receiver(authenticator_added)
@receiver(authenticator_removed)
def mfa_alert(sender, user, **kwargs):
    security_alert(user,"Two-factor authentication changed")

