from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from apps.operations.dashboard_views import membership
from .search import search_workspace


@login_required
@never_cache
def search(request):
    member = membership(request)
    query = request.GET.get("q", "")[:100]
    return render(request, "control/search.html", {"current":member, "query":query,
        "results":search_workspace(member.workspace, query, member.can_manage)})

