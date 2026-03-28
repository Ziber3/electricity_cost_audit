from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from electricity_cost_audit_v1.app.config import settings
from electricity_cost_audit_v1.parser.exceptions import ParserError


@dataclass
class OcrResult:
    status: str
    text: str | None = None
    pages: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class OcrProviderNotConfigured(ParserError):
    pass


def run_remote_ocr(*, file_path: str) -> OcrResult:
    if not settings.ocr_provider:
        raise OcrProviderNotConfigured("OCR provider is not configured.")

    return OcrResult(
        status="partial_success",
        text=None,
        pages=[],
        metadata={
            "provider": settings.ocr_provider,
            "endpoint": settings.ocr_endpoint,
            "reserved_interface": True,
            "file_path": file_path,
        },
        warnings=[
            "OCR interface is reserved but no concrete provider client is implemented in V1."
        ],
    )
