from __future__ import annotations

import copy
import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from electricity_cost_audit_v1.app.main import app


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = PACKAGE_ROOT / "examples" / "standardized_bill_sample.json"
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


def _load_base_payload() -> dict:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def _normalize_for_clean_baseline(payload: dict) -> dict:
    payload["meter_reading"]["avg_power_factor"] = 0.92
    payload["bill_line_items"] = [
        item for item in payload["bill_line_items"] if item.get("item_type") != "power_factor_adjustment"
    ]
    payload["audit_events"] = []
    line_sum = round(sum(float(item.get("amount", 0.0)) for item in payload["bill_line_items"]), 4)
    payload["bill_header"]["total_amount"] = line_sum
    payload["bill_header"]["outstanding_amount"] = round(
        float(payload["bill_header"]["total_amount"]) - float(payload["bill_header"]["paid_amount"]),
        4,
    )
    return payload


def _make_pass_case() -> dict:
    payload = _normalize_for_clean_baseline(copy.deepcopy(_load_base_payload()))
    payload["audit_task_code"] = f"demo_pass_{uuid4().hex[:10]}"
    payload["meter_reading"]["max_demand_kw"] = 1800
    return payload


def _make_amount_mismatch_case() -> dict:
    payload = _normalize_for_clean_baseline(copy.deepcopy(_load_base_payload()))
    payload["audit_task_code"] = f"demo_amount_{uuid4().hex[:10]}"
    payload["meter_reading"]["max_demand_kw"] = 1800
    payload["bill_header"]["total_amount"] = round(float(payload["bill_header"]["total_amount"]) + 500.0, 4)
    payload["bill_header"]["outstanding_amount"] = round(
        float(payload["bill_header"]["total_amount"]) - float(payload["bill_header"]["paid_amount"]),
        4,
    )
    return payload


def _make_agent_review_case() -> dict:
    payload = _normalize_for_clean_baseline(copy.deepcopy(_load_base_payload()))
    payload["audit_task_code"] = f"demo_agent_{uuid4().hex[:10]}"
    payload["meter_reading"]["max_demand_kw"] = 1920
    return payload


def _extract_rule_map(response: dict) -> dict[str, str]:
    return {item["rule_id"]: item["status"] for item in response["rule_check_results"]}


def main() -> None:
    cases = [
        ("pass_case", _make_pass_case()),
        ("amount_mismatch_case", _make_amount_mismatch_case()),
        ("agent_review_case", _make_agent_review_case()),
    ]

    with TestClient(app) as client:
        for policy in POLICY_PAYLOADS:
            policy_response = client.post("/api/v1/policies", json=policy)
            if policy_response.status_code not in (201, 409):
                policy_response.raise_for_status()

        results = []
        for case_name, payload in cases:
            response = client.post("/api/v1/audit/standardized-bill", json=payload)
            response.raise_for_status()
            body = response.json()
            results.append(
                {
                    "case_name": case_name,
                    "audit_task_id": body["audit_task_id"],
                    "overall_result": body["overall_result"],
                    "risk_level": body["risk_level"],
                    "invoked_agents": body["invoked_agents"],
                    "rule_map": _extract_rule_map(body),
                }
            )

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
