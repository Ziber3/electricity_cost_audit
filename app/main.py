from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from electricity_cost_audit_v1.app.config import settings
from electricity_cost_audit_v1.app.demo_data import DEMO_POLICIES, load_sample_bill
from electricity_cost_audit_v1.app.db import SessionLocal, engine, ensure_runtime_schema, get_db
from electricity_cost_audit_v1.models import Base
from electricity_cost_audit_v1.parser.exceptions import ParserError, ValidationFailedError
from electricity_cost_audit_v1.schemas.parser import AuditFromFileResponse, ParseDocumentResponse
from electricity_cost_audit_v1.schemas.standardized_bill import (
    AuditExecuteResponse,
    PolicyVersionCreateRequest,
    PolicyVersionResponse,
    StandardizedBillInput,
)
from electricity_cost_audit_v1.services.audit_service import create_policy_version, execute_standardized_audit
from electricity_cost_audit_v1.services.parser_service import audit_from_uploaded_document, parse_uploaded_document
from electricity_cost_audit_v1.services.rule_library_service import sync_demo_rule_library


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_runtime_schema()
    db = SessionLocal()
    try:
        sync_demo_rule_library(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_INDEX = PACKAGE_ROOT / "frontend" / "index.html"
STATIC_DIR = PACKAGE_ROOT / "static"

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def frontend_index() -> FileResponse:
    return FileResponse(FRONTEND_INDEX)


@app.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@app.get("/api/v1/demo/standardized-bill")
def demo_standardized_bill() -> dict:
    return load_sample_bill()


@app.post("/api/v1/demo/init-policies")
def init_demo_policies(
    db: Session = Depends(get_db),
) -> dict:
    created = 0
    existing = 0
    failed: list[str] = []

    for payload in DEMO_POLICIES:
        try:
            create_policy_version(db, PolicyVersionCreateRequest(**payload))
            created += 1
        except IntegrityError:
            db.rollback()
            existing += 1
        except Exception:
            db.rollback()
            failed.append(payload["policy_code"])

    rule_library_sync = sync_demo_rule_library(db)

    return {
        "created": created,
        "existing": existing,
        "failed": failed,
        "total": len(DEMO_POLICIES),
        "rule_library_sync": rule_library_sync,
    }


@app.post("/api/v1/policies", response_model=PolicyVersionResponse, status_code=status.HTTP_201_CREATED)
def create_policy_endpoint(
    payload: PolicyVersionCreateRequest,
    db: Session = Depends(get_db),
) -> PolicyVersionResponse:
    try:
        row = create_policy_version(db, payload)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Policy already exists: {payload.policy_code}",
        ) from exc
    return PolicyVersionResponse.model_validate(row)


@app.post(
    "/api/v1/audit/standardized-bill",
    response_model=AuditExecuteResponse,
    status_code=status.HTTP_201_CREATED,
)
def execute_standardized_bill_endpoint(
    payload: StandardizedBillInput,
    db: Session = Depends(get_db),
) -> AuditExecuteResponse:
    try:
        result = execute_standardized_audit(db, payload)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Audit task already exists: {payload.audit_task_code}",
        ) from exc
    return AuditExecuteResponse(**result)


@app.post(
    "/api/v1/parser/parse",
    response_model=ParseDocumentResponse,
    status_code=status.HTTP_200_OK,
)
def parse_document_endpoint(
    db: Session = Depends(get_db),
    source_type: str = Form("bill"),
    task_code: str | None = Form(default=None),
    file: UploadFile = File(...),
) -> ParseDocumentResponse:
    try:
        _, result, parser_job = parse_uploaded_document(
            db=db,
            upload_file=file,
            source_type=source_type,
            task_code=task_code,
        )
    except ParserError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return ParseDocumentResponse(
        parser_job_id=parser_job.id,
        confidence_score=parser_job.confidence_score,
        requires_review=parser_job.requires_review,
        review_reason=parser_job.review_reason,
        missing_fields=parser_job.missing_fields_json,
        parse_issue_count=parser_job.parse_issue_count,
        parse_issue_level=parser_job.parse_issue_level,
        error_code=parser_job.error_code,
        error_message=parser_job.error_message,
        **result.to_dict(),
    )


@app.post(
    "/api/v1/audit/from-file",
    response_model=AuditFromFileResponse,
    status_code=status.HTTP_201_CREATED,
)
def execute_audit_from_file_endpoint(
    db: Session = Depends(get_db),
    source_type: str = Form("bill"),
    task_code: str | None = Form(default=None),
    file: UploadFile = File(...),
) -> AuditFromFileResponse:
    try:
        saved_path, parse_result, parser_job, audit_result = audit_from_uploaded_document(
            db=db,
            upload_file=file,
            source_type=source_type,
            task_code=task_code,
        )
    except ValidationFailedError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except ParserError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return AuditFromFileResponse(
        saved_file_path=str(saved_path),
        parse_result=ParseDocumentResponse(
            parser_job_id=parser_job.id,
            confidence_score=parser_job.confidence_score,
            requires_review=parser_job.requires_review,
            review_reason=parser_job.review_reason,
            missing_fields=parser_job.missing_fields_json,
            parse_issue_count=parser_job.parse_issue_count,
            parse_issue_level=parser_job.parse_issue_level,
            error_code=parser_job.error_code,
            error_message=parser_job.error_message,
            **parse_result.to_dict(),
        ),
        audit_result=AuditExecuteResponse(**audit_result),
    )
