from .catalog import spec_for
from .http import access_token
from .google import google
from .hubspot import hubspot
from .zendesk import zendesk
from .xero import xero
from .jira import jira
from .generic import generic_api
from ..models import Connector, ConnectorEvent

# Fields required to show and validate an action before it can be queued.
OPERATIONS={
 "gmail":{"email.list":(),"email.read":("id",),"email.send":("to","subject","body")},
 "google_calendar":{"calendar.create":("event",),"calendar.availability":("start","end")},
 "google_sheets":{"sheet.read":("spreadsheet_id","range"),"sheet.write":("spreadsheet_id","range","values")},
 "hubspot":{"crm.contact.create":("properties",),"crm.contact.update":("id","properties"),"crm.deal.create":("properties",),"crm.deal.update":("id","properties")},
 "zendesk":{"ticket.create":("ticket",),"ticket.update":("id","ticket"),"ticket.read":("id",)},
 "xero":{"invoice.list":(),"invoice.read":("id",),"invoice.prepare":("invoice",)},
 "jira":{"project.issue.create":("fields",),"project.issue.update":("id","fields"),"project.issue.read":("id",)},
}

def validate_action(connector, operation, data):
    if not isinstance(data,dict): raise ValueError("Action input must be an object.")
    if connector.provider=="generic_api":
        if operation=="health": return
        from .generic import generic_api
        import os,json
        config=json.loads(os.environ.get("CONNECTOR_API_ALLOWLIST","{}"))
        if operation not in config.get(connector.config.get("alias"),{}).get("routes",{}): raise ValueError("API operation is not approved.")
        return
    vendor,_=spec_for(connector)
    if operation=="health": return
    if operation not in OPERATIONS.get(vendor,{}): raise ValueError("Choose an operation supported by this connection.")
    missing=[k for k in OPERATIONS[vendor][operation] if k not in data or data[k] is None]
    if missing: raise ValueError("Missing action fields: "+", ".join(missing))

def execute_action(workspace_id, change, job_id=None):
    c=Connector.objects.get(pk=change["connector_id"],workspace_id=workspace_id,status="connected",emergency_stopped=False)
    op,data=change["operation"],change["input"];validate_action(c,op,data)
    if c.provider=="generic_api": result=generic_api(c.config["alias"],op,data)
    else:
        vendor,_=spec_for(c);token=access_token(c)
        if vendor in {"gmail","google_calendar","google_sheets"}: result=google(vendor,token,op,data)
        elif vendor=="hubspot": result=hubspot(token,op,data)
        elif vendor=="zendesk": result=zendesk(token,c.config["tenant"],op,data)
        elif vendor=="xero": result=xero(token,c.config.get("tenant",""),op,data)
        elif vendor=="jira": result=jira(token,c.config.get("tenant",""),op,data)
        else: raise ValueError("Unsupported provider.")
    ConnectorEvent.objects.create(connector=c,action="action_completed",detail={"operation":op,"job_id":job_id})
    return result
