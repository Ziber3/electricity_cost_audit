from __future__ import annotations

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step


def review_gate_node(state: AuditState) -> AuditState:
    risk_level = state.get("risk_level", "low")
    needs_agent_review = bool(state.get("needs_agent_review", False))
    needs_human_review = risk_level in {"high", "critical"} and needs_agent_review
    review_reason = "high_risk_agent_review" if needs_human_review else ""

    state["needs_human_review"] = needs_human_review
    state["review_reason"] = review_reason
    append_workflow_step(
        state,
        step_name="review_gate",
        step_type="review",
        summary=(
            "Escalated to human review."
            if needs_human_review
            else "No human review required at this stage."
        ),
        decision={
            "risk_level": risk_level,
            "needs_agent_review": needs_agent_review,
            "needs_human_review": needs_human_review,
            "review_reason": review_reason,
        },
    )
    return state
