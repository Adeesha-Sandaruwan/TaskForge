from .models import Approval, Connector, ExecutionJob, Workflow

def dashboard_summary(workspace):
    return {
        "workflow_count":Workflow.objects.filter(workspace=workspace).count(),
        "pending_approval_count":Approval.objects.filter(workspace=workspace,state="pending").count(),
        "failed_job_count":ExecutionJob.objects.filter(workspace=workspace,state="failed").count(),
        "connected_count":Connector.objects.filter(workspace=workspace,status="connected").count(),
        "recent_jobs":ExecutionJob.objects.filter(workspace=workspace).select_related("workflow").order_by("-created_at")[:8],
        "recent_connections":Connector.objects.filter(workspace=workspace).order_by("name")[:8],
    }
