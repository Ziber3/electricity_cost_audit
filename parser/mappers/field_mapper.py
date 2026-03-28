from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal


def normalize_key(value: str) -> str:
    text = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fa5]+", "_", value.strip())
    return text.strip("_").lower()


def normalize_scalar_value(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        lowered = stripped.lower()
        if lowered in {"true", "yes", "y"}:
            return True
        if lowered in {"false", "no", "n"}:
            return False
        try:
            if "." in stripped:
                return float(stripped)
            return int(stripped)
        except ValueError:
            return stripped
    return value


def merge_key_value_tables(tables: list[dict]) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for table in tables:
        sheet_name = normalize_key(table.get("sheet_name", ""))
        if table.get("table_type") == "key_value":
            pairs = table.get("pairs", [])
            result[sheet_name] = {item["key"]: item.get("value") for item in pairs if item.get("key")}
    return result
