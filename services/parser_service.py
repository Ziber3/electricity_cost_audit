from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.orm import Session

from electricity_cost_audit_v1.app.db import capture_model_state, commit_with_retry, restore_model_state
from electricity_cost_audit_v1.app.config import settings
from electricity_cost_audit_v1.models import ParserJob
from electricity_cost_audit_v1.parser import parse_document
from electricity_cost_audit_v1.parser.contracts import ParserInput, StandardizedParseResult
from electricity_cost_audit_v1.parser.exceptions import ValidationFailedError
from electricity_cost_audit_v1.schemas.standardized_bill import StandardizedBillInput
from electricity_cost_audit_v1.services.audit_service import execute_standardized_audit


def _save_upload(upload_file: UploadFile) -> Path:
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(upload_file.filename or "").suffix
    saved_path = upload_dir / f"{uuid4().hex}{suffix}"
    with saved_path.open("wb") as file_obj:
        file_obj.write(upload_file.file.read())
    return saved_path


def _derive_parser_job_status(result: StandardizedParseResult) -> str:
    if result.standardized_json is not None and not result.validation_errors:
        return "validated"
    if result.standardized_json is not None:
        return "normalized"
    if result.raw_extraction_json is not None:
        return "parsed"
    return "created"


def _extract_missing_fields(validation_errors: list[str]) -> list[str]:
    missing_fields: list[str] = []
    for item in validation_errors:
        if item.endswith(" is required"):
            missing_fields.append(item[: -len(" is required")])
    return missing_fields


def _derive_confidence_score(result: StandardizedParseResult) -> float:
    score = 1.0
    if result.status == "partial_success":
        score -= 0.2
    elif result.status == "failed":
        score = 0.0
    score -= min(len(result.validation_errors), 4) * 0.12
    score -= min(len(result.warnings), 6) * 0.04
    return round(max(0.0, min(1.0, score)), 4)


def _derive_parse_issue_level(result: StandardizedParseResult) -> str:
    if result.status == "failed" or result.validation_errors:
        return "high"
    if result.status == "partial_success" or result.warnings:
        return "medium"
    return "low"


def _derive_requires_review(
    *,
    result: StandardizedParseResult,
    confidence_score: float,
) -> tuple[bool, str | None]:
    reasons: list[str] = []
    if result.status != "success":
        reasons.append(f"parse_status={result.status}")
    if result.validation_errors:
        reasons.append("validation_errors")
    if result.warnings:
        reasons.append("warnings")
    if confidence_score < 0.85:
        reasons.append(f"confidence_below_threshold:{confidence_score}")
    return bool(reasons), "; ".join(reasons) if reasons else None


def _create_parser_job(
    *,
    db: Session,
    file_path: str,
    filename: str | None,
    task_code: str | None,
    result: StandardizedParseResult,
) -> ParserJob:
    confidence_score = _derive_confidence_score(result)
    requires_review, review_reason = _derive_requires_review(result=result, confidence_score=confidence_score)
    missing_fields = _extract_missing_fields(result.validation_errors)
    parse_issue_count = len(result.validation_errors) + len(result.warnings)
    row = ParserJob(
        task_code=task_code,
        source_type=result.source_type,
        document_type=result.document_type,
        extractor_name=result.extractor_name,
        file_path=file_path,
        filename=filename,
        parse_status=_derive_parser_job_status(result),
        raw_extraction_json=result.raw_extraction_json,
        standardized_json=result.standardized_json,
        validation_errors=result.validation_errors,
        warnings=result.warnings,
        trace_json=result.trace,
        confidence_score=confidence_score,
        requires_review=requires_review,
        review_reason=review_reason,
        missing_fields_json=missing_fields,
        parse_issue_count=parse_issue_count,
        parse_issue_level=_derive_parse_issue_level(result),
    )
    db.add(row)
    commit_with_retry(db, prepare_next_attempt=lambda *_: db.add(row))
    db.refresh(row)
    return row


def _create_failed_parser_job(
    *,
    db: Session,
    file_path: str,
    filename: str | None,
    source_type: str,
    task_code: str | None,
    exc: Exception,
) -> ParserJob:
    row = ParserJob(
        task_code=task_code,
        source_type=source_type,
        document_type="unknown",
        extractor_name="unknown",
        file_path=file_path,
        filename=filename,
        parse_status="failed",
        raw_extraction_json=None,
        standardized_json=None,
        validation_errors=[str(exc)],
        warnings=[],
        trace_json={},
        confidence_score=0.0,
        requires_review=True,
        review_reason=f"parse_exception:{exc.__class__.__name__}",
        missing_fields_json=[],
        parse_issue_count=1,
        parse_issue_level="high",
        error_code=exc.__class__.__name__,
        error_message=str(exc),
    )
    db.add(row)
    commit_with_retry(db, prepare_next_attempt=lambda *_: db.add(row))
    db.refresh(row)
    return row


def parse_document_file(*, file_path: str, source_type: str = "bill", task_code: str | None = None) -> StandardizedParseResult:
    parser_input = ParserInput(
        file_path=file_path,
        source_type=source_type,
        filename=Path(file_path).name,
        task_code=task_code,
    )
    return parse_document(parser_input)


def parse_uploaded_document(
    *,
    db: Session,
    upload_file: UploadFile,
    source_type: str = "bill",
    task_code: str | None = None,
):
    saved_path = _save_upload(upload_file)
    try:
        result = parse_document_file(file_path=str(saved_path), source_type=source_type, task_code=task_code)
        parser_job = _create_parser_job(
            db=db,
            file_path=str(saved_path),
            filename=upload_file.filename,
            task_code=task_code,
            result=result,
        )
        return saved_path, result, parser_job
    except Exception as exc:
        _create_failed_parser_job(
            db=db,
            file_path=str(saved_path),
            filename=upload_file.filename,
            source_type=source_type,
            task_code=task_code,
            exc=exc,
        )
        raise


def audit_from_uploaded_document(
    *,
    db: Session,
    upload_file: UploadFile,
    source_type: str = "bill",
    task_code: str | None = None,
) -> tuple[Path, StandardizedParseResult, ParserJob, dict]:
    saved_path, parse_result, parser_job = parse_uploaded_document(
        db=db,
        upload_file=upload_file,
        source_type=source_type,
        task_code=task_code,
    )

    if parse_result.standardized_json is None:
        raise ValidationFailedError("Parser did not produce standardized_json")
    if parse_result.validation_errors:
        raise ValidationFailedError("; ".join(parse_result.validation_errors))

    standardized_payload = StandardizedBillInput.model_validate(parse_result.standardized_json)
    audit_result = execute_standardized_audit(db, standardized_payload, parser_job_id=parser_job.id)
    parser_job.audit_task_id = audit_result["audit_task_id"]
    parser_job_state = capture_model_state(parser_job, ("audit_task_id",))
    db.add(parser_job)
    commit_with_retry(
        db,
        prepare_next_attempt=lambda *_: (
            restore_model_state(parser_job, parser_job_state),
            db.add(parser_job),
        ),
    )
    db.refresh(parser_job)
    return saved_path, parse_result, parser_job, audit_result
