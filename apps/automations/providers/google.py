import base64
import re
from email.message import EmailMessage
from urllib.parse import quote
from .http import request, ProviderError

def segment(value):
    value=str(value or "")
    if not value or len(value)>250 or any(c in value for c in "/\\?#%\r\n") or value in {".",".."}: raise ValueError("Invalid record ID.")
    return quote(value,safe="")

def bearer(token): return {"Authorization":f"Bearer {token}"}

def google(vendor, token, operation, data):
    headers=bearer(token)
    if vendor=="gmail":
        base="https://gmail.googleapis.com/gmail/v1/users/me"
        if operation=="health": return request("GET",base+"/profile",headers=headers)
        if operation=="email.list": return request("GET",base+"/messages",headers=headers,params={"maxResults":min(100,max(1,int(data.get("limit",20))))})
        if operation=="email.read": return request("GET",base+"/messages/"+segment(data.get("id")),headers=headers)
        if operation=="email.send":
            msg=EmailMessage();msg["To"]=data["to"];msg["Subject"]=data["subject"];msg.set_content(data.get("body",""))
            raw=base64.urlsafe_b64encode(msg.as_bytes()).decode();return request("POST",base+"/messages/send",headers=headers,json={"raw":raw})
    if vendor=="google_calendar":
        base="https://www.googleapis.com/calendar/v3"
        if operation=="health": return request("GET",base+"/calendars/primary/events",headers=headers,params={"maxResults":1})
        if operation=="calendar.create": return request("POST",base+"/calendars/"+segment(data.get("calendar_id","primary"))+"/events",headers=headers,json=data["event"])
        if operation=="calendar.availability": return request("POST",base+"/freeBusy",headers=headers,json={"timeMin":data["start"],"timeMax":data["end"],"items":[{"id":x} for x in data.get("calendar_ids",["primary"])]})
    if vendor=="google_sheets":
        base="https://sheets.googleapis.com/v4/spreadsheets/"+segment(data.get("spreadsheet_id")) if operation!="health" else "https://sheets.googleapis.com/v4/spreadsheets/"+segment(data.get("spreadsheet_id"))
        if operation=="health": return request("GET",base,headers=headers,params={"fields":"spreadsheetId,properties.title"})
        target=base+"/values/"+quote(str(data.get("range","A1")),safe="")
        if operation=="sheet.read": return request("GET",target,headers=headers)
        if operation=="sheet.write": return request("PUT",target,headers=headers,params={"valueInputOption":"RAW"},json={"values":data["values"]})
    raise ValueError("Operation is not available for this provider.")
