from django import forms
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from apps.operations.dashboard_views import membership
from apps.workspaces.views import require_manager
from .models import UsageEvent, UsageLimit
from .usage import month_start
from .releases import audit


class LimitForm(forms.Form):
    kind=forms.ChoiceField(choices=[(x,x.title()) for x in ("ai","workflow","connector")])
    monthly_limit=forms.IntegerField(min_value=0,max_value=1000000000,required=False,
        help_text="Leave blank to remove the limit.")


@login_required
@never_cache
def usage(request):
    member=membership(request);ws=member.workspace
    form=LimitForm()
    if request.method=="POST":
        require_manager(member)
        form=LimitForm(request.POST)
        if form.is_valid():
            kind=form.cleaned_data["kind"];limit=form.cleaned_data["monthly_limit"]
            if limit is None: UsageLimit.objects.filter(workspace=ws,kind=kind).delete()
            else: UsageLimit.objects.update_or_create(workspace=ws,kind=kind,defaults={"monthly_limit":limit})
            audit(ws,request.user,"usage.limit_updated",kind)
            return redirect("control_usage")
    rows=UsageEvent.objects.filter(workspace=ws,created_at__gte=month_start()).values("kind").annotate(units=Sum("units"),cost=Sum("cost"))
    return render(request,"control/usage.html",{"current":member,"form":form,"rows":rows,
        "limits":UsageLimit.objects.filter(workspace=ws)})

