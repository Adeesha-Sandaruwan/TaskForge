from .http import request
from .google import segment,bearer

def hubspot(token, operation, data):
    base="https://api.hubapi.com/crm/v3/objects/";headers=bearer(token)
    if operation=="health": return request("GET",base+"contacts",headers=headers,params={"limit":1})
    kinds={"crm.contact.create":"contacts","crm.contact.update":"contacts","crm.deal.create":"deals","crm.deal.update":"deals"}
    if operation not in kinds: raise ValueError("Unsupported CRM action.")
    url=base+kinds[operation]; body={"properties":data["properties"]}
    if operation.endswith(".update"): return request("PATCH",url+"/"+segment(data.get("id")),headers=headers,json=body)
    return request("POST",url,headers=headers,json=body)
