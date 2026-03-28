from __future__ import annotations

from pydantic import ValidationError

from electricity_cost_audit_v1.schemas.standardized_bill import StandardizedBillInput


def validate_standardized_schema(data: dict) -> list[str]:
    try:
        StandardizedBillInput.model_validate(data)
        return []
    except ValidationError as exc:
        return [error["msg"] for error in exc.errors()]
