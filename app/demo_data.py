from __future__ import annotations

import json
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_BILL_PATH = PACKAGE_ROOT / "examples" / "standardized_bill_sample.json"

DEMO_POLICIES = [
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


def load_sample_bill() -> dict:
    return json.loads(SAMPLE_BILL_PATH.read_text(encoding="utf-8"))
