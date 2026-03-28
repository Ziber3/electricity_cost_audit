from __future__ import annotations

from sqlalchemy.orm import Session

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.models import PolicyVersion
from electricity_cost_audit_v1.nodes.utils import append_workflow_step
from electricity_cost_audit_v1.rules.engine import identify_applicable_policies


def _serialize_policy(row: PolicyVersion) -> dict:
    return {
        "id": row.id,
        "policy_code": row.policy_code,
        "policy_type": row.policy_type,
        "province_code": row.province_code,
        "city_code": row.city_code,
        "applicable_user_type": row.applicable_user_type,
        "applicable_market_status": row.applicable_market_status,
        "effective_from": row.effective_from,
        "effective_to": row.effective_to,
        "rule_json": row.rule_json,
        "source_title": row.source_title,
        "source_url": row.source_url,
    }


def rule_identifier_node(state: AuditState, *, db: Session) -> AuditState:
    policy_rows = db.query(PolicyVersion).all()
    matched, summary = identify_applicable_policies(
        bill=state["standardized_bill"],
        policy_rows=[_serialize_policy(item) for item in policy_rows],
    )
    state["applied_policy_set"] = matched
    state["policy_reasoning_summary"] = summary
    state["invoked_agents"] = state.get("invoked_agents", []) + ["rule_identifier_agent"]
    append_workflow_step(
        state,
        step_name="load_policy_candidates",
        step_type="policy",
        summary=summary,
        output_summary={"policy_codes": [item.get("policy_code", "unknown") for item in matched]},
    )
    return state
