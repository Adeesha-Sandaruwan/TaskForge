from django import forms
from .providers.catalog import SPECS

class ConnectionForm(forms.Form):
    name=forms.CharField(max_length=120)
    vendor=forms.ChoiceField(choices=[(k,k.replace("_"," ").title()) for k in SPECS]+[("generic_api","Approved API")])
    tenant=forms.CharField(required=False,help_text="Zendesk subdomain, Xero organisation ID, or Jira site ID.")
    spreadsheet_id=forms.CharField(required=False,help_text="Spreadsheet ID for the Sheets connection test.")
    alias=forms.CharField(required=False,help_text="Server-approved API name.")
    def clean(self):
        import re
        data=super().clean();vendor=data.get("vendor");tenant=data.get("tenant","")
        if vendor=="zendesk" and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}",tenant): self.add_error("tenant","Enter the Zendesk subdomain only.")
        if vendor in {"xero","jira"} and not tenant: self.add_error("tenant","Enter the organisation or site ID.")
        if vendor=="google_sheets" and not data.get("spreadsheet_id"): self.add_error("spreadsheet_id","Enter a spreadsheet ID.")
        if vendor=="generic_api":
            import json,os
            try: allowed=json.loads(os.environ.get("CONNECTOR_API_ALLOWLIST","{}"))
            except ValueError: allowed={}
            if data.get("alias") not in allowed: self.add_error("alias","Choose a server-approved API name.")
        return data
