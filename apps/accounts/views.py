from allauth.account.models import EmailAddress
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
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
        EmailAddress.objects.add_email(request, user, user.email, confirm=True, signup=True)
        return render(request, "accounts/verification_sent.html", {"email": user.email})
    return render(request, "accounts/signup.html", {"form": form})

