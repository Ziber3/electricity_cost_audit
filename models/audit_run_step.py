from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class AuditRunStep(Base):
    __tablename__ = "audit_run_steps"
    __table_args__ = (
        UniqueConstraint("audit_run_id", "step_seq", name="uq_audit_run_steps_run_seq"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    audit_run_id: Mapped[int] = mapped_column(ForeignKey("audit_runs.id"), nullable=False, index=True)
    step_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    step_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    step_type: Mapped[str] = mapped_column(String(32), nullable=False, default="system", index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="succeeded", index=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_summary_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    output_summary_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    decision_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    step_payload_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    exception_class: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_retriable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    audit_run = relationship("AuditRun", back_populates="steps")
