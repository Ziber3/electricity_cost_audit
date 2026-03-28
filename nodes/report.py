from __future__ import annotations

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.utils import append_workflow_step


def report_node(state: AuditState) -> AuditState:
    state["invoked_agents"] = state.get("invoked_agents", []) + ["report_agent"]
    state["workflow_status"] = "reported"

    rule_results = state.get("rule_check_results", [])
    failed_or_warning = [item for item in rule_results if item["status"] in {"fail", "warning"}]
    issues = state.get("issues", [])
    overall_result = "abnormal" if failed_or_warning else "normal"
    if state.get("needs_agent_review", False) and issues:
        overall_result = "need_agent_review"

    lines = [
        "# 电费审计报告",
        "",
        "## 审计结论摘要",
        "",
        f"- 审计任务: `{state['audit_task_code']}`",
        f"- 风险等级: `{state.get('risk_level', 'low')}`",
        f"- 处理结果: `{overall_result}`",
        f"- 是否进入 Agent 复核: `{state.get('needs_agent_review', False)}`",
        f"- 是否进入人工复核: `{state.get('needs_human_review', False)}`",
        "",
        "## 规则装配概览",
        "",
        f"- 基础规则数量: `{len(state.get('base_rule_candidates', []))}`",
        f"- 时效规则数量: `{len(state.get('temporal_rule_candidates', []))}`",
        f"- 规则编译摘要: `{state.get('rule_compilation_summary', 'n/a')}`",
        "",
        "## 适用政策",
        "",
    ]
    for policy in state.get("applied_policy_set", []):
        lines.append(f"- `{policy.get('policy_code', 'unknown')}`")

    lines.extend(["", "## 规则检查结果", ""])
    for item in rule_results:
        lines.append(
            f"- `{item['rule_id']}` | layer=`{item.get('rule_layer', 'unknown')}` | "
            f"status=`{item['status']}` | severity=`{item['severity']}` | "
            f"needs_agent=`{item['needs_agent']}`"
        )

    lines.extend(["", "## 发现的问题", ""])
    if issues:
        for issue in issues:
            lines.append(
                f"- `{issue['issue_code']}` | root_cause=`{issue['root_cause']}` | "
                f"human_review=`{issue['needs_human_review']}`"
            )
    else:
        lines.append("- 当前未发现需要 Agent 深入归因的问题。")

    lines.extend(["", "## 下一步建议", ""])
    if state.get("next_actions"):
        for item in state["next_actions"]:
            lines.append(f"- {item}")
    else:
        lines.append("- 当前账单可先按规则引擎结论处理，无需额外复核。")

    lines.extend(["", "## 证据引用", ""])
    if state.get("evidence_refs"):
        for item in state["evidence_refs"]:
            lines.append(f"- `{item}`")
    else:
        lines.append("- 无")

    state["report_markdown"] = "\n".join(lines).strip() + "\n"
    append_workflow_step(
        state,
        step_name="build_report",
        step_type="report",
        summary=f"Built final report with result={overall_result}.",
        output_summary={"overall_result": overall_result},
    )
    state["report_payload"] = {
        "audit_task_code": state["audit_task_code"],
        "overall_result": overall_result,
        "risk_level": state.get("risk_level", "low"),
        "needs_human_review": state.get("needs_human_review", False),
        "review_reason": state.get("review_reason", ""),
        "applied_policy_set": [item.get("policy_code", "unknown") for item in state.get("applied_policy_set", [])],
        "invoked_agents": state.get("invoked_agents", []),
        "issues": issues,
        "evidence_refs": state.get("evidence_refs", []),
        "next_actions": state.get("next_actions", []),
        "workflow_steps": state.get("workflow_steps", []),
        "compiled_rule_set": [
            {
                "rule_id": item.get("rule_id"),
                "rule_layer": item.get("rule_layer"),
                "executor_key": item.get("executor_key"),
            }
            for item in state.get("compiled_rule_set", [])
        ],
    }
    return state
