from __future__ import annotations

from datetime import datetime
from typing import Any

from electricity_cost_audit_v1.graph.state import AuditState


def append_workflow_step(
    state: AuditState,
    *,
    step_name: str,
    step_type: str = "system",
    status: str = "succeeded",
    summary: str = "",
    input_summary: dict[str, Any] | None = None,
    output_summary: dict[str, Any] | None = None,
    decision: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
    error_category: str | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
    exception_class: str | None = None,
    is_retriable: bool = False,
    attempt_no: int = 1,
    duration_ms: int | None = 0,
) -> None:
    steps = list(state.get("workflow_steps", []))
    timestamp = datetime.utcnow()
    entry: dict[str, Any] = {
        "seq": len(steps) + 1,
        "step_name": step_name,
        "step_type": step_type,
        "status": status,
        "attempt_no": attempt_no,
        "is_retriable": is_retriable,
        "duration_ms": duration_ms,
        "started_at": timestamp,
        "finished_at": timestamp,
    }
    if summary:
        entry["summary"] = summary
    if input_summary is not None:
        entry["input_summary"] = input_summary
    if output_summary is not None:
        entry["output_summary"] = output_summary
    if decision is not None:
        entry["decision"] = decision
    if data:
        entry["data"] = data
        if output_summary is None:
            entry["output_summary"] = data
    if error_category:
        entry["error_category"] = error_category
    if error_code:
        entry["error_code"] = error_code
    if error_message:
        entry["error_message"] = error_message
    if exception_class:
        entry["exception_class"] = exception_class
    steps.append(entry)
    state["workflow_steps"] = steps
