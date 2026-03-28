from __future__ import annotations

from electricity_cost_audit_v1.parser.mappers.field_mapper import normalize_key


def _records_for_sheet(tables: list[dict], target_sheet: str) -> list[dict]:
    normalized_target = normalize_key(target_sheet)
    for table in tables:
        if normalize_key(table.get("sheet_name", "")) == normalized_target and table.get("table_type") == "records":
            return table.get("records", [])
    return []


def map_bill_line_items(tables: list[dict]) -> list[dict]:
    return _records_for_sheet(tables, "bill_line_items")


def map_audit_events(tables: list[dict]) -> list[dict]:
    return _records_for_sheet(tables, "audit_events")
