from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from electricity_cost_audit_v1.app.db import commit_with_retry
from electricity_cost_audit_v1.rules.engine import RULE_EXECUTOR_MAP


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DEMO_RULE_LIBRARY_PATH = PACKAGE_ROOT / "examples" / "demo_rule_library_v1.json"

TEMPORAL_RULE_POLICY_HINTS: dict[str, list[str]] = {
    "GRID_AGENT_TOU_POLICY_REQUIRED": ["zj_grid_tou_2025_v2"],
    "ZJ_TIP_SEASONAL_POLICY_DEMO": ["zj_grid_tou_2025_v2"],
}


def _load_demo_rule_library() -> dict:
    return json.loads(DEMO_RULE_LIBRARY_PATH.read_text(encoding="utf-8"))


def _json_dumps(value) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False)


def _iter_library_rules(library: dict):
    sections = (
        ("base_rules", "base"),
        ("temporal_rules", "temporal"),
        ("event_rules", "event"),
    )
    for section_name, rule_layer in sections:
        for rule_order, item in enumerate(library.get(section_name, []), start=1):
            yield section_name, rule_layer, rule_order, item


def _upsert_rule_definitions(db: Session, *, library: dict) -> None:
    source_version = library.get("version")
    statement = text(
        """
        INSERT INTO rule_definitions (
            rule_code,
            rule_name,
            rule_layer,
            category,
            priority,
            rule_nature,
            executor_key,
            required_fields_json,
            default_params_json,
            severity_on_fail,
            needs_agent_on_fail,
            demo_logic,
            enabled,
            source_version
        ) VALUES (
            :rule_code,
            :rule_name,
            :rule_layer,
            :category,
            :priority,
            :rule_nature,
            :executor_key,
            CAST(:required_fields_json AS JSON),
            CAST(:default_params_json AS JSON),
            :severity_on_fail,
            :needs_agent_on_fail,
            :demo_logic,
            :enabled,
            :source_version
        )
        ON DUPLICATE KEY UPDATE
            rule_name = VALUES(rule_name),
            rule_layer = VALUES(rule_layer),
            category = VALUES(category),
            priority = VALUES(priority),
            rule_nature = VALUES(rule_nature),
            executor_key = VALUES(executor_key),
            required_fields_json = VALUES(required_fields_json),
            default_params_json = VALUES(default_params_json),
            severity_on_fail = VALUES(severity_on_fail),
            needs_agent_on_fail = VALUES(needs_agent_on_fail),
            demo_logic = VALUES(demo_logic),
            enabled = VALUES(enabled),
            source_version = VALUES(source_version)
        """
    )
    for _, rule_layer, _, item in _iter_library_rules(library):
        db.execute(
            statement,
            {
                "rule_code": item["rule_id"],
                "rule_name": item["rule_id"],
                "rule_layer": rule_layer,
                "category": item.get("category", rule_layer),
                "priority": item.get("priority", "P1"),
                "rule_nature": item.get("rule_nature"),
                "executor_key": RULE_EXECUTOR_MAP.get(item["rule_id"]),
                "required_fields_json": _json_dumps(item.get("required_fields", [])),
                "default_params_json": _json_dumps(item.get("default_params", {})),
                "severity_on_fail": item.get("severity_on_fail", "medium"),
                "needs_agent_on_fail": bool(item.get("needs_agent_on_fail", False)),
                "demo_logic": item.get("demo_logic"),
                "enabled": True,
                "source_version": source_version,
            },
        )


def _load_rule_definition_ids(db: Session) -> dict[str, int]:
    rows = db.execute(text("SELECT id, rule_code FROM rule_definitions")).mappings().all()
    return {str(item["rule_code"]): int(item["id"]) for item in rows}


def _load_policy_version_ids(db: Session) -> dict[str, int]:
    rows = db.execute(text("SELECT id, policy_code FROM policy_versions")).mappings().all()
    return {str(item["policy_code"]): int(item["id"]) for item in rows}


def _build_binding_rows(*, library: dict, rule_definition_ids: dict[str, int], policy_version_ids: dict[str, int]) -> list[dict]:
    rows: list[dict] = []
    source_version = library.get("version")
    for section_name, rule_layer, rule_order, item in _iter_library_rules(library):
        rule_id = item["rule_id"]
        rule_definition_id = rule_definition_ids.get(rule_id)
        if rule_definition_id is None:
            continue

        if section_name == "base_rules":
            rows.append(
                {
                    "binding_key": f"global_base::{rule_id}",
                    "policy_version_id": None,
                    "rule_definition_id": rule_definition_id,
                    "binding_scope": "global_base",
                    "rule_order": rule_order,
                    "enabled": True,
                    "threshold_params_json": _json_dumps(item.get("default_params", {})),
                    "severity_override": None,
                    "evidence_requirements_json": None,
                    "condition_json": _json_dumps({"rule_layer": rule_layer}),
                    "source_version": source_version,
                }
            )
            continue

        if section_name == "event_rules":
            rows.append(
                {
                    "binding_key": f"global_event::{rule_id}",
                    "policy_version_id": None,
                    "rule_definition_id": rule_definition_id,
                    "binding_scope": "global_event",
                    "rule_order": rule_order,
                    "enabled": True,
                    "threshold_params_json": _json_dumps(item.get("default_params", {})),
                    "severity_override": None,
                    "evidence_requirements_json": None,
                    "condition_json": _json_dumps({"rule_layer": rule_layer}),
                    "source_version": source_version,
                }
            )
            continue

        target_policy_codes = TEMPORAL_RULE_POLICY_HINTS.get(rule_id, [])
        if target_policy_codes:
            policy_version_id = next((policy_version_ids.get(code) for code in target_policy_codes if code in policy_version_ids), None)
            rows.append(
                {
                    "binding_key": f"policy_demo::{rule_id}",
                    "policy_version_id": policy_version_id,
                    "rule_definition_id": rule_definition_id,
                    "binding_scope": "policy",
                    "rule_order": rule_order,
                    "enabled": True,
                    "threshold_params_json": _json_dumps(item.get("default_params", {})),
                    "severity_override": None,
                    "evidence_requirements_json": None,
                    "condition_json": _json_dumps({"target_policy_codes": target_policy_codes}),
                    "source_version": source_version,
                }
            )
        else:
            rows.append(
                {
                    "binding_key": f"global_temporal::{rule_id}",
                    "policy_version_id": None,
                    "rule_definition_id": rule_definition_id,
                    "binding_scope": "global_temporal",
                    "rule_order": rule_order,
                    "enabled": True,
                    "threshold_params_json": _json_dumps(item.get("default_params", {})),
                    "severity_override": None,
                    "evidence_requirements_json": None,
                    "condition_json": _json_dumps({"rule_layer": rule_layer}),
                    "source_version": source_version,
                }
            )
    return rows


def _upsert_policy_rule_bindings(db: Session, *, binding_rows: list[dict]) -> None:
    statement = text(
        """
        INSERT INTO policy_rule_bindings (
            binding_key,
            policy_version_id,
            rule_definition_id,
            binding_scope,
            rule_order,
            enabled,
            threshold_params_json,
            severity_override,
            evidence_requirements_json,
            condition_json,
            source_version
        ) VALUES (
            :binding_key,
            :policy_version_id,
            :rule_definition_id,
            :binding_scope,
            :rule_order,
            :enabled,
            CAST(:threshold_params_json AS JSON),
            :severity_override,
            CAST(:evidence_requirements_json AS JSON),
            CAST(:condition_json AS JSON),
            :source_version
        )
        ON DUPLICATE KEY UPDATE
            policy_version_id = VALUES(policy_version_id),
            rule_definition_id = VALUES(rule_definition_id),
            binding_scope = VALUES(binding_scope),
            rule_order = VALUES(rule_order),
            enabled = VALUES(enabled),
            threshold_params_json = VALUES(threshold_params_json),
            severity_override = VALUES(severity_override),
            evidence_requirements_json = VALUES(evidence_requirements_json),
            condition_json = VALUES(condition_json),
            source_version = VALUES(source_version)
        """
    )
    for item in binding_rows:
        db.execute(statement, item)


def _sync_demo_rule_library_once(db: Session) -> dict:
    library = _load_demo_rule_library()
    _upsert_rule_definitions(db, library=library)
    rule_definition_ids = _load_rule_definition_ids(db)
    policy_version_ids = _load_policy_version_ids(db)
    binding_rows = _build_binding_rows(
        library=library,
        rule_definition_ids=rule_definition_ids,
        policy_version_ids=policy_version_ids,
    )
    _upsert_policy_rule_bindings(db, binding_rows=binding_rows)
    return {
        "rule_definition_count": len(rule_definition_ids),
        "policy_rule_binding_count": len(binding_rows),
        "source_version": library.get("version"),
    }


def sync_demo_rule_library(db: Session) -> dict:
    summary = _sync_demo_rule_library_once(db)
    commit_with_retry(
        db,
        prepare_next_attempt=lambda *_: _sync_demo_rule_library_once(db),
    )
    return summary
