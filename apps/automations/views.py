from django.http import HttpResponse

def workflow_list(request): return HttpResponse("Workflows")
def workflow_create(request): return HttpResponse("Create workflow")
def workflow_detail(request, workflow_id): return HttpResponse("Workflow")
