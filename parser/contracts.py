from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


DocumentType = Literal["excel", "digital_pdf", "scanned_pdf", "unknown"]
SourceType = Literal["bill", "contract", "policy", "unknown"]
ParseStatus = Literal["success", "partial_success", "failed"]


@dataclass
class ParserInput:
    file_path: str
    source_type: SourceType
    filename: str | None = None
    tenant_id: str | None = None
    task_code: str | None = None
    extras: dict[str, Any] = field(default_factory=dict)


@dataclass
class RawExtractionResult:
    status: ParseStatus
    document_type: DocumentType
    source_type: SourceType
    extractor_name: str
    raw_text: str | None = None
    tables: list[dict[str, Any]] = field(default_factory=list)
    key_values: list[dict[str, Any]] = field(default_factory=list)
    pages: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StandardizedParseResult:
    status: ParseStatus
    document_type: DocumentType
    source_type: SourceType
    extractor_name: str
    standardized_json: dict[str, Any] | None = None
    raw_extraction_json: dict[str, Any] | None = None
    validation_errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    trace: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
