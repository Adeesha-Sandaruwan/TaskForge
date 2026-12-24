import operator
from datetime import datetime, timezone

OPS={"eq":operator.eq,"ne":operator.ne,"gt":operator.gt,"gte":operator.ge,"lt":operator.lt,"lte":operator.le,"contains":lambda a,b: b in a}

def resolve(value, data):
    if isinstance(value,str) and value.startswith("{{") and value.endswith("}}"):
        cur=data
        for part in value[2:-2].strip().split("."): cur=cur.get(part) if isinstance(cur,dict) else None
        return cur
    return value

def evaluate(steps, payload, outcome="success"):
    data=dict(payload); logs=[]; index=0; limit=min(len(steps)*4+10,500)
    while index<len(steps) and len(logs)<limit:
        step=steps[index]; kind=step.get("type"); name=step.get("name",f"Step {index+1}"); record={"step":name,"type":kind,"status":"success"}
        try:
            if outcome=="timeout" and index==0: raise TimeoutError("Simulated timeout")
            if outcome=="failure" and index==0: raise RuntimeError("Simulated provider failure")
            if kind=="validate":
                key=step.get("field"); value=data.get(key); valid=value not in (None,"")
                if not valid: raise ValueError(step.get("message",f"{key} is required"))
            elif kind=="transform":
                source=step.get("source"); target=step.get("target",source); value=data.get(source)
                op=step.get("operation","copy")
                if op=="uppercase" and isinstance(value,str): value=value.upper()
                elif op=="lowercase" and isinstance(value,str): value=value.lower()
                elif op=="trim" and isinstance(value,str): value=value.strip()
                elif op=="number" and value is not None: value=float(value)
                data[target]=value
            elif kind=="action":
                for key,value in step.get("set",{}).items(): data[key]=resolve(value,data)
                record["effect"]="Recorded as simulated only; no external provider was called."
            elif kind in {"condition","branch"}:
                actual=data.get(step.get("field")); expected=resolve(step.get("value"),data); op=OPS.get(step.get("operator","eq"),operator.eq); passed=op(actual,expected)
                record["result"]="yes" if passed else "no"
                if not passed and step.get("else_index") is not None: index=int(step["else_index"])-1
            elif kind=="loop":
                items=data.get(step.get("field"),[]); record["items_seen"]=len(items) if isinstance(items,list) else 0
            elif kind=="trigger": record["input_keys"]=sorted(data.keys())
            if outcome=="unusual_input" and index==0: record["warning"]="Unusual input path requested; validate fields before live use."
        except Exception as exc:
            record["status"]="failed";record["error"]=str(exc);logs.append(record);break
        logs.append(record);index+=1
    return {"logs":logs,"output":data,"state":"failed" if logs and logs[-1]["status"]=="failed" else "succeeded","external_actions_executed":False,"truncated":len(logs)>=limit}
