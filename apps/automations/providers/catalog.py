import os
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class OAuthSpec:
    authorize: str
    token: str
    scopes: tuple
    category: str
    extra: tuple = ()

GOOGLE = "https://www.googleapis.com/auth/"
SPECS = {
    "gmail": OAuthSpec("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", (GOOGLE+"gmail.readonly", GOOGLE+"gmail.send"), "email", (("access_type", "offline"), ("prompt", "consent"))),
    "google_calendar": OAuthSpec("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", (GOOGLE+"calendar.events", GOOGLE+"calendar.freebusy"), "calendar", (("access_type", "offline"), ("prompt", "consent"))),
    "google_sheets": OAuthSpec("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", (GOOGLE+"spreadsheets",), "spreadsheet", (("access_type", "offline"), ("prompt", "consent"))),
    "hubspot": OAuthSpec("https://app.hubspot.com/oauth/authorize", "https://api.hubspot.com/oauth/v3/token", ("crm.objects.contacts.read", "crm.objects.contacts.write", "crm.objects.deals.read", "crm.objects.deals.write"), "crm"),
    "zendesk": OAuthSpec("https://{tenant}.zendesk.com/oauth/authorizations/new", "https://{tenant}.zendesk.com/oauth/tokens", ("tickets:read", "tickets:write"), "helpdesk"),
    "xero": OAuthSpec("https://login.xero.com/identity/connect/authorize", "https://identity.xero.com/connect/token", ("offline_access", "accounting.invoices.read"), "accounting"),
    "jira": OAuthSpec("https://auth.atlassian.com/authorize", "https://auth.atlassian.com/oauth/token", ("read:jira-work", "write:jira-work", "offline_access"), "project_tool", (("audience", "api.atlassian.com"), ("prompt", "consent"))),
}
def spec_for(connector):
    vendor=connector.config.get("vendor", "")
    spec=SPECS.get(vendor)
    if not spec or spec.category != connector.provider: raise ValueError("Choose a supported provider.")
    tenant=connector.config.get("tenant", "")
    if vendor=="zendesk" and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", tenant): raise ValueError("Enter a valid Zendesk subdomain.")
    return vendor, OAuthSpec(spec.authorize.format(tenant=tenant),spec.token.format(tenant=tenant),spec.scopes,spec.category,spec.extra)
def client_credentials(vendor):
    prefix="CONNECTOR_"+vendor.upper()
    client,secret=os.getenv(prefix+"_CLIENT_ID", ""),os.getenv(prefix+"_CLIENT_SECRET", "")
    if not client or not secret: raise ValueError("This provider's OAuth app is not configured on the server.")
    return client,secret
