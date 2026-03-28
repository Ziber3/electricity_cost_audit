from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class PolicyVersion(Base):
    __tablename__ = "policy_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    policy_code: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    policy_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    province_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    city_code: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    applicable_user_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    applicable_market_status: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    rule_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    source_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    rule_bindings = relationship("PolicyRuleBinding", back_populates="policy_version")
