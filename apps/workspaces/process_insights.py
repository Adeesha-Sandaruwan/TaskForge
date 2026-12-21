from difflib import SequenceMatcher

def discover_insights(process, workspace_processes):
    insights = []
    if process.manual_entry_percent >= 30:
        insights.append({"kind":"manual","title":"High manual entry", "detail":f"About {process.manual_entry_percent}% of work uses manual entry. Validate whether fields can be safely reused."})
    if process.approval_wait_minutes and process.approval_wait_minutes >= max(60, process.cycle_minutes // 2):
        insights.append({"kind":"approval","title":"Approval wait may be a bottleneck", "detail":f"Recorded approval wait is {process.approval_wait_minutes} minutes compared with a {process.cycle_minutes}-minute cycle."})
    if process.error_rate >= 5 or process.exception_rate >= 10:
        insights.append({"kind":"quality","title":"Review recurring errors and exceptions", "detail":f"Recorded error rate is {process.error_rate}% and exception rate is {process.exception_rate}%."})
    if len(process.handoffs) >= 3:
        insights.append({"kind":"handoff","title":"Several team handoffs", "detail":f"The process lists {len(process.handoffs)} handoffs. Confirm ownership at each transition."})
    if process.weekly_volume >= 100 and process.manual_minutes >= 10:
        insights.append({"kind":"volume","title":"High recurring manual workload", "detail":f"At current inputs, this process uses about {process.weekly_volume * process.manual_minutes / 60:.1f} manual hours each week."})
    for other in workspace_processes:
        if other.pk == process.pk:
            continue
        same_team = bool(process.team and other.team and process.team.casefold() == other.team.casefold())
        common_tools = set(x.casefold() for x in process.systems) & set(x.casefold() for x in other.systems)
        similar_title = SequenceMatcher(None, process.title.casefold(), other.title.casefold()).ratio() >= .58
        if (same_team and common_tools and similar_title) or (same_team and common_tools and len(set(process.inputs) & set(other.inputs)) >= 2):
            insights.append({"kind":"overlap","title":"Possible duplicate work", "detail":f"This process overlaps with “{other.title}” in team or tools. Review the two maps together; this is a review signal, not a confirmed duplicate."})
            break
    return insights
