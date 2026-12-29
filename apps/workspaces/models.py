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
    currency_code = models.CharField(max_length=3, default="LKR", choices=[("LKR", "LKR — Sri Lankan rupee"), ("USD", "USD — US dollar"), ("EUR", "EUR — euro"), ("GBP", "GBP — pound sterling"), ("AUD", "AUD — Australian dollar")])
    company_size = models.CharField(max_length=16, choices=Size.choices, blank=True)
    regions = models.JSONField(default=list, blank=True)
    working_hours = models.CharField(max_length=120, blank=True)
    languages = models.JSONField(default=list, blank=True)
    business_goals = models.JSONField(default=list, blank=True)
    timezone = models.CharField(max_length=64, default="UTC")
    brand_color = models.CharField(max_length=7, default="#4f7cff")
    onboarding_complete = models.BooleanField(default=False)
    automation_emergency_stopped = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

class Membership(models.Model):
    team=models.CharField(max_length=120,blank=True)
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
    class Target(models.TextChoices):
        BUSINESS_DATA = "business_data", "Business data"
        PROCESS_CATALOG = "process_catalog", "Process catalog"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="imports")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    filename = models.CharField(max_length=255)
    target = models.CharField(max_length=24, choices=Target.choices, default=Target.BUSINESS_DATA)
    headers = models.JSONField(default=list)
    preview_rows = models.JSONField(default=list)
    records = models.JSONField(default=list, blank=True)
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


class BusinessProcess(models.Model):
    class Lifecycle(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"
    class Risk(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
    class Classification(models.TextChoices):
        PUBLIC = "public", "Public"
        INTERNAL = "internal", "Internal"
        CONFIDENTIAL = "confidential", "Confidential"
        RESTRICTED = "restricted", "Restricted"
    class AutomationState(models.TextChoices):
        UNKNOWN = "unknown", "Not assessed"
        MANUAL = "manual", "Human-led"
        ASSESS = "assess", "Assessing"
        PLANNED = "planned", "Planned"
        AUTOMATED = "automated", "Automated"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="processes")
    title = models.CharField(max_length=180)
    purpose = models.TextField(blank=True)
    team = models.CharField(max_length=120, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_processes")
    lifecycle = models.CharField(max_length=16, choices=Lifecycle.choices, default=Lifecycle.DRAFT)
    risk = models.CharField(max_length=12, choices=Risk.choices, default=Risk.MEDIUM)
    data_classification = models.CharField(max_length=16, choices=Classification.choices, default=Classification.INTERNAL)
    automation_state = models.CharField(max_length=16, choices=AutomationState.choices, default=AutomationState.UNKNOWN)
    systems = models.JSONField(default=list, blank=True)
    inputs = models.JSONField(default=list, blank=True)
    outputs = models.JSONField(default=list, blank=True)
    handoffs = models.JSONField(default=list, blank=True)
    steps = models.JSONField(default=list, blank=True)
    diagram_source = models.TextField(blank=True)
    policy_references = models.JSONField(default=list, blank=True)
    data_notes = models.TextField(blank=True)
    weekly_volume = models.PositiveIntegerField(default=0)
    cycle_minutes = models.PositiveIntegerField(default=0)
    manual_minutes = models.PositiveIntegerField(default=0)
    hourly_cost = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    error_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    exception_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    approval_wait_minutes = models.PositiveIntegerField(default=0)
    manual_entry_percent = models.PositiveSmallIntegerField(default=0)
    current_version = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_processes")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_processes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        indexes = [models.Index(fields=["workspace", "lifecycle", "risk"]), models.Index(fields=["workspace", "team"])]

    def __str__(self):
        return self.title

class ProcessVersion(models.Model):
    process = models.ForeignKey(BusinessProcess, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField()
    editor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    snapshot = models.JSONField()
    change_note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]
        constraints = [models.UniqueConstraint(fields=["process", "version"], name="unique_process_version")]

class ProcessDocument(models.Model):
    class Kind(models.TextChoices):
        SOP = "sop", "SOP / policy"
        INTERVIEW = "interview", "Interview note"
        OBSERVATION = "observation", "Observation"
        OTHER = "other", "Other"

    process = models.ForeignKey(BusinessProcess, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OTHER)
    title = models.CharField(max_length=180)
    source_filename = models.CharField(max_length=255, blank=True)
    content = models.TextField()
    approved_for_ai = models.BooleanField(default=False, help_text="Only approved documents can be included in AI context.")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class AIWorkspaceSettings(models.Model):
    class Provider(models.TextChoices):
        DISABLED = "disabled", "Disabled"
        OPENAI = "openai", "OpenAI"
    workspace = models.OneToOneField(Workspace, on_delete=models.CASCADE, related_name="ai_settings")
    provider = models.CharField(max_length=16, choices=Provider.choices, default=Provider.DISABLED)
    model = models.CharField(max_length=80, default="gpt-4.1-mini")
    enabled = models.BooleanField(default=False)
    allow_external_processing = models.BooleanField(default=False)
    require_review = models.BooleanField(default=True)
    system_instructions = models.TextField(blank=True, max_length=4000)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

class KnowledgeDocument(models.Model):
    class Classification(models.TextChoices):
        PUBLIC = "public", "Public"
        INTERNAL = "internal", "Internal"
        CONFIDENTIAL = "confidential", "Confidential"
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="knowledge_documents")
    title = models.CharField(max_length=180)
    content = models.TextField()
    source_filename = models.CharField(max_length=255, blank=True)
    classification = models.CharField(max_length=16, choices=Classification.choices, default=Classification.INTERNAL)
    approved_for_ai = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["workspace", "approved_for_ai"])]

class AIPromptTemplate(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="ai_prompt_templates")
    title = models.CharField(max_length=120)
    purpose = models.CharField(max_length=24, default="question")
    prompt = models.TextField(max_length=4000)
    enabled = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

class AIReview(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="ai_reviews")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ai_drafts")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_reviews_completed")
    purpose = models.CharField(max_length=24)
    title = models.CharField(max_length=180, blank=True)
    content = models.TextField()
    sources = models.JSONField(default=list)
    model = models.CharField(max_length=80)
    state = models.CharField(max_length=12, choices=State.choices, default=State.PENDING)
    review_note = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["-created_at"]

class AutomationOpportunity(models.Model):
    class State(models.TextChoices):
        SUGGESTED = "suggested", "Suggested"
        ACCEPTED = "accepted", "Accepted"
        EDITED = "edited", "Edited"
        DISMISSED = "dismissed", "Dismissed"
        PLANNED = "planned", "Planned"
        LIVE = "live", "In production"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="opportunities")
    process = models.ForeignKey(BusinessProcess, on_delete=models.CASCADE, related_name="opportunities")
    title = models.CharField(max_length=180)
    summary = models.TextField(blank=True)
    state = models.CharField(max_length=16, choices=State.choices, default=State.SUGGESTED)
    human_led = models.BooleanField(default=False)
    automation_share_percent = models.PositiveSmallIntegerField(default=50)
    estimated_hours_saved_year = models.DecimalField(max_digits=10, decimal_places=1, default=0)
    estimated_annual_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    implementation_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    monthly_run_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    time_to_value_days = models.PositiveIntegerField(default=30)
    effort_score = models.PositiveSmallIntegerField(default=50)
    readiness_score = models.PositiveSmallIntegerField(default=0)
    risk_score = models.PositiveSmallIntegerField(default=0)
    value_score = models.PositiveSmallIntegerField(default=0)
    score = models.PositiveSmallIntegerField(default=0)
    assumptions = models.JSONField(default=dict, blank=True)
    prerequisites = models.JSONField(default=list, blank=True)
    actual_hours_saved_year = models.DecimalField(max_digits=10, decimal_places=1, null=True, blank=True)
    actual_annual_value = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    measured_on = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_opportunities")
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-score", "title"]
        constraints = [models.UniqueConstraint(fields=["process", "title"], name="unique_process_opportunity_title")]

    def __str__(self):
        return self.title


# ============================================================
# Google Drive Knowledge Connector
# ============================================================


class GoogleDriveConnection(models.Model):

    class Status(models.TextChoices):
        DISCONNECTED = "disconnected", "Disconnected"
        CONNECTED = "connected", "Connected"
        REAUTH_REQUIRED = "reauth_required", "Reconnect required"

    workspace = models.OneToOneField(
        Workspace,
        on_delete=models.CASCADE,
        related_name="google_drive_connection",
    )

    account_email = models.EmailField(blank=True)
    account_id = models.CharField(max_length=255, blank=True)

    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.DISCONNECTED,
    )

    connected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    connected_at = models.DateTimeField(null=True, blank=True)
    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Google Drive - {self.workspace.name}"


class GoogleDriveCredential(models.Model):

    connection = models.OneToOneField(
        GoogleDriveConnection,
        on_delete=models.CASCADE,
        related_name="credential",
    )

    # Store only encrypted OAuth credentials.
    ciphertext = models.TextField(editable=False)

    expires_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class GoogleDriveSelection(models.Model):

    class Kind(models.TextChoices):
        FILE = "file", "File"
        FOLDER = "folder", "Folder"

    connection = models.ForeignKey(
        GoogleDriveConnection,
        on_delete=models.CASCADE,
        related_name="selections",
    )

    remote_id = models.CharField(max_length=255)
    name = models.CharField(max_length=255)

    kind = models.CharField(
        max_length=10,
        choices=Kind.choices,
    )

    active = models.BooleanField(default=True)

    selected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["connection", "remote_id"],
                name="unique_google_drive_selection",
            )
        ]

    def __str__(self):
        return self.name


class GoogleDriveFile(models.Model):

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SYNCED = "synced", "Synced"
        UNSUPPORTED = "unsupported", "Unsupported format"
        UNAVAILABLE = "unavailable", "Unavailable"
        ERROR = "error", "Sync error"

    connection = models.ForeignKey(
        GoogleDriveConnection,
        on_delete=models.CASCADE,
        related_name="files",
    )

    knowledge_document = models.OneToOneField(
        KnowledgeDocument,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="drive_source",
    )

    remote_id = models.CharField(max_length=255)
    name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=255, blank=True)

    owner_name = models.CharField(max_length=255, blank=True)
    owner_email = models.EmailField(blank=True)
    source_url = models.URLField(max_length=500, blank=True)

    modified_at = models.DateTimeField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    last_error = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["connection", "remote_id"],
                name="unique_google_drive_file",
            )
        ]
        ordering = ["name"]

    def __str__(self):
        return self.name