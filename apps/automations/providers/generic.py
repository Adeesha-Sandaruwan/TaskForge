import json
import os
import re
from urllib.parse import urlsplit
from .http import request
from .google import bearer

def generic_api(alias, operation, data):
    try: config=json.loads(os.environ.get("CONNECTOR_API_ALLOWLIST","{}"))[alias]
    except (KeyError,ValueError,TypeError): raise ValueError("Choose a server-approved API connection.")
    origin=config["origin"].rstrip("/");parsed=urlsplit(origin)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment: raise ValueError("API origin must be an HTTPS origin.")
    if operation=="health": method,path="GET",config["health_path"]
    else:
        route=config.get("routes",{}).get(operation)
        if not route: raise ValueError("API operation is not approved.")
        method,path=route["method"].upper(),route["path"]
    if method not in {"GET","POST","PUT","PATCH","DELETE"} or not re.fullmatch(r"/[A-Za-z0-9_./-]*",path) or ".." in path or path.startswith("//"): raise ValueError("Invalid approved API route.")
    token=os.environ.get(config.get("token_env",""),"");headers=bearer(token) if token else {}
    return request(method,origin+path,headers=headers,**({"json":data} if method!="GET" else {"params":data}))
