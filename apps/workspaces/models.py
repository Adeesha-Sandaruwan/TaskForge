import secrets
from django.conf import settings
from django.db import models
from django.utils import timezone

def generate_invitation_token():
    return secrets.token_urlsafe(32)

class Workspace(models.Model):
    class Size(models.TextChoices):
        SOLO = "solo", "1 person"
        SMALL = "small", "2–50"
        MEDIUM = "medium", "51–500"
        LARGE = "large", "501+"

    name = models.CharField(max_length=160)
    industry = models.CharField(max_length=120, blank=True)
    company_size = models.CharField(max_length=16, choices=Size.choices, blank=True)
    regions = models.JSONField(default=list, blank=True)
    working_hours = models.CharField(max_length=120, blank=True)
    languages = models.JSONField(default=list, blank=True)
    business_goals = models.JSONField(default=list, blank=True)
    timezone = models.CharField(max_length=64, default="UTC")
    brand_color = models.CharField(max_length=7, default="#4f7cff")
    onboarding_complete = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Admin"
        MEMBER = "member", "Member"
        VIEWER = "viewer", "Viewer"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "user"], name="unique_workspace_member")]

    @property
    def can_manage(self):
        return self.role in {self.Role.OWNER, self.Role.ADMIN}

    def __str__(self):
        return f"{self.user} — {self.workspace} ({self.role})"

class Invitation(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="invitations")
    email = models.EmailField()
    role = models.CharField(max_length=16, choices=Membership.Role.choices, default=Membership.Role.MEMBER)
    token = models.CharField(max_length=64, unique=True, default=generate_invitation_token)
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sent_invitations")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_usable(self):
        return self.accepted_at is None and self.expires_at > timezone.now()

class ImportBatch(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="imports")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    filename = models.CharField(max_length=255)
    headers = models.JSONField(default=list)
    preview_rows = models.JSONField(default=list)
    records = models.JSONField(default=list, blank=True)
    records = models.JSONField(default=list)
    row_count = models.PositiveIntegerField(default=0)
    valid_count = models.PositiveIntegerField(default=0)
    errors = models.JSONField(default=list)
    committed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)



class AuditEvent(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="audit_events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=180, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["workspace", "-created_at"], name="workspace_audit_recent_idx")]

    def __str__(self):
        return f"{self.action} · {self.workspace} · {self.created_at:%Y-%m-%d %H:%M}"
