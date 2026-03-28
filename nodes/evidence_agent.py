from __future__ import annotations

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step


def evidence_agent_node(state: AuditState) -> AuditState:
    state["invoked_agents"] = state.get("invoked_agents", []) + ["evidence_agent"]

    evidence_refs = set(state.get("evidence_refs", []))
    for item in state.get("applied_policy_set", []):
        policy_code = item.get("policy_code")
        if policy_code:
            evidence_refs.add(f"policy::{policy_code}")

    state["evidence_refs"] = sorted(evidence_refs)
    append_workflow_step(
        state,
        step_name="evidence_collector",
        step_type="agent",
        summary=f"Collected {len(state['evidence_refs'])} evidence references.",
        output_summary={"evidence_refs": state["evidence_refs"]},
    )
    return state
