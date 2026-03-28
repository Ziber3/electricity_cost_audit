from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class AuditFinding(Base):
    __tablename__ = "audit_findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    audit_task_id: Mapped[int] = mapped_column(ForeignKey("audit_tasks.id"), nullable=False, index=True)
    audit_run_id: Mapped[int] = mapped_column(ForeignKey("audit_runs.id"), nullable=False, index=True)
    finding_code: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    rule_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    finding_type: Mapped[str] = mapped_column(String(32), nullable=False, default="rule_violation", index=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="rule_result", index=True)
    source_step_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open", index=True)
    rule_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rule_layer: Mapped[str | None] = mapped_column(String(32), nullable=True)
    needs_agent_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    needs_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    estimated_amount_impact: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    root_cause: Mapped[str | None] = mapped_column(String(128), nullable=True)
    recommendation_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_value: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    actual_value: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    deviation_value: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evidence_refs_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    details_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    audit_task = relationship("AuditTask", back_populates="audit_findings")
    audit_run = relationship("AuditRun", back_populates="findings")
