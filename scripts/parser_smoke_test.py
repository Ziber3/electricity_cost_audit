from __future__ import annotations

import tempfile
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import text

from electricity_cost_audit_v1.app.main import app
from electricity_cost_audit_v1.app.db import SessionLocal


POLICY_PAYLOADS = [
    {
        "policy_code": "zj_grid_tou_2025_v2",
        "policy_type": "tou",
        "province_code": "zj",
        "applicable_user_type": "industrial_commercial",
        "applicable_market_status": "grid_agent",
        "effective_from": "2025-01-01",
        "effective_to": None,
        "rule_json": {
            "tou_expected_for_grid_agent": True,
            "supports_tip": True,
            "supports_deep_valley": True,
        },
        "source_title": "Zhejiang TOU policy sample",
        "source_url": "https://example.com/policies/zj_grid_tou_2025_v2",
    },
    {
        "policy_code": "national_two_part_basic_2016_1583",
        "policy_type": "basic_charge",
        "province_code": "zj",
        "applicable_user_type": "industrial_commercial",
        "applicable_market_status": "grid_agent",
        "effective_from": "2016-07-06",
        "effective_to": None,
        "rule_json": {
            "billing_mode": "two_part",
            "allowed_basic_charge_modes": ["transformer_capacity", "max_demand"],
        },
        "source_title": "Basic charge policy sample",
        "source_url": "https://example.com/policies/basic_charge_2016_1583",
    },
]


def _build_sample_excel(file_path: Path) -> None:
    workbook = Workbook()

    customer_sheet = workbook.active
    customer_sheet.title = "customer"
    for row in [
        ("customer_id", "cust_parser_1001"),
        ("customer_name", "Parser Demo Factory"),
        ("customer_type", "industrial_commercial"),
        ("province_code", "zj"),
        ("city_code", "hz"),
        ("voltage_level", "high_voltage"),
        ("market_participation_status", "grid_agent"),
        ("billing_mode", "two_part"),
        ("basic_charge_mode", "max_demand"),
        ("contract_capacity_kva", 2500),
        ("contract_max_demand_kw", 1800),
        ("power_factor_threshold", 0.9),
    ]:
        customer_sheet.append(row)

    contract_sheet = workbook.create_sheet("contract")
    for row in [
        ("contract_id", "contract_parser_v1"),
        ("contract_no", "HT-PARSER-001"),
        ("tariff_version", "zj_industrial_2025_v2"),
        ("electricity_category", "industrial_commercial"),
        ("tariff_class", "high_voltage_two_part"),
        ("tou_policy_code", "zj_grid_tou_2025_v2"),
        ("capacity_price", 42.0),
        ("demand_price", 35.0),
        ("payment_due_days", 15),
    ]:
        contract_sheet.append(row)

    meter_sheet = workbook.create_sheet("meter_reading")
    for row in [
        ("meter_id", "meter_parser_01"),
        ("reading_start_date", "2026-02-01"),
        ("reading_end_date", "2026-02-28"),
        ("meter_multiplier", 80),
        ("total_kwh", 102000),
        ("peak_kwh", 38000),
        ("flat_kwh", 30000),
        ("valley_kwh", 25000),
        ("tip_kwh", 5000),
        ("deep_valley_kwh", 4000),
        ("max_demand_kw", 1920),
        ("avg_power_factor", 0.86),
        ("data_quality_score", 0.92),
        ("estimate_flag", False),
    ]:
        meter_sheet.append(row)

    bill_header_sheet = workbook.create_sheet("bill_header")
    for row in [
        ("bill_id", "bill_parser_202602"),
        ("bill_month", "2026-02"),
        ("settlement_mode", "grid_agent_purchase"),
        ("issue_date", "2026-03-05"),
        ("total_amount", 198500.0),
        ("tax_amount", 0),
        ("paid_amount", 50000),
        ("outstanding_amount", 148500),
        ("payment_due_date", "2026-03-20"),
        ("late_fee_amount", 0),
    ]:
        bill_header_sheet.append(row)

    line_items_sheet = workbook.create_sheet("bill_line_items")
    line_items_sheet.append(
        ["item_type", "item_name", "quantity", "unit", "unit_price", "amount", "calc_basis", "rule_version", "remark"]
    )
    line_items_sheet.append(
        ["energy_charge", "Energy charge", 102000, "kWh", 1.25, 127500, "sum(tou_kwh * tou_price)", "zj_grid_tou_2025_v2", None]
    )
    line_items_sheet.append(
        ["demand_charge", "Demand charge", 1920, "kW", 35.0, 67200, "max_demand_kw * demand_price", "national_two_part_basic_2016_1583", None]
    )
    line_items_sheet.append(
        ["power_factor_adjustment", "Power factor adjustment", None, None, None, 3800, "avg_power_factor below threshold", "pf_rule_zj_v1", None]
    )

    audit_events_sheet = workbook.create_sheet("audit_events")
    audit_events_sheet.append(
        ["event_type", "event_start", "event_end", "event_status", "evidence_ref", "impact_scope", "estimated_amount_impact"]
    )
    audit_events_sheet.append(
        ["reduce_capacity", "2026-01-20", None, "active", "event_reduce_capacity_20260120", "basic_charge", 0]
    )

    workbook.save(file_path)


def main() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        sample_path = Path(temp_dir) / "sample_bill.xlsx"
        _build_sample_excel(sample_path)
        parse_task_code = f"parser_demo_{uuid4().hex[:10]}"
        audit_task_code = f"parser_audit_{uuid4().hex[:10]}"

        with TestClient(app) as client:
            for policy in POLICY_PAYLOADS:
                response = client.post("/api/v1/policies", json=policy)
                if response.status_code not in (201, 409):
                    response.raise_for_status()

            with sample_path.open("rb") as file_obj:
                parse_response = client.post(
                    "/api/v1/parser/parse",
                    data={"source_type": "bill", "task_code": parse_task_code},
                    files={"file": ("sample_bill.xlsx", file_obj, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                )
            parse_response.raise_for_status()

            with sample_path.open("rb") as file_obj:
                audit_response = client.post(
                    "/api/v1/audit/from-file",
                    data={"source_type": "bill", "task_code": audit_task_code},
                    files={"file": ("sample_bill.xlsx", file_obj, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                )
            audit_response.raise_for_status()

        parsed = parse_response.json()
        audited = audit_response.json()
        parse_parser_job_id = parsed["parser_job_id"]
        audit_parser_job_id = audited["parse_result"]["parser_job_id"]
        with SessionLocal() as db:
            parse_job_row = db.execute(
                text(
                    "SELECT id, parse_status, audit_task_id "
                    "FROM parser_jobs WHERE id = :parser_job_id"
                ),
                {"parser_job_id": parse_parser_job_id},
            ).mappings().first()
            audit_job_row = db.execute(
                text(
                    "SELECT id, parse_status, audit_task_id "
                    "FROM parser_jobs WHERE id = :parser_job_id"
                ),
                {"parser_job_id": audit_parser_job_id},
            ).mappings().first()

        print(
            {
                "parse_parser_job_id": parse_parser_job_id,
                "parser_status": parsed["status"],
                "document_type": parsed["document_type"],
                "extractor_name": parsed["extractor_name"],
                "validation_errors": parsed["validation_errors"],
                "stored_parse_status": parse_job_row["parse_status"] if parse_job_row else None,
                "audit_parser_job_id": audit_parser_job_id,
                "stored_audit_parse_status": audit_job_row["parse_status"] if audit_job_row else None,
                "linked_audit_task_id": audit_job_row["audit_task_id"] if audit_job_row else None,
                "audit_task_id": audited["audit_result"]["audit_task_id"],
                "overall_result": audited["audit_result"]["overall_result"],
                "risk_level": audited["audit_result"]["risk_level"],
                "rule_count": len(audited["audit_result"]["rule_check_results"]),
            }
        )


if __name__ == "__main__":
    main()
