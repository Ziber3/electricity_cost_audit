from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from electricity_cost_audit_v1.schemas.standardized_bill import AuditExecuteResponse


class ParseDocumentResponse(BaseModel):
    parser_job_id: int | None = None
    status: str
    document_type: str
    source_type: str
    extractor_name: str
    standardized_json: dict[str, Any] | None
    raw_extraction_json: dict[str, Any] | None
    validation_errors: list[str]
    warnings: list[str]
    trace: dict[str, Any]
    confidence_score: float | None = None
    requires_review: bool | None = None
    review_reason: str | None = None
    missing_fields: list[str] | None = None
    parse_issue_count: int | None = None
    parse_issue_level: str | None = None
    error_code: str | None = None
    error_message: str | None = None


class AuditFromFileResponse(BaseModel):
    saved_file_path: str
    parse_result: ParseDocumentResponse
    audit_result: AuditExecuteResponse
