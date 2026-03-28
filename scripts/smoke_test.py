from __future__ import annotations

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
            "supports_deep_valley": True
        },
        "source_title": "浙江工商业代理购电分时政策示例",
        "source_url": "https://example.com/policies/zj_grid_tou_2025_v2"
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
            "allowed_basic_charge_modes": ["transformer_capacity", "max_demand"]
        },
        "source_title": "两部制电价用户基本电价执行方式示例",
        "source_url": "https://www.ndrc.gov.cn/xxgk/zcfb/tz/201607/t20160706_963122.html"
    }
]


def main() -> None:
    payload = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    payload["audit_task_code"] = f"audit_{uuid4().hex[:12]}"

    with TestClient(app) as client:
        health = client.get("/health").json()
        for policy in POLICY_PAYLOADS:
            policy_response = client.post("/api/v1/policies", json=policy)
            if policy_response.status_code not in (201, 409):
                policy_response.raise_for_status()

        result = client.post("/api/v1/audit/standardized-bill", json=payload)
        result.raise_for_status()
        response = result.json()

    print(
        {
            "health": health,
            "audit_task_id": response["audit_task_id"],
            "audit_task_code": response["audit_task_code"],
            "overall_result": response["overall_result"],
            "risk_level": response["risk_level"],
            "applied_policy_set": response["applied_policy_set"],
            "invoked_agents": response["invoked_agents"],
            "issue_count": len(response["issues"]),
            "rule_count": len(response["rule_check_results"]),
        }
    )


if __name__ == "__main__":
    main()
