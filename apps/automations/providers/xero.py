from .http import request
from .google import bearer,segment

def xero(token, tenant, operation, data):
    headers=bearer(token)
    connections=request("GET","https://api.xero.com/connections",headers=headers)
    if operation=="health": return [{"tenant_id":c.get("tenantId"),"name":c.get("tenantName")} for c in connections]
    if not any(c.get("tenantId")==tenant for c in connections): raise ValueError("Choose an authorized Xero organisation.")
    headers["Xero-tenant-id"]=tenant
    base="https://api.xero.com/api.xro/2.0/Invoices"
    if operation=="invoice.list": return request("GET",base,headers=headers,params={"page":1})
    if operation=="invoice.read": return request("GET",base+"/"+segment(data.get("id")),headers=headers)
    if operation=="invoice.prepare": return {"draft":data.get("invoice",{}),"submitted":False}
    raise ValueError("Unsupported accounting action.")
