import secrets
import time
from urllib.parse import urlencode
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404,redirect,render
from django.urls import reverse
from django.views.decorators.http import require_POST
from apps.workspaces.views import active_workspace,require_manager
from .models import Connector,ConnectorEvent,ProviderCredential
from .providers.catalog import SPECS,client_credentials,spec_for
from .providers.http import token_request,save_tokens
from .secrets import unseal

def connector_for(request,pk):
    m=active_workspace(request);require_manager(m)
    return get_object_or_404(Connector,pk=pk,workspace=m.workspace)

@login_required
@require_POST
def oauth_start(request,connector_id):
    c=connector_for(request,connector_id)
    if c.emergency_stopped: raise PermissionDenied("Release the emergency stop first.")
    try: vendor,spec=spec_for(c);client,_=client_credentials(vendor)
    except ValueError as exc: messages.error(request,str(exc));return redirect("connector_list")
    state=secrets.token_urlsafe(32);uri=request.build_absolute_uri(reverse("connector_callback"))
    request.session["connector_oauth"]={"state":state,"id":c.pk,"user":request.user.pk,"uri":uri,"time":int(time.time())}
    params={"client_id":client,"redirect_uri":uri,"response_type":"code","scope":" ".join(spec.scopes),"state":state,**dict(spec.extra)}
    from django.http import HttpResponseRedirect
    return HttpResponseRedirect(spec.authorize+"?"+urlencode(params))

@login_required
def oauth_callback(request):
    saved=request.session.pop("connector_oauth",None);state=request.GET.get("state","")
    if not saved or saved["user"]!=request.user.pk or int(time.time())-saved["time"]>600 or not secrets.compare_digest(saved["state"],state): raise PermissionDenied("Connection request expired or could not be verified.")
    c=connector_for(request,saved["id"])
    if c.emergency_stopped: raise PermissionDenied("Release the emergency stop first.")
    if not request.GET.get("code") or request.GET.get("error"): messages.error(request,"Provider sign-in was cancelled.");return redirect("connector_list")
    try:
        vendor,spec=spec_for(c);client,secret=client_credentials(vendor)
        tokens=token_request(vendor,spec,{"grant_type":"authorization_code","code":request.GET["code"],"redirect_uri":saved["uri"]})
        if not tokens.get("access_token"): raise ValueError("Provider did not return an access token.")
        save_tokens(c,tokens);c.status="connected";c.permissions=list(spec.scopes);c.last_error="";c.save()
        ConnectorEvent.objects.create(connector=c,actor=request.user,action="connected",detail={"vendor":vendor})
        messages.success(request,"Provider connected. Test the connection and select its organisation or site if needed.")
    except (ValueError,RuntimeError) as exc: messages.error(request,str(exc))
    return redirect("connector_list")
