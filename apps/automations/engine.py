import operator
from copy import deepcopy

OPS = {"eq": operator.eq, "ne": operator.ne, "gt": operator.gt, "gte": operator.ge, "lt": operator.lt, "lte": operator.le, "contains": lambda a, b: b in a}

def get_path(data, path, default=None):
    current = data
    for part in str(path or "").split("."):
        if not isinstance(current, dict) or part not in current:
            return default
        current = current[part]
    return current

def put_path(data, path, value):
    parts = str(path).split(".")
    if not path or any(not p or p.startswith("_") for p in parts):
        raise ValueError("Choose a valid output field.")
    current = data
    for part in parts[:-1]:
        if not isinstance(current.get(part), dict): current[part] = {}
        current = current[part]
    current[parts[-1]] = value

def resolve(value, data):
    if isinstance(value, str) and value.startswith("{{") and value.endswith("}}"):
        return get_path(data, value[2:-2].strip())
    if isinstance(value, dict): return {k: resolve(v, data) for k, v in value.items()}
    if isinstance(value, list): return [resolve(v, data) for v in value]
    return value

def evaluate(steps, payload, outcome="success", executor=None, on_step=None):
    if not isinstance(payload, dict): raise ValueError("Sample input must be a JSON object.")
    data, logs, changes = deepcopy(payload), [], []
    budget = [500]
    def walk(items, prefix=""):
        if not isinstance(items, list): raise ValueError("Steps must be a list.")
        index = 0
        while index < len(items):
            if budget[0] <= 0: raise ValueError("Workflow exceeded the step limit.")
            budget[0] -= 1
            step = items[index]; key = f"{prefix}{index}"; kind = step.get("type")
            record = {"key": key, "step": step.get("name", key), "type": kind, "status": "success"}
            logs.append(record)
            if on_step:
                on_step(logs)
            if len(logs)==1 and outcome=="unusual_input": record["warning"]="Unusual input scenario. Check required fields and exception paths."
            if len(logs) == 1 and outcome in {"failure", "timeout"}: raise RuntimeError(f"Simulated {outcome}")
            if kind == "validate":
                if get_path(data, step.get("field")) in (None, ""): raise ValueError(step.get("message", "Required field is missing."))
            elif kind == "transform":
                value = get_path(data, step.get("source")); op = step.get("operation", "copy")
                if op == "uppercase": value = str(value or "").upper()
                elif op == "lowercase": value = str(value or "").lower()
                elif op == "trim": value = str(value or "").strip()
                elif op == "number": value = float(value)
                elif op != "copy": raise ValueError("Unknown transformation.")
                put_path(data, step.get("target") or step.get("source"), value)
            elif kind in {"condition", "branch"}:
                actual = get_path(data, step.get("field")); expected = resolve(step.get("value"), data)
                op = OPS.get(step.get("operator", "eq"))
                if not op: raise ValueError("Unknown condition operator.")
                passed = op(actual, expected); record["result"] = "yes" if passed else "no"
                walk(step.get("then" if passed else "else", []), key + ".")
                if not passed and "else_index" in step:
                    target = int(step["else_index"])
                    if not 0 <= target <= len(items): raise ValueError("Invalid branch destination.")
                    index = target; continue
            elif kind == "loop":
                values = get_path(data, step.get("field"), [])
                if not isinstance(values, list) or len(values) > 100: raise ValueError("Loop needs a list of at most 100 items.")
                old = data.get("item"); had = "item" in data
                for n, value in enumerate(values):
                    data["item"] = value; walk(step.get("body", []), f"{key}.{n}.")
                if had: data["item"] = old
                else: data.pop("item", None)
                record["items_seen"] = len(values)
            elif kind == "action":
                if step.get("operation"):
                    change = {"key": key, "connector_id": step.get("connector_id"), "operation": step["operation"], "input": resolve(step.get("input", {}), data)}
                    changes.append(change)
                    result = executor(change) if executor else step.get("sample_output", {})
                    if executor: record["result"] = result
                    if step.get("output"): put_path(data,step["output"],result)
                else:
                    for field, value in resolve(step.get("set", {}), data).items(): put_path(data, field, value)
            elif kind == "filter":
                values = get_path(data, step.get("source"), [])
                if not isinstance(values, list): raise ValueError("Filter needs a list.")
                op = OPS.get(step.get("operator", "eq"))
                if not op: raise ValueError("Unknown filter operator.")
                put_path(data, step.get("target"), [v for v in values if op(get_path(v, step.get("field")), resolve(step.get("value"), data))])
            elif kind != "trigger": raise ValueError("Unknown step type.")
            index += 1
    try:
        walk(steps); state = "succeeded"
    except (ValueError, TypeError, KeyError, TimeoutError, RuntimeError, OverflowError) as exc:
        state = "failed"
        if not logs: logs.append({"step": "Input", "status": "failed"})
        logs[-1].update(status="failed", error=str(exc))
        if getattr(exc,"retry_after",None): logs[-1]["retry_after"]=exc.retry_after
    return {"logs": logs, "output": data, "changes": changes, "state": state, "external_actions_executed": bool(executor and changes)}
