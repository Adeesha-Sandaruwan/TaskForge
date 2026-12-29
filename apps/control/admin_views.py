from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from apps.operations.dashboard_views import membership
from apps.workspaces.views import require_manager
from apps.automations.providers.catalog import SPECS
from apps.automations.providers import OPERATIONS
from apps.automations.models import Connector
from .forms import RetentionForm
from .models import RetentionPolicy
from .governance import archive_processes, duplicate_processes
from .releases import audit


@login_required
@never_cache
def data_admin(request):
    member=membership(request);ws=member.workspace
    policy=RetentionPolicy.objects.filter(workspace=ws).first()
    form=RetentionForm(instance=policy)
    if request.method=="POST":
        require_manager(member)
        if request.POST.get("action")=="archive":
            ids=[int(x) for x in request.POST.getlist("process") if x.isdigit()][:100]
            archive_processes(ws,request.user,ids)
            return redirect("control_data")
        form=RetentionForm(request.POST,instance=policy)
        if form.is_valid():
            row=form.save(commit=False);row.workspace=ws;row.save()
            audit(ws,request.user,"retention.updated",ws.name,enabled=row.enabled)
            return redirect("control_data")
    return render(request,"control/data.html",{"current":member,"form":form,"duplicates":duplicate_processes(ws)})


@login_required
@never_cache
def marketplace(request):
    member=membership(request)
    connections=Connector.objects.filter(workspace=member.workspace)
    items=[]
    for vendor,spec in SPECS.items():
        items.append({"name":vendor.replace("_"," ").title(),"category":spec.category,
                      "scopes":spec.scopes,"operations":list(OPERATIONS.get(vendor,{})),
                      "connected":any(c.config.get("vendor")==vendor and c.status=="connected" for c in connections)})
    return render(request,"control/marketplace.html",{"current":member,"items":items})

