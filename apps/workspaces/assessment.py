from decimal import Decimal, ROUND_HALF_UP
import math

VALUE_WEIGHT = 0.40
READINESS_WEIGHT = 0.30
EFFORT_WEIGHT = 0.20
RISK_WEIGHT = 0.10


def assess(process):
    """Deterministic estimate: every assumption is returned with the result."""
    share = Decimal("0.50") if process.risk == "high" else Decimal("0.65") if process.risk == "medium" else Decimal("0.75")
    annual_hours = Decimal(process.weekly_volume * process.manual_minutes * 52) / Decimal(60)
    saved_hours = (annual_hours * share).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    annual_value = (saved_hours * process.hourly_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    missing = []
    if not process.owner_id: missing.append("Assign a process owner")
    if not process.systems: missing.append("Confirm tools and system access")
    if not process.inputs or not process.outputs: missing.append("Document inputs and outputs")
    if not process.steps: missing.append("Map the current process steps")
    if process.data_classification in {"confidential", "restricted"}: missing.append("Complete a privacy and security review")
    if process.risk == "high": missing.append("Obtain policy and risk approval")
    completeness = sum([bool(process.owner_id), bool(process.systems), bool(process.inputs), bool(process.outputs), bool(process.steps), bool(process.weekly_volume), bool(process.manual_minutes)])
    readiness = round(completeness / 7 * 100)
    effort = min(100, 25 + len(process.steps) * 4 + len(process.systems) * 5 + (20 if process.risk == "high" else 0) + (10 if process.data_classification in {"confidential", "restricted"} else 0))
    risk = {"low": 20, "medium": 55, "high": 90}.get(process.risk, 55)
    value = min(100, round(float(annual_value / Decimal("1000")) * 5))
    score = round(value * VALUE_WEIGHT + readiness * READINESS_WEIGHT + (100 - effort) * EFFORT_WEIGHT + (100 - risk) * RISK_WEIGHT)
    implementation_hours = 12 + len(process.steps) * 4 + len(process.systems) * 8 + {"low": 0, "medium": 8, "high": 24}.get(process.risk, 8) + (16 if process.data_classification in {"confidential", "restricted"} else 0)
    implementation_cost = (Decimal(implementation_hours) * process.hourly_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    monthly_run_cost = (annual_value * Decimal("0.05") / Decimal(12)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    time_to_value = max(7, math.ceil(implementation_hours / 8 * 2))
    assumptions = {
        "formula": "weekly volume × manual minutes per item × 52 weeks × automatable share",
        "weekly_volume": process.weekly_volume,
        "manual_minutes_per_item": process.manual_minutes,
        "weeks_per_year": 52,
        "automatable_share": int(share * 100),
        "hourly_cost": str(process.hourly_cost),
        "implementation_effort_hours": implementation_hours,
        "implementation_cost_formula": "estimated implementation hours × entered hourly cost; edit this planning estimate",
        "monthly_run_cost_formula": "5% of estimated annual value / 12; planning placeholder only",
        "time_to_value_formula": "2 calendar days per 8 implementation hours, minimum 7 days",
        "annual_manual_hours": str(annual_hours.quantize(Decimal("0.1"))),
        "score_weights": {"value": 40, "readiness": 30, "effort": 20, "risk": 10},
        "caveat": "Planning estimate only; validate with a pilot and measured outcomes.",
    }
    return {"share": int(share * 100), "hours": saved_hours, "value": annual_value, "implementation_cost": implementation_cost, "monthly_run_cost": monthly_run_cost, "time_to_value_days": time_to_value, "readiness": readiness, "effort": effort, "risk": risk, "value_score": value, "score": score, "assumptions": assumptions, "prerequisites": missing}
