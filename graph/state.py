from __future__ import annotations

from typing import TypedDict


class AuditState(TypedDict, total=False):
    audit_task_id: int
    audit_task_code: str
    standardized_bill: dict
    workflow_status: str
    applied_policy_set: list[dict]
    policy_reasoning_summary: str
    base_rule_candidates: list[dict]
    temporal_rule_candidates: list[dict]
    temporal_rule_summary: str
    compiled_rule_set: list[dict]
    rule_compilation_summary: str
    rule_check_results: list[dict]
    triage_status: str
    risk_level: str
    needs_agent_review: bool
    needs_human_review: bool
    review_reason: str
    invoked_agents: list[str]
    issues: list[dict]
    evidence_refs: list[str]
    next_actions: list[str]
    workflow_steps: list[dict]
    report_markdown: str
    report_payload: dict
