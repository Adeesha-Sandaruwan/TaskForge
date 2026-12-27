import secrets
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404,render,redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods,require_POST
from apps.workspaces.views import active_workspace,require_manager
from .models import WebhookSubscription,Workflow
from .secrets import seal
from .governance import event

@login_required
@never_cache
@require_http_methods(["GET","POST"])
def subscriptions(request):
    m=active_workspace(request);require_manager(m)
    if request.method=="POST":
        w=get_object_or_404(Workflow,pk=request.POST.get("workflow"),workspace=m.workspace,state="published")
        secret=secrets.token_urlsafe(32)
        sub=WebhookSubscription.objects.create(workspace=m.workspace,workflow=w,created_by=request.user,secret_ciphertext=seal({"secret":secret}))
        event(m.workspace,request.user,"webhook.created",subscription_id=sub.pk)
        return render(request,"automations/webhook_secret.html",{"subscription":sub,"secret":secret})
    return render(request,"automations/webhooks.html",{"current":m,"workflows":Workflow.objects.filter(workspace=m.workspace,state="published"),"subscriptions":WebhookSubscription.objects.filter(workspace=m.workspace)})

@login_required
@require_POST
def revoke(request,subscription_id):
    m=active_workspace(request);require_manager(m)
    sub=get_object_or_404(WebhookSubscription,pk=subscription_id,workspace=m.workspace)
    sub.active=False;sub.secret_ciphertext="";sub.save(update_fields=["active","secret_ciphertext"])
    event(m.workspace,request.user,"webhook.revoked",subscription_id=sub.pk)
    return redirect("webhook_subscriptions")
