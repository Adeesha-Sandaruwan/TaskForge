from .http import request
from .google import bearer,segment

def jira(token, cloud_id, operation, data):
    headers=bearer(token)
    sites=request("GET","https://api.atlassian.com/oauth/token/accessible-resources",headers=headers)
    if operation=="health": return [{"id":s.get("id"),"name":s.get("name")} for s in sites]
    if not any(s.get("id")==cloud_id for s in sites): raise ValueError("Choose an authorized Jira site.")
    base="https://api.atlassian.com/ex/jira/"+segment(cloud_id)+"/rest/api/3"
    if operation=="project.issue.create": return request("POST",base+"/issue",headers=headers,json={"fields":data["fields"]})
    if operation=="project.issue.update": return request("PUT",base+"/issue/"+segment(data.get("id")),headers=headers,json={"fields":data["fields"]})
    if operation=="project.issue.read": return request("GET",base+"/issue/"+segment(data.get("id")),headers=headers)
    raise ValueError("Unsupported project action.")
