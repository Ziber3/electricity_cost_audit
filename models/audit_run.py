from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class AuditRun(Base):
    __tablename__ = "audit_runs"
    __table_args__ = (
        UniqueConstraint("audit_task_id", "run_no", name="uq_audit_runs_task_run_no"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    audit_task_id: Mapped[int] = mapped_column(ForeignKey("audit_tasks.id"), nullable=False, index=True)
    parser_job_id: Mapped[int | None] = mapped_column(ForeignKey("parser_jobs.id"), nullable=True, index=True)
    run_no: Mapped[int] = mapped_column(Integer, nullable=False)
    workflow_version: Mapped[str] = mapped_column(String(64), nullable=False, default="audit_workflow_v2_skeleton")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created", index=True)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, default="created", index=True)
    outcome_status: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="not_required", index=True)
    current_step_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    latest_error_step_seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    overall_result: Mapped[str | None] = mapped_column(String(32), nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    needs_agent_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    needs_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_quality_status: Mapped[str] = mapped_column(String(32), nullable=False, default="trusted")
    parser_confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_retriable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    policy_snapshot_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    compiled_rule_set_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    report_payload_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    audit_task = relationship("AuditTask", back_populates="audit_runs")
    parser_job = relationship("ParserJob", back_populates="audit_runs")
    steps = relationship("AuditRunStep", back_populates="audit_run")
    findings = relationship("AuditFinding", back_populates="audit_run")
