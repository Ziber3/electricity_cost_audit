from __future__ import annotations

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step


RULE_ISSUE_TEMPLATES = {
    "MAX_DEMAND_OVER_CONTRACT": {
        "root_cause": "contract_demand_or_load_spike",
        "needs_human_review": True,
        "recommended_action": "Review contract demand, measured max demand, and billing basis.",
    },
    "POWER_FACTOR_THRESHOLD": {
        "root_cause": "power_factor_below_threshold",
        "needs_human_review": False,
        "recommended_action": "Check power factor assessment basis and reactive compensation device status.",
    },
    "SETTLEMENT_MODE_MARKET_STATUS_MATCH": {
        "root_cause": "market_status_and_settlement_mode_conflict",
        "needs_human_review": True,
        "recommended_action": "Verify market participation status and settlement mode routing.",
    },
    "METER_DATA_QUALITY_LOW": {
        "root_cause": "meter_data_quality_low",
        "needs_human_review": True,
        "recommended_action": "Review meter data quality, validation logs, and estimation evidence.",
    },
    "GRID_AGENT_TOU_POLICY_REQUIRED": {
        "root_cause": "tou_policy_version_mismatch",
        "needs_human_review": True,
        "recommended_action": "Review the provincial TOU policy version and matched billing period.",
    },
    "MARKET_USER_NO_FIXED_TOU_AFTER_2026_03_01": {
        "root_cause": "market_user_policy_branch_mismatch",
        "needs_human_review": True,
        "recommended_action": "Review whether the market-oriented bill is still using a fixed TOU template.",
    },
    "ZJ_TIP_SEASONAL_POLICY_DEMO": {
        "root_cause": "provincial_tou_policy_mismatch",
        "needs_human_review": True,
        "recommended_action": "Review the Zhejiang TOU policy version and tip-segment support.",
    },
    "ACTIVE_REDUCE_CAPACITY_EVENT_CONFLICT": {
        "root_cause": "business_state_change_not_synced",
        "needs_human_review": True,
        "recommended_action": "Review whether reduce-capacity or suspend events were reflected in billing.",
    },
}


def anomaly_reasoner_node(state: AuditState) -> AuditState:
    state["invoked_agents"] = state.get("invoked_agents", []) + ["anomaly_reasoner_agent"]
    state["workflow_status"] = "agent_reviewed"

    issues: list[dict] = []
    evidence_refs = set(state.get("evidence_refs", []))
    next_actions = list(state.get("next_actions", []))

    for result in state.get("rule_check_results", []):
        if result["status"] not in {"fail", "warning"} or not result.get("needs_agent", False):
            continue

        rule_id = result["rule_id"]
        issue_template = RULE_ISSUE_TEMPLATES.get(
            rule_id,
            {
                "root_cause": "rule_or_data_conflict",
                "needs_human_review": True,
                "recommended_action": f"Review rule applicability and supporting evidence for {rule_id}.",
            },
        )
        issues.append(
            {
                "issue_code": rule_id,
                "severity": result["severity"],
                "root_cause": issue_template["root_cause"],
                "estimated_amount_impact": None,
                "needs_human_review": issue_template["needs_human_review"],
                "recommended_action": issue_template["recommended_action"],
            }
        )
        next_actions.append(issue_template["recommended_action"])

        if result.get("evidence_ref"):
            evidence_refs.add(result["evidence_ref"])

    state["issues"] = issues
    state["evidence_refs"] = sorted(evidence_refs)
    state["next_actions"] = next_actions
    append_workflow_step(
        state,
        step_name="anomaly_reasoner",
        step_type="agent",
        summary=f"Generated {len(issues)} issue hypotheses.",
        output_summary={"issue_codes": [item["issue_code"] for item in issues]},
    )
    return state
