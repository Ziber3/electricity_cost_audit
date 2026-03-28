from __future__ import annotations

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step


def ingest_node(state: AuditState) -> AuditState:
    state["workflow_status"] = "created"
    state["invoked_agents"] = []
    state["issues"] = []
    state["evidence_refs"] = []
    state["next_actions"] = []
    state["base_rule_candidates"] = []
    state["temporal_rule_candidates"] = []
    state["compiled_rule_set"] = []
    state["workflow_steps"] = []
    state["needs_human_review"] = False
    state["review_reason"] = ""
    append_workflow_step(
        state,
        step_name="ingest",
        step_type="system",
        summary="Initialized workflow state.",
        output_summary={"audit_task_code": state.get("audit_task_code")},
    )
    return state
