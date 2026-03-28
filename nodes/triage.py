from __future__ import annotations

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step
from electricity_cost_audit_v1.rules.engine import summarize_risk


def triage_node(state: AuditState) -> AuditState:
    risk_level, needs_agent_review = summarize_risk(state.get("rule_check_results", []))
    state["risk_level"] = risk_level
    state["needs_agent_review"] = needs_agent_review
    state["triage_status"] = "triaged"
    state["workflow_status"] = "triaged"
    append_workflow_step(
        state,
        step_name="triage",
        step_type="decision",
        summary=f"Triage result: risk={risk_level}, needs_agent_review={needs_agent_review}.",
        decision={
            "risk_level": risk_level,
            "needs_agent_review": needs_agent_review,
        },
    )
    return state
