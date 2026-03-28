from __future__ import annotations

from sqlalchemy.orm import Session

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step
from electricity_cost_audit_v1.rules.engine import get_base_rule_candidates


def load_base_rules_node(state: AuditState, *, db: Session | None = None) -> AuditState:
    rules = get_base_rule_candidates(db=db)
    state["base_rule_candidates"] = rules
    append_workflow_step(
        state,
        step_name="load_base_rules",
        step_type="rule",
        summary=f"Loaded {len(rules)} base rules.",
        output_summary={"rule_ids": [item["rule_id"] for item in rules]},
    )
    return state
