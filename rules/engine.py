from __future__ import annotations

import json
import re
from copy import deepcopy
from datetime import date
from functools import lru_cache
from pathlib import Path

from sqlalchemy.orm import Session

from electricity_cost_audit_v1.models import PolicyRuleBinding, PolicyVersion, RuleDefinition


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DEMO_RULE_LIBRARY_PATH = PACKAGE_ROOT / "examples" / "demo_rule_library_v1.json"

RULE_EXECUTOR_MAP = {
    "BILL_LINE_SUM_MATCH": "bill_line_sum_match",
    "TOU_TOTAL_MATCH": "tou_total_match",
    "OUTSTANDING_AMOUNT_MATCH": "outstanding_amount_match",
    "BASIC_CHARGE_MODE_MATCH": "basic_charge_mode_match",
    "MAX_DEMAND_OVER_CONTRACT": "max_demand_over_contract",
    "POWER_FACTOR_THRESHOLD": "power_factor_threshold",
    "SETTLEMENT_MODE_MARKET_STATUS_MATCH": "settlement_mode_market_status_match",
    "METER_DATA_QUALITY_LOW": "meter_data_quality_low",
    "GRID_AGENT_TOU_POLICY_REQUIRED": "grid_agent_tou_policy_required",
    "MARKET_USER_NO_FIXED_TOU_AFTER_2026_03_01": "market_user_no_fixed_tou_after_2026_03_01",
    "ZJ_TIP_SEASONAL_POLICY_DEMO": "zj_tip_seasonal_policy_demo",
    "ACTIVE_REDUCE_CAPACITY_EVENT_CONFLICT": "active_reduce_capacity_event_conflict",
}


def _severity_rank(value: str) -> int:
    mapping = {"low": 1, "medium": 2, "high": 3, "critical": 4}
    return mapping.get(value, 0)


def _bill_month_to_date(value: str) -> date:
    year, month = value.split("-")
    return date(int(year), int(month), 1)


def _sum_bill_line_items(line_items: list[dict]) -> float:
    return round(sum(float(item.get("amount", 0.0)) for item in line_items), 4)


def _normalize_policy_code_signature(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    tokens = [item for item in re.split(r"[_\W]+", value.lower()) if item]
    return tuple(sorted(tokens))


def _clone_rule(rule_config: dict) -> dict:
    cloned = deepcopy(rule_config)
    cloned["params"] = dict(rule_config.get("params", {}))
    cloned["required_fields"] = list(rule_config.get("required_fields", []))
    if "policy_codes" in cloned:
        cloned["policy_codes"] = list(cloned.get("policy_codes", []))
    if "matched_policies" in cloned:
        cloned["matched_policies"] = deepcopy(cloned.get("matched_policies", []))
    return cloned


def _build_runtime_rule_from_db(
    *,
    rule_definition: RuleDefinition,
    binding: PolicyRuleBinding,
    policy_version: PolicyVersion | None,
) -> dict:
    params = dict(rule_definition.default_params_json or {})
    params.update(binding.threshold_params_json or {})
    normalized = {
        "rule_id": rule_definition.rule_code,
        "rule_name": rule_definition.rule_name or rule_definition.rule_code,
        "rule_layer": rule_definition.rule_layer,
        "rule_type": rule_definition.category,
        "category": rule_definition.category,
        "priority": rule_definition.priority,
        "rule_nature": rule_definition.rule_nature,
        "severity": binding.severity_override or rule_definition.severity_on_fail,
        "needs_agent_on_fail": bool(rule_definition.needs_agent_on_fail),
        "executor_key": rule_definition.executor_key or RULE_EXECUTOR_MAP.get(rule_definition.rule_code),
        "required_fields": list(rule_definition.required_fields_json or []),
        "params": params,
        "binding_scope": binding.binding_scope,
        "binding_key": binding.binding_key,
        "rule_order": binding.rule_order,
        "condition_json": deepcopy(binding.condition_json or {}),
        "evidence_requirements": list(binding.evidence_requirements_json or []),
        "source_version": binding.source_version or rule_definition.source_version,
    }
    if policy_version is not None:
        normalized["bound_policy_code"] = policy_version.policy_code
    return normalized


def _load_bound_rules_from_db(
    db: Session,
    *,
    binding_scopes: tuple[str, ...],
) -> list[tuple[PolicyRuleBinding, RuleDefinition, PolicyVersion | None]]:
    return (
        db.query(PolicyRuleBinding, RuleDefinition, PolicyVersion)
        .join(RuleDefinition, PolicyRuleBinding.rule_definition_id == RuleDefinition.id)
        .outerjoin(PolicyVersion, PolicyRuleBinding.policy_version_id == PolicyVersion.id)
        .filter(
            PolicyRuleBinding.enabled.is_(True),
            RuleDefinition.enabled.is_(True),
            PolicyRuleBinding.binding_scope.in_(binding_scopes),
        )
        .order_by(PolicyRuleBinding.rule_order.asc(), RuleDefinition.rule_code.asc())
        .all()
    )


def _score_contextual_binding(
    *,
    binding: PolicyRuleBinding,
    matched_policy_ids: set[int],
) -> int:
    if binding.policy_version_id is not None and binding.policy_version_id in matched_policy_ids:
        return 3
    if binding.binding_scope in {"global_temporal", "global_event"}:
        return 2
    return 1


@lru_cache(maxsize=1)
def _load_demo_rule_library() -> dict:
    return json.loads(DEMO_RULE_LIBRARY_PATH.read_text(encoding="utf-8"))


def _build_rule_candidates(*, section_name: str, rule_layer: str) -> list[dict]:
    library = _load_demo_rule_library()
    rows: list[dict] = []
    for item in library.get(section_name, []):
        normalized = deepcopy(item)
        normalized["rule_layer"] = rule_layer
        normalized["rule_type"] = normalized.get("category", rule_layer)
        normalized["severity"] = normalized.get("severity_on_fail", "medium")
        normalized["needs_agent_on_fail"] = bool(normalized.get("needs_agent_on_fail", False))
        normalized["executor_key"] = RULE_EXECUTOR_MAP.get(normalized["rule_id"])
        normalized["params"] = dict(normalized.get("default_params", {}))
        rows.append(normalized)
    return rows


def _get_all_base_rules() -> list[dict]:
    return _build_rule_candidates(section_name="base_rules", rule_layer="base")


def _get_all_temporal_rules() -> list[dict]:
    return _build_rule_candidates(section_name="temporal_rules", rule_layer="temporal")


def _get_all_event_rules() -> list[dict]:
    return _build_rule_candidates(section_name="event_rules", rule_layer="event")


def _non_fallback_policies(applied_policies: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for item in applied_policies:
        policy_code = str(item.get("policy_code", ""))
        if item.get("policy_type") == "fallback" or policy_code.startswith("default::"):
            continue
        rows.append(item)
    return rows


def _policy_supports_flag(policy_rows: list[dict], flag_name: str) -> bool:
    return any(bool((item.get("rule_json") or {}).get(flag_name)) for item in policy_rows)


def _has_line_item_type(line_items: list[dict], item_type: str) -> bool:
    return any(item.get("item_type") == item_type for item in line_items)


def _find_active_events(*, bill: dict, event_types: set[str]) -> list[dict]:
    rows: list[dict] = []
    for item in bill.get("audit_events", []):
        if item.get("event_type") not in event_types:
            continue
        if item.get("event_status") != "active":
            continue
        rows.append(item)
    return rows


def _should_enable_temporal_rule(*, rule_id: str, bill: dict) -> bool:
    customer = bill["customer"]
    contract = bill["contract"]
    header = bill["bill_header"]
    meter = bill["meter_reading"]
    bill_date = _bill_month_to_date(header["bill_month"])

    if rule_id == "GRID_AGENT_TOU_POLICY_REQUIRED":
        return (
            customer.get("market_participation_status") == "grid_agent"
            and header.get("settlement_mode") == "grid_agent_purchase"
        )
    if rule_id == "MARKET_USER_NO_FIXED_TOU_AFTER_2026_03_01":
        return (
            customer.get("market_participation_status") in {"retail_market", "wholesale_market"}
            and bill_date >= date(2026, 3, 1)
        )
    if rule_id == "ZJ_TIP_SEASONAL_POLICY_DEMO":
        return (
            customer.get("province_code") == "zj"
            and customer.get("customer_type") == "industrial_commercial"
            and bill_date >= date(2021, 10, 1)
            and (float(meter.get("tip_kwh", 0.0)) > 0 or bool(contract.get("tou_policy_code")))
        )
    return False


def _should_enable_event_rule(*, rule_id: str, bill: dict) -> bool:
    if rule_id == "ACTIVE_REDUCE_CAPACITY_EVENT_CONFLICT":
        return bool(_find_active_events(bill=bill, event_types={"reduce_capacity", "suspend"}))
    return False


def get_base_rule_candidates(*, db: Session | None = None) -> list[dict]:
    if db is not None:
        db_rows = _load_bound_rules_from_db(db, binding_scopes=("global_base",))
        if db_rows:
            return [
                _build_runtime_rule_from_db(
                    rule_definition=rule_definition,
                    binding=binding,
                    policy_version=policy_version,
                )
                for binding, rule_definition, policy_version in db_rows
            ]
    return [_clone_rule(item) for item in _get_all_base_rules()]


def get_temporal_rule_candidates(
    *,
    bill: dict,
    applied_policies: list[dict],
    db: Session | None = None,
) -> tuple[list[dict], str]:
    effective_policy_rows = _non_fallback_policies(applied_policies)
    matched_policy_ids = {
        int(item["id"])
        for item in effective_policy_rows
        if item.get("id") is not None
    }

    if db is not None:
        db_rows = _load_bound_rules_from_db(db, binding_scopes=("global_temporal", "global_event", "policy"))
        if db_rows:
            selected_candidates: dict[str, tuple[int, int, dict]] = {}
            for binding, rule_definition, policy_version in db_rows:
                candidate = _build_runtime_rule_from_db(
                    rule_definition=rule_definition,
                    binding=binding,
                    policy_version=policy_version,
                )
                rule_id = candidate["rule_id"]
                if candidate["rule_layer"] == "temporal" and not _should_enable_temporal_rule(rule_id=rule_id, bill=bill):
                    continue
                if candidate["rule_layer"] == "event" and not _should_enable_event_rule(rule_id=rule_id, bill=bill):
                    continue

                score = _score_contextual_binding(binding=binding, matched_policy_ids=matched_policy_ids)
                rank = (score, -int(binding.rule_order))
                current = selected_candidates.get(rule_id)
                if current is None or rank > (current[0], current[1]):
                    selected_candidates[rule_id] = (score, -int(binding.rule_order), candidate)

            selected_rules = [
                item[2]
                for item in sorted(
                    selected_candidates.values(),
                    key=lambda row: (row[2].get("rule_order", 9999), row[2]["rule_id"]),
                )
            ]
            temporal_count = len([item for item in selected_rules if item.get("rule_layer") == "temporal"])
            event_count = len([item for item in selected_rules if item.get("rule_layer") == "event"])
            summary = (
                f"Loaded {len(selected_rules)} contextual rules from database "
                f"({temporal_count} temporal, {event_count} event) "
                f"with {len(effective_policy_rows)} effective matched policies."
            )
            return selected_rules, summary

    selected_temporal_rules = [
        _clone_rule(item)
        for item in _get_all_temporal_rules()
        if _should_enable_temporal_rule(rule_id=item["rule_id"], bill=bill)
    ]
    selected_event_rules = [
        _clone_rule(item)
        for item in _get_all_event_rules()
        if _should_enable_event_rule(rule_id=item["rule_id"], bill=bill)
    ]
    selected_rules = selected_temporal_rules + selected_event_rules
    summary = (
        f"Loaded {len(selected_rules)} contextual rules "
        f"({len(selected_temporal_rules)} temporal, {len(selected_event_rules)} event) "
        f"with {len(effective_policy_rows)} effective matched policies."
    )
    return selected_rules, summary


def _count_rules_by_layer(rules: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in rules:
        layer = item.get("rule_layer", "unknown")
        counts[layer] = counts.get(layer, 0) + 1
    return counts


def compile_rule_set(*, base_rules: list[dict], temporal_rules: list[dict], applied_policies: list[dict]) -> tuple[list[dict], str]:
    compiled_rules: list[dict] = []
    policy_codes = [policy.get("policy_code", "unknown") for policy in applied_policies]
    matched_policies = deepcopy(applied_policies)
    for order, item in enumerate(base_rules + temporal_rules, start=1):
        compiled = _clone_rule(item)
        compiled["order"] = order
        compiled["policy_codes"] = list(policy_codes)
        compiled["matched_policies"] = deepcopy(matched_policies)
        compiled_rules.append(compiled)

    layer_counts = _count_rules_by_layer(compiled_rules)
    summary = (
        f"Compiled {len(compiled_rules)} rules "
        f"({layer_counts.get('base', 0)} base, "
        f"{layer_counts.get('temporal', 0)} temporal, "
        f"{layer_counts.get('event', 0)} event)."
    )
    return compiled_rules, summary


def identify_applicable_policies(*, bill: dict, policy_rows: list[dict]) -> tuple[list[dict], str]:
    customer = bill["customer"]
    bill_header = bill["bill_header"]
    bill_date = _bill_month_to_date(bill_header["bill_month"])

    matched: list[dict] = []
    for item in policy_rows:
        if item["province_code"] != customer["province_code"]:
            continue
        if item.get("applicable_market_status") and item["applicable_market_status"] != customer["market_participation_status"]:
            continue
        if item.get("applicable_user_type") and item["applicable_user_type"] != customer["customer_type"]:
            continue
        if item["effective_from"] > bill_date:
            continue
        effective_to = item.get("effective_to")
        if effective_to is not None and effective_to < bill_date:
            continue
        matched.append(item)

    if matched:
        return matched, f"Matched {len(matched)} policy versions by province, user type, market status, and bill month."

    fallback_policy = {
        "policy_code": f"default::{customer['province_code']}::{customer['market_participation_status']}",
        "policy_type": "fallback",
        "province_code": customer["province_code"],
        "rule_json": {
            "tou_expected_for_grid_agent": customer["market_participation_status"] == "grid_agent",
        },
    }
    return [fallback_policy], "No persisted policy matched. Returned a fallback policy for deterministic execution."


def _build_result(
    *,
    rule_config: dict,
    status: str,
    severity: str,
    needs_agent: bool,
    expected_value: dict | None = None,
    actual_value: dict | None = None,
    deviation_value: dict | None = None,
    evidence_ref: str | None = None,
    message: str | None = None,
) -> dict:
    return {
        "rule_id": rule_config["rule_id"],
        "rule_layer": rule_config.get("rule_layer", "base"),
        "status": status,
        "severity": severity,
        "needs_agent": needs_agent,
        "expected_value": expected_value,
        "actual_value": actual_value,
        "deviation_value": deviation_value,
        "evidence_ref": evidence_ref,
        "message": message,
    }


def _execute_tou_total_match(*, bill: dict, rule_config: dict) -> dict:
    meter = bill["meter_reading"]
    tolerance = float(rule_config.get("params", {}).get("tolerance_kwh", 0.5))
    tou_total = round(
        float(meter.get("peak_kwh", 0.0))
        + float(meter.get("flat_kwh", 0.0))
        + float(meter.get("valley_kwh", 0.0))
        + float(meter.get("tip_kwh", 0.0))
        + float(meter.get("deep_valley_kwh", 0.0)),
        4,
    )
    total_kwh = round(float(meter.get("total_kwh", 0.0)), 4)
    delta_kwh = round(tou_total - total_kwh, 4)
    failed = abs(delta_kwh) > tolerance
    return _build_result(
        rule_config=rule_config,
        status="fail" if failed else "pass",
        severity=rule_config["severity"] if failed else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and failed,
        expected_value={"total_kwh": total_kwh},
        actual_value={"tou_sum_kwh": tou_total},
        deviation_value={"delta_kwh": delta_kwh},
        evidence_ref="meter_reading.total_kwh",
        message="Peak/flat/valley/tip/deep-valley sum should match total_kwh.",
    )


def _execute_bill_line_sum_match(*, bill: dict, rule_config: dict) -> dict:
    header = bill["bill_header"]
    tolerance = float(rule_config.get("params", {}).get("tolerance_amount", 0.5))
    line_sum = _sum_bill_line_items(bill["bill_line_items"])
    header_total = float(header["total_amount"])
    delta_amount = round(line_sum - header_total, 4)
    failed = abs(delta_amount) > tolerance
    return _build_result(
        rule_config=rule_config,
        status="fail" if failed else "pass",
        severity=rule_config["severity"] if failed else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and failed,
        expected_value={"header_total_amount": header_total},
        actual_value={"line_item_sum": line_sum},
        deviation_value={"delta_amount": delta_amount},
        evidence_ref="bill_line_items.amount",
        message="Bill header total should match the sum of line items.",
    )


def _execute_outstanding_amount_match(*, bill: dict, rule_config: dict) -> dict:
    header = bill["bill_header"]
    tolerance = float(rule_config.get("params", {}).get("tolerance_amount", 0.5))
    expected_outstanding = round(float(header.get("total_amount", 0.0)) - float(header.get("paid_amount", 0.0)), 4)
    actual_outstanding = round(float(header.get("outstanding_amount", 0.0)), 4)
    delta_amount = round(actual_outstanding - expected_outstanding, 4)
    failed = abs(delta_amount) > tolerance
    return _build_result(
        rule_config=rule_config,
        status="fail" if failed else "pass",
        severity=rule_config["severity"] if failed else "low",
        needs_agent=False,
        expected_value={"computed_outstanding_amount": expected_outstanding},
        actual_value={"header_outstanding_amount": actual_outstanding},
        deviation_value={"delta_amount": delta_amount},
        evidence_ref="bill_header.outstanding_amount",
        message="Outstanding amount should equal total_amount minus paid_amount.",
    )


def _execute_basic_charge_mode_match(*, bill: dict, rule_config: dict) -> dict:
    customer = bill["customer"]
    contract = bill["contract"]
    line_items = bill["bill_line_items"]
    billing_mode = customer.get("billing_mode")
    basic_charge_mode = customer.get("basic_charge_mode")
    line_item_types = sorted({item.get("item_type", "unknown") for item in line_items})
    if billing_mode != "two_part":
        return _build_result(
            rule_config=rule_config,
            status="skipped",
            severity="low",
            needs_agent=False,
            expected_value={"billing_mode": "two_part"},
            actual_value={"billing_mode": billing_mode},
            deviation_value=None,
            evidence_ref="customer.billing_mode",
            message="Rule skipped because billing_mode is not two_part.",
        )

    if basic_charge_mode == "max_demand":
        has_required_line = _has_line_item_type(line_items, "demand_charge")
        failed = (contract.get("demand_price") is None) or (not has_required_line)
        return _build_result(
            rule_config=rule_config,
            status="fail" if failed else "pass",
            severity=rule_config["severity"] if failed else "low",
            needs_agent=False,
            expected_value={"basic_charge_mode": "max_demand", "required_line_item": "demand_charge"},
            actual_value={"basic_charge_mode": basic_charge_mode, "line_item_types": line_item_types},
            deviation_value={"missing_demand_price": contract.get("demand_price") is None},
            evidence_ref="customer.basic_charge_mode",
            message="Two-part bills in max_demand mode should expose a demand_charge line item and demand price.",
        )

    if basic_charge_mode == "transformer_capacity":
        has_required_line = _has_line_item_type(line_items, "capacity_charge")
        failed = (contract.get("capacity_price") is None) or (not has_required_line)
        return _build_result(
            rule_config=rule_config,
            status="fail" if failed else "pass",
            severity=rule_config["severity"] if failed else "low",
            needs_agent=False,
            expected_value={"basic_charge_mode": "transformer_capacity", "required_line_item": "capacity_charge"},
            actual_value={"basic_charge_mode": basic_charge_mode, "line_item_types": line_item_types},
            deviation_value={"missing_capacity_price": contract.get("capacity_price") is None},
            evidence_ref="customer.basic_charge_mode",
            message="Two-part bills in transformer_capacity mode should expose a capacity_charge line item and capacity price.",
        )

    return _build_result(
        rule_config=rule_config,
        status="fail",
        severity=rule_config["severity"],
        needs_agent=False,
        expected_value={"supported_modes": ["max_demand", "transformer_capacity"]},
        actual_value={"basic_charge_mode": basic_charge_mode},
        deviation_value=None,
        evidence_ref="customer.basic_charge_mode",
        message="Two-part billing requires a supported basic_charge_mode.",
    )


def _execute_max_demand_over_contract(*, bill: dict, rule_config: dict) -> dict:
    customer = bill["customer"]
    meter = bill["meter_reading"]
    contract_max_demand = customer.get("contract_max_demand_kw")
    actual_max_demand = meter.get("max_demand_kw")
    if contract_max_demand is None or actual_max_demand is None:
        return _build_result(
            rule_config=rule_config,
            status="skipped",
            severity="low",
            needs_agent=False,
            expected_value={"contract_max_demand_kw": contract_max_demand},
            actual_value={"actual_max_demand_kw": actual_max_demand},
            deviation_value=None,
            evidence_ref="meter_reading.max_demand_kw",
            message="Skipped because contract or actual max demand is missing.",
        )

    over_limit_ratio = float(rule_config.get("params", {}).get("over_limit_ratio", 1.05))
    contract_value = float(contract_max_demand)
    actual_value = float(actual_max_demand)
    if contract_value <= 0:
        return _build_result(
            rule_config=rule_config,
            status="warning",
            severity="medium",
            needs_agent=True,
            expected_value={"contract_max_demand_kw": contract_value},
            actual_value={"actual_max_demand_kw": actual_value},
            deviation_value=None,
            evidence_ref="meter_reading.max_demand_kw",
            message="Contract max demand is non-positive. Review contract data quality.",
        )

    over_limit = actual_value > contract_value * over_limit_ratio
    return _build_result(
        rule_config=rule_config,
        status="fail" if over_limit else "pass",
        severity=rule_config["severity"] if over_limit else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and over_limit,
        expected_value={"contract_max_demand_kw": contract_value},
        actual_value={"actual_max_demand_kw": actual_value},
        deviation_value={"over_ratio": round(actual_value / contract_value, 4)},
        evidence_ref="meter_reading.max_demand_kw",
        message="Actual max demand should not materially exceed contract max demand.",
    )


def _execute_power_factor_threshold(*, bill: dict, rule_config: dict) -> dict:
    customer = bill["customer"]
    meter = bill["meter_reading"]
    line_items = bill["bill_line_items"]
    threshold = customer.get("power_factor_threshold")
    avg_power_factor = meter.get("avg_power_factor")
    has_adjustment_line = _has_line_item_type(line_items, "power_factor_adjustment")
    if threshold is None and not has_adjustment_line:
        return _build_result(
            rule_config=rule_config,
            status="skipped",
            severity="low",
            needs_agent=False,
            expected_value=None,
            actual_value={"avg_power_factor": avg_power_factor},
            deviation_value=None,
            evidence_ref="meter_reading.avg_power_factor",
            message="Rule skipped because no threshold or power factor adjustment line item is present.",
        )

    if avg_power_factor is None:
        return _build_result(
            rule_config=rule_config,
            status="fail" if has_adjustment_line else "warning",
            severity=rule_config["severity"],
            needs_agent=True,
            expected_value={"power_factor_threshold": threshold},
            actual_value={"avg_power_factor": avg_power_factor, "has_adjustment_line": has_adjustment_line},
            deviation_value=None,
            evidence_ref="meter_reading.avg_power_factor",
            message="Average power factor is missing while the bill requires power factor review.",
        )

    if threshold is None:
        return _build_result(
            rule_config=rule_config,
            status="warning",
            severity=rule_config["severity"],
            needs_agent=True,
            expected_value={"power_factor_threshold": "configured_threshold"},
            actual_value={"avg_power_factor": avg_power_factor},
            deviation_value=None,
            evidence_ref="meter_reading.avg_power_factor",
            message="Power factor adjustment exists but the configured threshold is missing.",
        )

    failed = float(avg_power_factor) < float(threshold)
    return _build_result(
        rule_config=rule_config,
        status="fail" if failed else "pass",
        severity=rule_config["severity"] if failed else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and failed,
        expected_value={"power_factor_threshold": float(threshold)},
        actual_value={"avg_power_factor": float(avg_power_factor)},
        deviation_value={"delta": round(float(avg_power_factor) - float(threshold), 4)},
        evidence_ref="meter_reading.avg_power_factor",
        message="Average power factor should meet the configured threshold.",
    )


def _execute_settlement_mode_market_status_match(*, bill: dict, rule_config: dict) -> dict:
    customer = bill["customer"]
    header = bill["bill_header"]
    market_status = customer.get("market_participation_status")
    settlement_mode = header.get("settlement_mode")
    expected_mode = None
    failed = False

    if market_status == "grid_agent":
        expected_mode = "grid_agent_purchase"
        failed = settlement_mode != expected_mode
    elif market_status in {"retail_market", "wholesale_market"}:
        expected_mode = "non_grid_agent_purchase"
        failed = settlement_mode == "grid_agent_purchase"

    return _build_result(
        rule_config=rule_config,
        status="fail" if failed else "pass",
        severity=rule_config["severity"] if failed else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and failed,
        expected_value={"market_participation_status": market_status, "expected_settlement_mode": expected_mode},
        actual_value={"settlement_mode": settlement_mode},
        deviation_value=None,
        evidence_ref="bill_header.settlement_mode",
        message="Settlement mode should align with market participation status.",
    )


def _execute_meter_data_quality_low(*, bill: dict, rule_config: dict) -> dict:
    meter = bill["meter_reading"]
    threshold = float(rule_config.get("params", {}).get("data_quality_threshold", 0.85))
    data_quality_score = meter.get("data_quality_score")
    estimate_flag = bool(meter.get("estimate_flag", False))
    missing_dates = not meter.get("reading_start_date") or not meter.get("reading_end_date")
    low_score = data_quality_score is not None and float(data_quality_score) < threshold
    triggered = estimate_flag or missing_dates or low_score
    return _build_result(
        rule_config=rule_config,
        status="warning" if triggered else "pass",
        severity=rule_config["severity"] if triggered else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and triggered,
        expected_value={"data_quality_score_threshold": threshold, "estimate_flag": False, "missing_reading_dates": False},
        actual_value={
            "data_quality_score": data_quality_score,
            "estimate_flag": estimate_flag,
            "missing_reading_dates": missing_dates,
        },
        deviation_value=None,
        evidence_ref="meter_reading.data_quality_score",
        message="Meter data quality should be sufficient for reliable audit execution.",
    )


def _execute_grid_agent_tou_policy_required(*, bill: dict, rule_config: dict) -> dict:
    customer = bill["customer"]
    contract = bill["contract"]
    header = bill["bill_header"]
    meter = bill["meter_reading"]
    if not (
        customer.get("market_participation_status") == "grid_agent"
        and header.get("settlement_mode") == "grid_agent_purchase"
    ):
        return _build_result(
            rule_config=rule_config,
            status="skipped",
            severity="low",
            needs_agent=False,
            expected_value=None,
            actual_value=None,
            deviation_value=None,
            evidence_ref="contract.tou_policy_code",
            message="Rule skipped because the bill is not a grid-agent purchase bill.",
        )

    matched_policies = _non_fallback_policies(rule_config.get("matched_policies", []))
    matched_policy_codes = [item.get("policy_code", "unknown") for item in matched_policies]
    contract_policy_code = contract.get("tou_policy_code")
    contract_signature = _normalize_policy_code_signature(contract_policy_code)
    matched_signatures = {_normalize_policy_code_signature(item) for item in matched_policy_codes}
    tip_required = float(meter.get("tip_kwh", 0.0)) > 0
    deep_valley_required = float(meter.get("deep_valley_kwh", 0.0)) > 0
    supports_tip = _policy_supports_flag(matched_policies, "supports_tip")
    supports_deep_valley = _policy_supports_flag(matched_policies, "supports_deep_valley")

    failed = False
    if not matched_policies:
        failed = True
    elif contract_signature and contract_signature not in matched_signatures:
        failed = True
    elif tip_required and not supports_tip:
        failed = True
    elif deep_valley_required and not supports_deep_valley:
        failed = True

    return _build_result(
        rule_config=rule_config,
        status="fail" if failed else "pass",
        severity=rule_config["severity"] if failed else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and failed,
        expected_value={
            "requires_effective_policy": True,
            "supports_tip": tip_required,
            "supports_deep_valley": deep_valley_required,
        },
        actual_value={
            "matched_policy_codes": matched_policy_codes,
            "contract_tou_policy_code": contract_policy_code,
        },
        deviation_value=None,
        evidence_ref="contract.tou_policy_code",
        message="Grid-agent purchase bills should match an effective provincial TOU policy snapshot.",
    )


def _execute_market_user_no_fixed_tou_after_2026_03_01(*, bill: dict, rule_config: dict) -> dict:
    customer = bill["customer"]
    contract = bill["contract"]
    header = bill["bill_header"]
    bill_date = _bill_month_to_date(header["bill_month"])
    market_status = customer.get("market_participation_status")
    if market_status not in {"retail_market", "wholesale_market"} or bill_date < date(2026, 3, 1):
        return _build_result(
            rule_config=rule_config,
            status="skipped",
            severity="low",
            needs_agent=False,
            expected_value=None,
            actual_value={"market_participation_status": market_status, "bill_month": header["bill_month"]},
            deviation_value=None,
            evidence_ref="bill_header.settlement_mode",
            message="Rule skipped because the bill does not fall into the post-2026-03 market-user branch.",
        )

    matched_policies = _non_fallback_policies(rule_config.get("matched_policies", []))
    matched_policy_codes = [str(item.get("policy_code", "")) for item in matched_policies]
    contract_policy_code = str(contract.get("tou_policy_code") or "")
    settlement_mode = header.get("settlement_mode")
    uses_fixed_government_tou = (
        settlement_mode == "grid_agent_purchase"
        or "grid" in contract_policy_code.lower()
        or any("grid" in item.lower() for item in matched_policy_codes)
    )
    return _build_result(
        rule_config=rule_config,
        status="fail" if uses_fixed_government_tou else "pass",
        severity=rule_config["severity"] if uses_fixed_government_tou else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and uses_fixed_government_tou,
        expected_value={"post_2026_market_user_mode": "non_fixed_government_tou"},
        actual_value={
            "settlement_mode": settlement_mode,
            "contract_tou_policy_code": contract_policy_code,
            "matched_policy_codes": matched_policy_codes,
        },
        deviation_value=None,
        evidence_ref="bill_header.settlement_mode",
        message="Post-2026-03 market users should not be forced through a fixed government TOU template.",
    )


def _execute_zj_tip_seasonal_policy_demo(*, bill: dict, rule_config: dict) -> dict:
    customer = bill["customer"]
    contract = bill["contract"]
    header = bill["bill_header"]
    meter = bill["meter_reading"]
    bill_date = _bill_month_to_date(header["bill_month"])
    if not (
        customer.get("province_code") == "zj"
        and customer.get("customer_type") == "industrial_commercial"
        and bill_date >= date(2021, 10, 1)
    ):
        return _build_result(
            rule_config=rule_config,
            status="skipped",
            severity="low",
            needs_agent=False,
            expected_value=None,
            actual_value=None,
            deviation_value=None,
            evidence_ref="contract.tou_policy_code",
            message="Rule skipped because the bill is outside the Zhejiang demo scope.",
        )

    tip_kwh = float(meter.get("tip_kwh", 0.0))
    contract_policy_code = contract.get("tou_policy_code")
    if tip_kwh <= 0 and not contract_policy_code:
        return _build_result(
            rule_config=rule_config,
            status="skipped",
            severity="low",
            needs_agent=False,
            expected_value=None,
            actual_value={"tip_kwh": tip_kwh, "contract_tou_policy_code": contract_policy_code},
            deviation_value=None,
            evidence_ref="meter_reading.tip_kwh",
            message="Rule skipped because no Zhejiang tip-segment evidence is present.",
        )

    matched_policies = _non_fallback_policies(rule_config.get("matched_policies", []))
    supports_tip = _policy_supports_flag(matched_policies, "supports_tip")
    failed = not matched_policies or not supports_tip
    return _build_result(
        rule_config=rule_config,
        status="fail" if failed else "pass",
        severity=rule_config["severity"] if failed else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and failed,
        expected_value={"province_code": "zj", "supports_tip": True},
        actual_value={
            "contract_tou_policy_code": contract_policy_code,
            "matched_policy_codes": [item.get("policy_code", "unknown") for item in matched_policies],
            "tip_kwh": tip_kwh,
        },
        deviation_value=None,
        evidence_ref="meter_reading.tip_kwh",
        message="Zhejiang demo bills with tip usage should align with a policy version that supports tip segments.",
    )


def _execute_active_reduce_capacity_event_conflict(*, bill: dict, rule_config: dict) -> dict:
    customer = bill["customer"]
    line_items = bill["bill_line_items"]
    active_events = _find_active_events(bill=bill, event_types={"reduce_capacity", "suspend"})
    if not active_events:
        return _build_result(
            rule_config=rule_config,
            status="skipped",
            severity="low",
            needs_agent=False,
            expected_value=None,
            actual_value=None,
            deviation_value=None,
            evidence_ref="audit_events",
            message="Rule skipped because no active reduce-capacity or suspend event exists.",
        )

    basic_charge_mode = customer.get("basic_charge_mode")
    has_demand_charge = _has_line_item_type(line_items, "demand_charge")
    has_capacity_charge = _has_line_item_type(line_items, "capacity_charge")
    if basic_charge_mode == "max_demand":
        triggered = has_demand_charge
    elif basic_charge_mode == "transformer_capacity":
        triggered = has_capacity_charge
    else:
        triggered = has_demand_charge or has_capacity_charge

    return _build_result(
        rule_config=rule_config,
        status="warning" if triggered else "pass",
        severity=rule_config["severity"] if triggered else "low",
        needs_agent=bool(rule_config.get("needs_agent_on_fail", False)) and triggered,
        expected_value={"active_reduce_or_suspend_event": True, "unchanged_basic_charge_collection": False},
        actual_value={
            "basic_charge_mode": basic_charge_mode,
            "active_event_types": [item.get("event_type") for item in active_events],
            "has_demand_charge": has_demand_charge,
            "has_capacity_charge": has_capacity_charge,
        },
        deviation_value=None,
        evidence_ref="audit_events",
        message="Active reduce-capacity or suspend events should not coexist with unchanged basic-charge collection.",
    )


RULE_EXECUTORS = {
    "tou_total_match": _execute_tou_total_match,
    "bill_line_sum_match": _execute_bill_line_sum_match,
    "outstanding_amount_match": _execute_outstanding_amount_match,
    "basic_charge_mode_match": _execute_basic_charge_mode_match,
    "max_demand_over_contract": _execute_max_demand_over_contract,
    "power_factor_threshold": _execute_power_factor_threshold,
    "settlement_mode_market_status_match": _execute_settlement_mode_market_status_match,
    "meter_data_quality_low": _execute_meter_data_quality_low,
    "grid_agent_tou_policy_required": _execute_grid_agent_tou_policy_required,
    "market_user_no_fixed_tou_after_2026_03_01": _execute_market_user_no_fixed_tou_after_2026_03_01,
    "zj_tip_seasonal_policy_demo": _execute_zj_tip_seasonal_policy_demo,
    "active_reduce_capacity_event_conflict": _execute_active_reduce_capacity_event_conflict,
}


def run_rule_engine(
    *,
    bill: dict,
    applied_policies: list[dict],
    compiled_rule_set: list[dict] | None = None,
    db: Session | None = None,
) -> list[dict]:
    if compiled_rule_set:
        rule_set = compiled_rule_set
    else:
        base_rules = get_base_rule_candidates(db=db)
        temporal_rules, _ = get_temporal_rule_candidates(bill=bill, applied_policies=applied_policies, db=db)
        rule_set, _ = compile_rule_set(
            base_rules=base_rules,
            temporal_rules=temporal_rules,
            applied_policies=applied_policies,
        )

    results: list[dict] = []
    for item in rule_set:
        executor_key = item.get("executor_key")
        executor = RULE_EXECUTORS.get(executor_key)
        if executor is None:
            results.append(
                _build_result(
                    rule_config=item,
                    status="skipped",
                    severity="low",
                    needs_agent=False,
                    message=f"Executor not found for executor_key={executor_key}.",
                )
            )
            continue
        results.append(executor(bill=bill, rule_config=item))

    return results


def summarize_risk(rule_results: list[dict]) -> tuple[str, bool]:
    highest = 0
    needs_agent_review = False
    for item in rule_results:
        if item["status"] in {"fail", "warning"}:
            highest = max(highest, _severity_rank(item["severity"]))
        needs_agent_review = needs_agent_review or bool(item["needs_agent"])

    if highest >= 4:
        return "critical", True
    if highest >= 3:
        return "high", needs_agent_review
    if highest >= 2:
        return "medium", needs_agent_review
    return "low", needs_agent_review
