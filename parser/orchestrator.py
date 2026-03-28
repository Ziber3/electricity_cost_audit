from __future__ import annotations

from electricity_cost_audit_v1.parser.contracts import ParserInput, StandardizedParseResult
from electricity_cost_audit_v1.parser.detector import detect_document_type
from electricity_cost_audit_v1.parser.exceptions import UnsupportedDocumentError
from electricity_cost_audit_v1.parser.registry import ParserRegistry
from electricity_cost_audit_v1.parser.validators.business_validator import validate_business_required_fields
from electricity_cost_audit_v1.parser.validators.schema_validator import validate_standardized_schema


class ParseOrchestrator:
    def __init__(self) -> None:
        self.registry = ParserRegistry()

    def parse(self, parser_input: ParserInput) -> StandardizedParseResult:
        document_type = detect_document_type(parser_input)
        extractor = self.registry.find_extractor(
            document_type=document_type,
            source_type=parser_input.source_type,
        )
        if extractor is None:
            raise UnsupportedDocumentError(
                f"No extractor for document_type={document_type}, source_type={parser_input.source_type}"
            )

        raw_result = extractor.extract(parser_input)
        normalized_payload = None
        validation_errors: list[str] = []
        warnings = list(raw_result.warnings)

        normalizer = self.registry.find_normalizer(source_type=parser_input.source_type)
        if normalizer is not None and raw_result.status != "failed":
            normalized_payload = normalizer.normalize(parser_input, raw_result)
            if parser_input.source_type == "bill":
                validation_errors.extend(validate_standardized_schema(normalized_payload))
                validation_errors.extend(validate_business_required_fields(normalized_payload))

        status = raw_result.status
        if normalized_payload is not None and not validation_errors and status != "failed":
            status = "success"
        elif normalized_payload is not None and status != "failed":
            status = "partial_success"

        return StandardizedParseResult(
            status=status,
            document_type=document_type,
            source_type=parser_input.source_type,
            extractor_name=raw_result.extractor_name,
            standardized_json=normalized_payload,
            raw_extraction_json=raw_result.to_dict(),
            validation_errors=validation_errors,
            warnings=warnings,
            trace={
                "document_type": document_type,
                "extractor_name": raw_result.extractor_name,
                "normalizer_name": normalizer.name if normalizer is not None else None,
            },
        )
