from __future__ import annotations

from sqlalchemy.orm import Session

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step
from electricity_cost_audit_v1.rules.engine import get_temporal_rule_candidates


def load_temporal_rules_node(state: AuditState, *, db: Session | None = None) -> AuditState:
    rules, summary = get_temporal_rule_candidates(
        bill=state["standardized_bill"],
        applied_policies=state.get("applied_policy_set", []),
        db=db,
    )
    state["temporal_rule_candidates"] = rules
    state["temporal_rule_summary"] = summary
    append_workflow_step(
        state,
        step_name="load_temporal_rules",
        step_type="policy",
        summary=summary,
        output_summary={"rule_ids": [item["rule_id"] for item in rules]},
    )
    return state
