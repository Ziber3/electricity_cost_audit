from __future__ import annotations

from sqlalchemy.orm import Session

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step
from electricity_cost_audit_v1.rules.engine import run_rule_engine


def rule_engine_node(state: AuditState, *, db: Session | None = None) -> AuditState:
    results = run_rule_engine(
        bill=state["standardized_bill"],
        applied_policies=state.get("applied_policy_set", []),
        compiled_rule_set=state.get("compiled_rule_set", []),
        db=db,
    )
    state["rule_check_results"] = results
    state["workflow_status"] = "rule_checked"
    pass_count = len([item for item in results if item["status"] == "pass"])
    fail_count = len([item for item in results if item["status"] == "fail"])
    warning_count = len([item for item in results if item["status"] == "warning"])
    append_workflow_step(
        state,
        step_name="run_rule_checks",
        step_type="rule",
        summary=f"Executed {len(results)} rules: pass={pass_count}, warning={warning_count}, fail={fail_count}.",
        output_summary={"rule_ids": [item["rule_id"] for item in results]},
    )
    return state
