from __future__ import annotations


def validate_business_required_fields(data: dict) -> list[str]:
    errors: list[str] = []
    customer = data.get("customer", {})
    meter_reading = data.get("meter_reading", {})
    bill_header = data.get("bill_header", {})

    if not customer.get("customer_id"):
        errors.append("customer.customer_id is required")
    if not bill_header.get("bill_month"):
        errors.append("bill_header.bill_month is required")
    if bill_header.get("total_amount") is None:
        errors.append("bill_header.total_amount is required")
    if meter_reading.get("total_kwh") is None:
        errors.append("meter_reading.total_kwh is required")
    if not data.get("bill_line_items"):
        errors.append("bill_line_items must contain at least one record")
    return errors
