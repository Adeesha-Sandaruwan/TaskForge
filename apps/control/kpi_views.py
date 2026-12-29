from django.contrib.auth.decorators import login_required
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from apps.operations.dashboard_views import membership
from apps.workspaces.views import require_manager
from .forms import KPIForm
from .models import KPI
from .releases import audit


@login_required
@never_cache
def kpis(request,pk=None):
    member=membership(request);ws=member.workspace
    item=get_object_or_404(KPI,workspace=ws,pk=pk) if pk else None
    form=KPIForm(instance=item)
    if request.method=="POST":
        require_manager(member)
        form=KPIForm(request.POST,instance=item)
        if form.is_valid():
            row=form.save(commit=False);row.workspace=ws;row.save()
            audit(ws,request.user,"kpi.saved",row.name)
            return redirect("control_kpis")
    return render(request,"control/kpis.html",{"current":member,"form":form,"item":item,
        "kpis":KPI.objects.filter(workspace=ws).order_by("period_end","name")})

