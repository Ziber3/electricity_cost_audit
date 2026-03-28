# Audit Findings Design

Updated: 2026-03-27

## Purpose

- `rule_check_results` stores per-rule execution facts.
- `audit_findings` stores normalized business anomalies for review, replay, and case tracking.
- A single abnormal rule hit may become one finding; if an agent later adds root-cause context, the same finding is enriched rather than treated as a separate execution fact.

## Current landing rule

- `pass` and `skipped` rules do not create findings.
- `fail` and `warning` rules create findings.
- If `issues` exists for the same `rule_id` or `issue_code`, the finding is upgraded with root-cause and review metadata.

## Suggested field semantics

- `audit_task_id`: business task identity
- `audit_run_id`: execution instance identity
- `finding_code`: stable anomaly code for display and aggregation
- `rule_id`: source rule when the finding comes from a rule hit
- `finding_type`: normalized category such as `rule_violation`, `rule_warning`, `data_quality`, `policy_review`
- `source_type`: `rule_result` or `agent_issue`
- `source_step_name`: workflow step where the finding became explicit
- `severity`: business severity
- `status`: lifecycle state, default `open`
- `rule_status`: original rule outcome such as `fail` or `warning`
- `rule_layer`: `base` or `temporal`
- `needs_agent_review`: whether the finding required or used agent reasoning
- `needs_human_review`: whether the finding should be queued for manual review
- `estimated_amount_impact`: optional amount impact estimate
- `summary`: short business-facing summary
- `root_cause`: structured root-cause hypothesis
- `recommendation_text`: suggested next action when available
- `expected_value` / `actual_value` / `deviation_value`: normalized factual payload
- `evidence_refs_json`: structured evidence references for traceability
- `details_json`: raw merged payload for replay and debugging

## Separation of concerns

- `rule_check_results` answers: "What did each rule executor produce?"
- `audit_findings` answers: "What business anomaly should reviewers and downstream systems care about?"

This separation lets us keep deterministic execution facts while building a cleaner review and reporting layer on top.
