from __future__ import annotations

import json
from datetime import date, datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from electricity_cost_audit_v1.app.db import capture_model_state, commit_with_retry, restore_model_state
from electricity_cost_audit_v1.graph.workflow import run_audit_workflow
from electricity_cost_audit_v1.models import (
    AuditFinding,
    AuditRun,
    AuditRunStep,
    AuditTask,
    ParserJob,
    PolicyVersion,
    RuleCheckResult,
)
from electricity_cost_audit_v1.schemas.standardized_bill import PolicyVersionCreateRequest, StandardizedBillInput


def create_policy_version(db: Session, payload: PolicyVersionCreateRequest) -> PolicyVersion:
    row = PolicyVersion(**payload.model_dump())
    db.add(row)
    commit_with_retry(db, prepare_next_attempt=lambda *_: db.add(row))
    db.refresh(row)
    return row


def create_audit_task(db: Session, payload: StandardizedBillInput) -> AuditTask:
    row = AuditTask(
        audit_task_code=payload.audit_task_code,
        customer_id=payload.customer.customer_id,
        bill_month=payload.bill_header.bill_month,
        province_code=payload.customer.province_code,
        market_participation_status=payload.customer.market_participation_status,
        status="created",
        standardized_payload=payload.model_dump(mode="json"),
    )
    db.add(row)
    commit_with_retry(db, prepare_next_attempt=lambda *_: db.add(row))
    db.refresh(row)
    return row


def _json_default(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f"Object of type {value.__class__.__name__} is not JSON serializable")


def _to_jsonable(value):
    return json.loads(json.dumps(value, default=_json_default, ensure_ascii=False))


def _coerce_datetime(value):
    if value is None or isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return None
    return None


def _classify_run_error(exc: Exception) -> tuple[str, str, bool]:
    name = exc.__class__.__name__.lower()
    if "timeout" in name:
        return "timeout", "workflow", True
    if "integrity" in name or "database" in name or "sql" in name:
        return "db", "mysql", False
    if "validation" in name:
        return "validation", "workflow", False
    return "unknown", "workflow", False


def _derive_source_quality(parser_job: ParserJob | None) -> tuple[str, float | None]:
    if parser_job is None:
        return "trusted", None
    confidence = parser_job.confidence_score
    if parser_job.requires_review:
        if confidence is not None and confidence < 0.6:
            return "low_confidence", confidence
        return "incomplete", confidence
    if confidence is not None and confidence < 0.85:
        return "low_confidence", confidence
    return "trusted", confidence


def _get_next_run_no(db: Session, *, audit_task_id: int) -> int:
    latest_run_no = db.query(func.max(AuditRun.run_no)).filter(AuditRun.audit_task_id == audit_task_id).scalar()
    return int(latest_run_no or 0) + 1


def _restore_persistence_batch(
    db: Session,
    *,
    stateful_entities: list[tuple[object, dict[str, object]]] | None = None,
    pending_entities: list[object] | None = None,
) -> None:
    for instance, state in stateful_entities or []:
        restore_model_state(instance, state)
        db.add(instance)
    if pending_entities:
        db.add_all(pending_entities)


def create_audit_run(
    db: Session,
    *,
    audit_task_id: int,
    parser_job_id: int | None = None,
    workflow_version: str = "audit_workflow_v2_skeleton",
) -> AuditRun:
    parser_job = db.get(ParserJob, parser_job_id) if parser_job_id is not None else None
    source_quality_status, parser_confidence_score = _derive_source_quality(parser_job)
    row = AuditRun(
        audit_task_id=audit_task_id,
        parser_job_id=parser_job_id,
        run_no=_get_next_run_no(db, audit_task_id=audit_task_id),
        workflow_version=workflow_version,
        status="running",
        execution_status="running",
        review_status="not_required",
        current_step_name="create_run",
        source_quality_status=source_quality_status,
        parser_confidence_score=parser_confidence_score,
        started_at=datetime.utcnow(),
    )
    db.add(row)
    commit_with_retry(db, prepare_next_attempt=lambda *_: db.add(row))
    db.refresh(row)
    return row


def _persist_rule_results(*, audit_task_id: int, rule_results: list[dict]) -> list[RuleCheckResult]:
    return [
        RuleCheckResult(
            audit_task_id=audit_task_id,
            rule_id=item["rule_id"],
            status=item["status"],
            severity=item["severity"],
            needs_agent=item["needs_agent"],
            expected_value=item.get("expected_value"),
            actual_value=item.get("actual_value"),
            deviation_value=item.get("deviation_value"),
            evidence_ref=item.get("evidence_ref"),
            message=item.get("message"),
        )
        for item in rule_results
    ]


def _persist_workflow_steps(*, audit_run_id: int, workflow_steps: list[dict]) -> list[AuditRunStep]:
    rows: list[AuditRunStep] = []
    for item in workflow_steps:
        rows.append(
            AuditRunStep(
                audit_run_id=audit_run_id,
                step_seq=int(item.get("seq", len(rows) + 1)),
                step_name=item.get("step_name", "unknown_step"),
                step_type=item.get("step_type", "system"),
                status=item.get("status", "succeeded"),
                summary=item.get("summary"),
                input_summary_json=_to_jsonable(item.get("input_summary")) if item.get("input_summary") is not None else None,
                output_summary_json=_to_jsonable(item.get("output_summary")) if item.get("output_summary") is not None else None,
                decision_json=_to_jsonable(item.get("decision")) if item.get("decision") is not None else None,
                step_payload_json=_to_jsonable(item.get("data")) if item.get("data") is not None else None,
                error_category=item.get("error_category"),
                error_code=item.get("error_code"),
                error_message=item.get("error_message"),
                exception_class=item.get("exception_class"),
                is_retriable=bool(item.get("is_retriable", False)),
                attempt_no=int(item.get("attempt_no", 1)),
                duration_ms=item.get("duration_ms"),
                started_at=_coerce_datetime(item.get("started_at")),
                finished_at=_coerce_datetime(item.get("finished_at")),
            )
        )
    return rows


def _merge_finding_evidence_refs(*values) -> list[str] | None:
    merged: list[str] = []
    for value in values:
        if value is None:
            continue
        if isinstance(value, str):
            candidates = [value]
        elif isinstance(value, (list, tuple, set)):
            candidates = [item for item in value if isinstance(item, str)]
        else:
            continue
        for item in candidates:
            if item not in merged:
                merged.append(item)
    return merged or None


def _derive_finding_type(*, rule_result: dict | None, issue: dict | None) -> str:
    root_cause = str((issue or {}).get("root_cause") or "").lower()
    finding_code = str((issue or {}).get("issue_code") or (rule_result or {}).get("rule_id") or "").lower()
    rule_status = str((rule_result or {}).get("status") or "").lower()

    if "data_quality" in root_cause or "data_quality" in finding_code:
        return "data_quality"
    if "policy" in root_cause or "policy" in finding_code or "market_settlement" in root_cause:
        return "policy_review"
    if rule_status == "warning":
        return "rule_warning"
    if issue is not None:
        return "rule_violation_hypothesis"
    return "rule_violation"


def _build_finding_summary(*, rule_result: dict | None, issue: dict | None) -> str | None:
    message = (rule_result or {}).get("message")
    root_cause = (issue or {}).get("root_cause")
    if message and root_cause:
        return f"{message} Root cause hypothesis: {root_cause}."
    if message:
        return str(message)
    if root_cause:
        return f"Detected business anomaly with root_cause={root_cause}."
    return None


def _persist_audit_findings(*, audit_task_id: int, audit_run_id: int, state: dict) -> list[AuditFinding]:
    rule_results = state.get("rule_check_results", [])
    issues = state.get("issues", [])
    issue_by_code = {
        item.get("issue_code"): item
        for item in issues
        if isinstance(item, dict) and item.get("issue_code")
    }

    rows: list[AuditFinding] = []
    matched_issue_codes: set[str] = set()

    for result in rule_results:
        if result.get("status") not in {"fail", "warning"}:
            continue

        finding_code = result.get("rule_id", "unknown_rule")
        issue = issue_by_code.get(finding_code)
        if issue is not None:
            matched_issue_codes.add(finding_code)

        rows.append(
            AuditFinding(
                audit_task_id=audit_task_id,
                audit_run_id=audit_run_id,
                finding_code=finding_code,
                rule_id=result.get("rule_id"),
                finding_type=_derive_finding_type(rule_result=result, issue=issue),
                source_type="agent_issue" if issue is not None else "rule_result",
                source_step_name="anomaly_reasoner" if issue is not None else "run_rule_checks",
                severity=(issue or {}).get("severity") or result.get("severity", "low"),
                status="open",
                rule_status=result.get("status"),
                rule_layer=result.get("rule_layer"),
                needs_agent_review=bool(result.get("needs_agent", False)) or issue is not None,
                needs_human_review=bool((issue or {}).get("needs_human_review", False)),
                estimated_amount_impact=(issue or {}).get("estimated_amount_impact"),
                summary=_build_finding_summary(rule_result=result, issue=issue),
                root_cause=(issue or {}).get("root_cause"),
                recommendation_text=(issue or {}).get("recommended_action"),
                expected_value=_to_jsonable(result.get("expected_value")) if result.get("expected_value") is not None else None,
                actual_value=_to_jsonable(result.get("actual_value")) if result.get("actual_value") is not None else None,
                deviation_value=_to_jsonable(result.get("deviation_value")) if result.get("deviation_value") is not None else None,
                evidence_refs_json=_merge_finding_evidence_refs(
                    result.get("evidence_ref"),
                    (issue or {}).get("evidence_refs"),
                    (issue or {}).get("evidence_ref"),
                ),
                details_json=_to_jsonable(
                    {
                        "rule_result": result,
                        "agent_issue": issue,
                    }
                ),
            )
        )

    for issue_code, issue in issue_by_code.items():
        if issue_code in matched_issue_codes:
            continue
        rows.append(
            AuditFinding(
                audit_task_id=audit_task_id,
                audit_run_id=audit_run_id,
                finding_code=issue_code,
                rule_id=None,
                finding_type=_derive_finding_type(rule_result=None, issue=issue),
                source_type="agent_issue",
                source_step_name="anomaly_reasoner",
                severity=issue.get("severity", "medium"),
                status="open",
                rule_status=None,
                rule_layer=None,
                needs_agent_review=True,
                needs_human_review=bool(issue.get("needs_human_review", False)),
                estimated_amount_impact=issue.get("estimated_amount_impact"),
                summary=_build_finding_summary(rule_result=None, issue=issue),
                root_cause=issue.get("root_cause"),
                recommendation_text=issue.get("recommended_action"),
                expected_value=None,
                actual_value=None,
                deviation_value=None,
                evidence_refs_json=_merge_finding_evidence_refs(issue.get("evidence_refs"), issue.get("evidence_ref")),
                details_json=_to_jsonable({"rule_result": None, "agent_issue": issue}),
            )
        )

    return rows


def execute_standardized_audit(
    db: Session,
    payload: StandardizedBillInput,
    *,
    parser_job_id: int | None = None,
) -> dict:
    task = create_audit_task(db, payload)
    audit_run = create_audit_run(db, audit_task_id=task.id, parser_job_id=parser_job_id)

    try:
        state = run_audit_workflow(
            {
                "audit_task_id": task.id,
                "audit_task_code": task.audit_task_code,
                "standardized_bill": payload.model_dump(mode="json"),
            },
            db=db,
        )
    except Exception as exc:
        error_category, error_source, is_retriable = _classify_run_error(exc)
        audit_run.status = "failed"
        audit_run.execution_status = "failed"
        audit_run.outcome_status = "system_failed"
        audit_run.current_step_name = audit_run.current_step_name or "workflow_exception"
        audit_run.error_category = error_category
        audit_run.error_source = error_source
        audit_run.is_retriable = is_retriable
        audit_run.error_code = exc.__class__.__name__
        audit_run.error_message = str(exc)
        audit_run.finished_at = datetime.utcnow()
        task.status = "failed"
        task_state = capture_model_state(task, ("status",))
        audit_run_state = capture_model_state(
            audit_run,
            (
                "status",
                "execution_status",
                "outcome_status",
                "current_step_name",
                "error_category",
                "error_source",
                "is_retriable",
                "error_code",
                "error_message",
                "finished_at",
            ),
        )
        db.add(audit_run)
        db.add(task)
        commit_with_retry(
            db,
            prepare_next_attempt=lambda retries_used, _retry_reason: _restore_persistence_batch(
                db,
                stateful_entities=[
                    (task, task_state),
                    (audit_run, {**audit_run_state, "retry_count": retries_used}),
                ],
            ),
        )
        raise

    rule_rows = _persist_rule_results(audit_task_id=task.id, rule_results=state.get("rule_check_results", []))
    step_rows = _persist_workflow_steps(audit_run_id=audit_run.id, workflow_steps=state.get("workflow_steps", []))
    finding_rows = _persist_audit_findings(audit_task_id=task.id, audit_run_id=audit_run.id, state=state)
    if rule_rows:
        db.add_all(rule_rows)
    if step_rows:
        db.add_all(step_rows)
    if finding_rows:
        db.add_all(finding_rows)

    report_payload = state.get("report_payload", {})
    task.status = state.get("workflow_status", "reported")
    task.overall_result = report_payload.get("overall_result", "normal")
    task.risk_level = report_payload.get("risk_level", "low")
    task.final_report_json = _to_jsonable(report_payload)
    task.report_markdown = state.get("report_markdown", "")

    latest_step = state.get("workflow_steps", [])[-1] if state.get("workflow_steps") else None
    latest_error_step = next(
        (item for item in reversed(state.get("workflow_steps", [])) if item.get("status") == "failed"),
        None,
    )
    audit_run.status = "completed"
    audit_run.execution_status = "succeeded"
    audit_run.outcome_status = report_payload.get("overall_result", "normal")
    audit_run.review_status = "pending" if bool(state.get("needs_human_review", False)) else "not_required"
    audit_run.current_step_name = latest_step.get("step_name") if latest_step else None
    audit_run.latest_error_step_seq = latest_error_step.get("seq") if latest_error_step else None
    audit_run.overall_result = report_payload.get("overall_result", "normal")
    audit_run.risk_level = report_payload.get("risk_level", "low")
    audit_run.needs_agent_review = bool(state.get("needs_agent_review", False))
    audit_run.needs_human_review = bool(state.get("needs_human_review", False))
    audit_run.policy_snapshot_json = _to_jsonable(state.get("applied_policy_set", []))
    audit_run.compiled_rule_set_json = _to_jsonable(state.get("compiled_rule_set", []))
    audit_run.report_payload_json = _to_jsonable(report_payload)
    audit_run.error_category = None
    audit_run.error_source = None
    audit_run.error_code = None
    audit_run.error_message = None
    audit_run.is_retriable = False
    audit_run.finished_at = datetime.utcnow()
    task_state = capture_model_state(
        task,
        (
            "status",
            "overall_result",
            "risk_level",
            "final_report_json",
            "report_markdown",
        ),
    )
    audit_run_state = capture_model_state(
        audit_run,
        (
            "status",
            "execution_status",
            "outcome_status",
            "review_status",
            "current_step_name",
            "latest_error_step_seq",
            "overall_result",
            "risk_level",
            "needs_agent_review",
            "needs_human_review",
            "policy_snapshot_json",
            "compiled_rule_set_json",
            "report_payload_json",
            "error_category",
            "error_source",
            "error_code",
            "error_message",
            "is_retriable",
            "finished_at",
        ),
    )

    db.add(task)
    db.add(audit_run)
    commit_with_retry(
        db,
        prepare_next_attempt=lambda retries_used, _retry_reason: _restore_persistence_batch(
            db,
            stateful_entities=[
                (task, task_state),
                (audit_run, {**audit_run_state, "retry_count": retries_used}),
            ],
            pending_entities=[*rule_rows, *step_rows, *finding_rows],
        ),
    )
    db.refresh(task)
    db.refresh(audit_run)

    return {
        "audit_task_id": task.id,
        "audit_task_code": task.audit_task_code,
        "status": task.status,
        "overall_result": task.overall_result or "normal",
        "risk_level": task.risk_level or "low",
        "needs_human_review": bool(state.get("needs_human_review", False)),
        "review_status": audit_run.review_status,
        "source_quality_status": audit_run.source_quality_status,
        "applied_policy_set": [item.get("policy_code", "unknown") for item in state.get("applied_policy_set", [])],
        "invoked_agents": state.get("invoked_agents", []),
        "rule_check_results": state.get("rule_check_results", []),
        "issues": state.get("issues", []),
        "evidence_refs": state.get("evidence_refs", []),
        "next_actions": state.get("next_actions", []),
        "report_markdown": state.get("report_markdown", ""),
    }
