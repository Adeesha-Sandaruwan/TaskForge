from .http import request
from .google import bearer,segment

def zendesk(token, tenant, operation, data):
    base=f"https://{tenant}.zendesk.com/api/v2";headers=bearer(token)
    if operation=="health": return request("GET",base+"/tickets.json",headers=headers,params={"per_page":1})
    if operation=="ticket.create": return request("POST",base+"/tickets.json",headers=headers,json={"ticket":data["ticket"]})
    if operation=="ticket.update": return request("PUT",base+"/tickets/"+segment(data.get("id"))+".json",headers=headers,json={"ticket":data["ticket"]})
    if operation=="ticket.read": return request("GET",base+"/tickets/"+segment(data.get("id"))+".json",headers=headers)
    raise ValueError("Unsupported helpdesk action.")
