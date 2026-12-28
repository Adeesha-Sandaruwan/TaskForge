from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .dashboard_views import membership
from .models import AlertPreference, Notification


class PreferenceForm(forms.Form):
    email_enabled = forms.BooleanField(required=False, label="Send email alerts")
    kinds = forms.MultipleChoiceField(choices=Notification.Kind.choices, required=False,
                                      widget=forms.CheckboxSelectMultiple, label="Email me about")


@login_required
@never_cache
def inbox(request):
    member = membership(request)
    pref, _ = AlertPreference.objects.get_or_create(workspace=member.workspace, user=request.user)
    form = PreferenceForm(request.POST or None, initial={"email_enabled": pref.email_enabled, "kinds": pref.kinds})
    if request.method == "POST":
        if form.is_valid():
            pref.email_enabled = form.cleaned_data["email_enabled"]
            pref.kinds = form.cleaned_data["kinds"]
            pref.save()
            messages.success(request, "Notification preferences saved.")
            return redirect("ops_notifications")
    qs = Notification.objects.filter(workspace=member.workspace, recipient=request.user).order_by("-created_at")
    return render(request, "operations/notifications.html", {"current": member, "form": form,
                  "page": Paginator(qs, 25).get_page(request.GET.get("page")), "unread": qs.filter(read_at__isnull=True).count()})


@login_required
@require_POST
def mark_read(request, pk=None):
    member = membership(request)
    qs = Notification.objects.filter(workspace=member.workspace, recipient=request.user, read_at__isnull=True)
    if pk is not None:
        item = get_object_or_404(Notification, workspace=member.workspace, recipient=request.user, pk=pk)
        qs.filter(pk=pk).update(read_at=timezone.now())
        if request.POST.get("open") == "1" and item.path.startswith("/workspace/") and url_has_allowed_host_and_scheme(item.path, set()):
            return redirect(item.path)
    else:
        qs.update(read_at=timezone.now())
    return redirect("ops_notifications")

