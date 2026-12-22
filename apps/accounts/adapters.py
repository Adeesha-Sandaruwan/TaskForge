from django.db import transaction
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from apps.workspaces.models import Membership, Workspace

class TaskForgeSocialAdapter(DefaultSocialAccountAdapter):
    @transaction.atomic
    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        if not Membership.objects.filter(user=user).exists():
            label = user.first_name.strip() or user.email.split("@", 1)[0]
            workspace = Workspace.objects.create(name=f"{label}'s workspace")
            Membership.objects.create(workspace=workspace, user=user, role=Membership.Role.OWNER)
        return user


from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings

class TaskForgeAccountAdapter(DefaultAccountAdapter):
    def send_confirmation_mail(self, request, emailconfirmation, signup):
        super().send_confirmation_mail(request, emailconfirmation, signup)
        if settings.DEBUG and request is not None:
            request.session["dev_email_confirmation_url"] = self.get_email_confirmation_url(request, emailconfirmation)
