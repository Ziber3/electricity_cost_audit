from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class PolicyRuleBinding(Base):
    __tablename__ = "policy_rule_bindings"
    __table_args__ = (
        UniqueConstraint("binding_key", name="uq_policy_rule_bindings_binding_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    binding_key: Mapped[str] = mapped_column(String(191), nullable=False, index=True)
    policy_version_id: Mapped[int | None] = mapped_column(ForeignKey("policy_versions.id"), nullable=True, index=True)
    rule_definition_id: Mapped[int] = mapped_column(ForeignKey("rule_definitions.id"), nullable=False, index=True)
    binding_scope: Mapped[str] = mapped_column(String(32), nullable=False, default="global", index=True)
    rule_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    threshold_params_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    severity_override: Mapped[str | None] = mapped_column(String(16), nullable=True)
    evidence_requirements_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    condition_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source_version: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    policy_version = relationship("PolicyVersion", back_populates="rule_bindings")
    rule_definition = relationship("RuleDefinition", back_populates="policy_bindings")
