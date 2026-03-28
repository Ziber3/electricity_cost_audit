from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class AuditTask(Base):
    __tablename__ = "audit_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    audit_task_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    customer_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bill_month: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    province_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    market_participation_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    overall_result: Mapped[str | None] = mapped_column(String(32), nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(32), nullable=True)
    standardized_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    final_report_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    report_markdown: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    rule_check_results = relationship("RuleCheckResult", back_populates="audit_task")
    parser_jobs = relationship("ParserJob", back_populates="audit_task")
    audit_runs = relationship("AuditRun", back_populates="audit_task")
    audit_findings = relationship("AuditFinding", back_populates="audit_task")
