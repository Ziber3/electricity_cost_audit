from __future__ import annotations

from uuid import uuid4

from electricity_cost_audit_v1.parser.contracts import ParserInput, RawExtractionResult
from electricity_cost_audit_v1.parser.mappers.field_mapper import merge_key_value_tables
from electricity_cost_audit_v1.parser.mappers.line_item_mapper import map_audit_events, map_bill_line_items
from electricity_cost_audit_v1.parser.normalizers.base import BaseNormalizer


class ElectricityBillNormalizer(BaseNormalizer):
    name = "electricity_bill_normalizer"

    def supports(self, source_type: str) -> bool:
        return source_type == "bill"

    def normalize(self, parser_input: ParserInput, raw_result: RawExtractionResult) -> dict:
        if raw_result.document_type == "excel":
            table_map = merge_key_value_tables(raw_result.tables)
            return {
                "audit_task_code": parser_input.task_code or f"parsed_{uuid4().hex[:12]}",
                "customer": table_map.get("customer", {}),
                "contract": table_map.get("contract", {}),
                "meter_reading": table_map.get("meter_reading", {}),
                "bill_header": table_map.get("bill_header", {}),
                "bill_line_items": map_bill_line_items(raw_result.tables),
                "audit_events": map_audit_events(raw_result.tables),
            }

        key_map = {item["key"]: item.get("value") for item in raw_result.key_values if item.get("key")}
        return {
            "audit_task_code": parser_input.task_code or f"parsed_{uuid4().hex[:12]}",
            "customer": {
                "customer_id": key_map.get("customer_id", "unknown_customer"),
                "customer_name": key_map.get("customer_name"),
                "customer_type": key_map.get("customer_type", "industrial_commercial"),
                "province_code": key_map.get("province_code", "unknown"),
                "city_code": key_map.get("city_code"),
                "voltage_level": key_map.get("voltage_level", "unknown"),
                "market_participation_status": key_map.get("market_participation_status", "grid_agent"),
                "billing_mode": key_map.get("billing_mode", "two_part"),
                "basic_charge_mode": key_map.get("basic_charge_mode", "max_demand"),
            },
            "contract": {
                "contract_id": key_map.get("contract_id", "unknown_contract"),
                "electricity_category": key_map.get("electricity_category", "industrial_commercial"),
                "tariff_class": key_map.get("tariff_class", "unknown"),
            },
            "meter_reading": {
                "meter_id": key_map.get("meter_id", "unknown_meter"),
                "reading_start_date": key_map.get("reading_start_date", "2026-01-01"),
                "reading_end_date": key_map.get("reading_end_date", "2026-01-31"),
                "meter_multiplier": key_map.get("meter_multiplier", 1),
                "total_kwh": key_map.get("total_kwh", 0),
            },
            "bill_header": {
                "bill_id": key_map.get("bill_id", "unknown_bill"),
                "bill_month": key_map.get("bill_month", "2026-01"),
                "settlement_mode": key_map.get("settlement_mode", "grid_agent_purchase"),
                "issue_date": key_map.get("issue_date", "2026-02-01"),
                "total_amount": key_map.get("total_amount", 0),
            },
            "bill_line_items": [],
            "audit_events": [],
        }
