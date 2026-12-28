from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from .dashboard_views import membership
from .metrics import business_analytics


@login_required
@never_cache
def analytics(request):
    member = membership(request)
    rows = member.workspace.opportunities.select_related("process").order_by("-estimated_annual_value")
    return render(request, "operations/analytics.html", {
        "current": member, "totals": business_analytics(member.workspace),
        "page": Paginator(rows, 25).get_page(request.GET.get("page")),
    })

