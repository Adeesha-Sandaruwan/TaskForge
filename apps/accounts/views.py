from allauth.account.models import EmailAddress
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from django.conf import settings
from django.core.cache import cache
from django.contrib.auth import get_user_model
from allauth.account.models import EmailAddress
from allauth.account.adapter import get_adapter
import hashlib
from apps.workspaces.models import Membership, Workspace
from .forms import SignupForm

@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("workspace_dashboard")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save(commit=False)
            user.email = user.email.strip().lower()
            user.save()
            workspace = Workspace.objects.create(name=form.cleaned_data["workspace_name"].strip(), industry=form.cleaned_data["industry"].strip())
            Membership.objects.create(workspace=workspace, user=user, role=Membership.Role.OWNER)
        address = EmailAddress.objects.create(user=user, email=user.email, primary=True, verified=False)
        confirmation = address.send_confirmation(request, signup=True)
        dev_url = get_adapter().get_email_confirmation_url(request, confirmation) if settings.DEBUG else ""
        return render(request, "accounts/verification_sent.html", {"email": user.email, "dev_confirmation_url": dev_url})
    return render(request, "accounts/signup.html", {"form": form})



@require_http_methods(["GET", "POST"])
def resend_verification(request):
    email = ""
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        key = "taskforge-verify-resend:" + hashlib.sha256(email.encode()).hexdigest()
        if email and cache.add(key, True, timeout=300):
            address = EmailAddress.objects.filter(email__iexact=email, verified=False, user__isnull=False).select_related("user").first()
            if address:
                address.send_confirmation(request, signup=True)
        return render(request, "accounts/verification_sent.html", {"email": email, "dev_confirmation_url": request.session.pop("dev_email_confirmation_url", "") if settings.DEBUG else ""})
    return render(request, "accounts/resend_verification.html")
