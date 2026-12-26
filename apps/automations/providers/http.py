from datetime import timedelta
import requests
from django.db import transaction
from django.utils import timezone
from .catalog import client_credentials, spec_for
from ..models import ProviderCredential
from ..secrets import seal, unseal

class ProviderError(RuntimeError):
    def __init__(self, message, retry_after=None):
        super().__init__(message); self.retry_after=retry_after

def request(method, url, **kwargs):
    try: response=requests.request(method,url,timeout=(5,25),allow_redirects=False,**kwargs)
    except requests.RequestException as exc: raise ProviderError("Provider connection failed. Check the connection and try again.") from exc
    if response.status_code == 429:
        try: delay=max(1,min(3600,int(response.headers.get("Retry-After",60))))
        except ValueError: delay=60
        raise ProviderError("Provider rate limit reached.",delay)
    if response.status_code >= 300:
        message={401:"Provider sign-in has expired.",403:"Provider permission was denied.",404:"Provider record was not found."}.get(response.status_code,f"Provider returned HTTP {response.status_code}.")
        raise ProviderError(message)
    if not response.content: return {}
    try: return response.json()
    except ValueError: raise ProviderError("Provider returned an unexpected response.")

def save_tokens(connector, tokens):
    expires=timezone.now()+timedelta(seconds=max(0,int(tokens.get("expires_in",3600))-60))
    ProviderCredential.objects.update_or_create(connector=connector,defaults={"ciphertext":seal(tokens),"expires_at":expires})

def token_request(vendor, spec, fields):
    client,secret=client_credentials(vendor)
    if vendor=="xero": return request("POST",spec.token,data=fields,auth=(client,secret))
    body={**fields,"client_id":client,"client_secret":secret}
    if vendor=="jira": return request("POST",spec.token,json=body)
    return request("POST",spec.token,data=body)

def revoke_tokens(connector):
    vendor,_=spec_for(connector)
    try: tokens=unseal(ProviderCredential.objects.get(connector=connector).ciphertext)
    except ProviderCredential.DoesNotExist: return True
    if vendor in {"gmail","google_calendar","google_sheets"}:
        request("POST","https://oauth2.googleapis.com/revoke",data={"token":tokens.get("refresh_token") or tokens["access_token"]});return True
    if vendor=="xero":
        client,secret=client_credentials(vendor)
        request("POST","https://identity.xero.com/connect/revocation",data={"token":tokens.get("refresh_token") or tokens["access_token"]},auth=(client,secret));return True
    return False

def access_token(connector):
    with transaction.atomic():
        try: cred=ProviderCredential.objects.select_for_update().get(connector=connector)
        except ProviderCredential.DoesNotExist: raise ProviderError("Connect this provider first.")
        tokens=unseal(cred.ciphertext)
        if cred.expires_at and cred.expires_at > timezone.now(): return tokens["access_token"]
        vendor,spec=spec_for(connector); client,secret=client_credentials(vendor)
        if not tokens.get("refresh_token"): raise ProviderError("Reconnect this provider to renew access.")
        fresh=token_request(vendor,spec,{"grant_type":"refresh_token","refresh_token":tokens["refresh_token"]})
        tokens.update(fresh);save_tokens(connector,tokens);return tokens["access_token"]
