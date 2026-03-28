from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


CustomerType = Literal["resident", "agriculture", "industrial_commercial", "transfer_supply", "end_user"]
MarketParticipationStatus = Literal["grid_agent", "retail_market", "wholesale_market"]
BillingMode = Literal["single_part", "two_part"]
BasicChargeMode = Literal["transformer_capacity", "max_demand"]
SettlementMode = Literal["grid_agent_purchase", "market_direct_purchase", "retail_market_user"]
RuleStatus = Literal["pass", "warning", "fail", "skipped"]
Severity = Literal["low", "medium", "high", "critical"]


class CustomerAccountSnapshot(BaseModel):
    customer_id: str = Field(min_length=1, max_length=64)
    customer_name: str | None = None
    customer_type: CustomerType
    province_code: str = Field(min_length=1, max_length=32)
    city_code: str | None = Field(default=None, max_length=32)
    voltage_level: str = Field(min_length=1, max_length=32)
    market_participation_status: MarketParticipationStatus
    billing_mode: BillingMode
    basic_charge_mode: BasicChargeMode | None = None
    contract_capacity_kva: float | None = Field(default=None, ge=0)
    contract_max_demand_kw: float | None = Field(default=None, ge=0)
    power_factor_threshold: float | None = Field(default=None, ge=0, le=1)


class ContractTariffSnapshot(BaseModel):
    contract_id: str = Field(min_length=1, max_length=64)
    contract_no: str | None = Field(default=None, max_length=64)
    tariff_version: str | None = Field(default=None, max_length=64)
    electricity_category: str = Field(min_length=1, max_length=64)
    tariff_class: str = Field(min_length=1, max_length=64)
    tou_policy_code: str | None = Field(default=None, max_length=128)
    capacity_price: float | None = Field(default=None, ge=0)
    demand_price: float | None = Field(default=None, ge=0)
    payment_due_days: int | None = Field(default=None, ge=0)


class MeterReadingSummary(BaseModel):
    meter_id: str = Field(min_length=1, max_length=64)
    reading_start_date: date
    reading_end_date: date
    meter_multiplier: float = Field(ge=0)
    total_kwh: float = Field(ge=0)
    peak_kwh: float = Field(default=0, ge=0)
    flat_kwh: float = Field(default=0, ge=0)
    valley_kwh: float = Field(default=0, ge=0)
    tip_kwh: float = Field(default=0, ge=0)
    deep_valley_kwh: float = Field(default=0, ge=0)
    max_demand_kw: float | None = Field(default=None, ge=0)
    avg_power_factor: float | None = Field(default=None, ge=0, le=1)
    data_quality_score: float | None = Field(default=None, ge=0, le=1)
    estimate_flag: bool = False


class BillHeaderInput(BaseModel):
    bill_id: str = Field(min_length=1, max_length=64)
    bill_month: str = Field(min_length=1, max_length=16)
    settlement_mode: SettlementMode
    issue_date: date
    total_amount: float = Field(ge=0)
    tax_amount: float = Field(default=0, ge=0)
    paid_amount: float = Field(default=0, ge=0)
    outstanding_amount: float = Field(default=0, ge=0)
    payment_due_date: date | None = None
    late_fee_amount: float = Field(default=0, ge=0)


class BillLineItemInput(BaseModel):
    item_type: str = Field(min_length=1, max_length=64)
    item_name: str = Field(min_length=1, max_length=128)
    quantity: float | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=16)
    unit_price: float | None = Field(default=None)
    amount: float
    calc_basis: str | None = None
    rule_version: str | None = Field(default=None, max_length=128)
    remark: str | None = None


class AuditEventInput(BaseModel):
    event_type: str = Field(min_length=1, max_length=64)
    event_start: date
    event_end: date | None = None
    event_status: str = Field(min_length=1, max_length=32)
    evidence_ref: str | None = Field(default=None, max_length=255)
    impact_scope: str | None = None
    estimated_amount_impact: float | None = None


class StandardizedBillInput(BaseModel):
    audit_task_code: str = Field(min_length=1, max_length=64)
    submitted_at: datetime | None = None
    customer: CustomerAccountSnapshot
    contract: ContractTariffSnapshot
    meter_reading: MeterReadingSummary
    bill_header: BillHeaderInput
    bill_line_items: list[BillLineItemInput]
    audit_events: list[AuditEventInput] = Field(default_factory=list)


class PolicyVersionCreateRequest(BaseModel):
    policy_code: str = Field(min_length=1, max_length=128)
    policy_type: str = Field(min_length=1, max_length=32)
    province_code: str = Field(min_length=1, max_length=32)
    city_code: str | None = Field(default=None, max_length=32)
    applicable_user_type: str | None = Field(default=None, max_length=64)
    applicable_market_status: str | None = Field(default=None, max_length=32)
    effective_from: date
    effective_to: date | None = None
    rule_json: dict
    source_title: str | None = Field(default=None, max_length=255)
    source_url: str | None = None


class PolicyVersionResponse(BaseModel):
    id: int
    policy_code: str
    policy_type: str
    province_code: str
    city_code: str | None
    applicable_user_type: str | None
    applicable_market_status: str | None
    effective_from: date
    effective_to: date | None
    rule_json: dict
    source_title: str | None
    source_url: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RuleCheckResultView(BaseModel):
    rule_id: str
    status: RuleStatus
    severity: Severity
    needs_agent: bool
    expected_value: dict | None
    actual_value: dict | None
    deviation_value: dict | None
    evidence_ref: str | None
    message: str | None


class AuditExecuteResponse(BaseModel):
    audit_task_id: int
    audit_task_code: str
    status: str
    overall_result: str
    risk_level: str
    needs_human_review: bool = False
    review_status: str | None = None
    source_quality_status: str | None = None
    applied_policy_set: list[str]
    invoked_agents: list[str]
    rule_check_results: list[RuleCheckResultView]
    issues: list[dict]
    evidence_refs: list[str]
    next_actions: list[str]
    report_markdown: str
