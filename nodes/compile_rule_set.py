from __future__ import annotations

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step
from electricity_cost_audit_v1.rules.engine import compile_rule_set


def compile_rule_set_node(state: AuditState) -> AuditState:
    compiled_rules, summary = compile_rule_set(
        base_rules=state.get("base_rule_candidates", []),
        temporal_rules=state.get("temporal_rule_candidates", []),
        applied_policies=state.get("applied_policy_set", []),
    )
    state["compiled_rule_set"] = compiled_rules
    state["rule_compilation_summary"] = summary
    append_workflow_step(
        state,
        step_name="compile_rule_set",
        step_type="rule",
        summary=summary,
        output_summary={
            "rule_ids": [item["rule_id"] for item in compiled_rules],
            "base_rule_count": len(state.get("base_rule_candidates", [])),
            "temporal_rule_count": len(state.get("temporal_rule_candidates", [])),
        },
    )
    return state
