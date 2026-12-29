from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.sessions.models import Session
from django.core.signing import salted_hmac
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from apps.operations.dashboard_views import membership
from .security import security_alert


def session_id(key):
    return salted_hmac("control.session",key).hexdigest()


@login_required
@never_cache
def security(request):
    member=membership(request)
    sessions=[]
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        if str(session.get_decoded().get("_auth_user_id")) != str(request.user.pk): continue
        current=session.session_key==request.session.session_key
        if request.method=="POST" and request.POST.get("session")==session_id(session.session_key):
            session.delete()
            security_alert(request.user,"Account session revoked")
            if current: logout(request);return redirect("login")
            return redirect("control_security")
        sessions.append({"id":session_id(session.session_key),"current":current,"expires":session.expire_date})
    return render(request,"control/security.html",{"current":member,"sessions":sessions})

