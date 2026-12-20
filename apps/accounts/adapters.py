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
