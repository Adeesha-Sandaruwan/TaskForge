from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from apps.operations.dashboard_views import membership
from apps.workspaces.views import require_manager
from .forms import IncidentForm
from .incidents import save_incident
from .models import Incident


@login_required
@never_cache
def incidents(request,pk=None):
    member=membership(request);ws=member.workspace
    item=get_object_or_404(Incident,workspace=ws,pk=pk) if pk else None
    form=IncidentForm(instance=item,workspace=ws)
    if request.method=="POST":
        require_manager(member)
        form=IncidentForm(request.POST,instance=item,workspace=ws)
        if form.is_valid():
            try:
                saved=save_incident(form,ws,request.user)
                messages.success(request,"Incident saved.")
                return redirect("control_incident_detail",pk=saved.pk)
            except ValueError as exc: form.add_error(None,str(exc))
    qs=Incident.objects.filter(workspace=ws).select_related("owner","job__workflow").order_by("-created_at")
    state=request.GET.get("state","")
    if state in ("open","investigating","resolved"): qs=qs.filter(state=state)
    return render(request,"control/incidents.html",{"current":member,"item":item,"form":form,"incidents":qs[:100],"state":state})

