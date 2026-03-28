from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class RuleDefinition(Base):
    __tablename__ = "rule_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    rule_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    rule_layer: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    rule_nature: Mapped[str | None] = mapped_column(String(32), nullable=True)
    executor_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    required_fields_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    default_params_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    severity_on_fail: Mapped[str] = mapped_column(String(16), nullable=False)
    needs_agent_on_fail: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    demo_logic: Mapped[str | None] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    source_version: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    policy_bindings = relationship("PolicyRuleBinding", back_populates="rule_definition")
