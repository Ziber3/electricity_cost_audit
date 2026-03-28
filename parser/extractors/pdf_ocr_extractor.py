from __future__ import annotations

from electricity_cost_audit_v1.parser.contracts import ParserInput, RawExtractionResult
from electricity_cost_audit_v1.parser.extractors.base import BaseExtractor
from electricity_cost_audit_v1.parser.ocr_client import OcrProviderNotConfigured, run_remote_ocr


class PdfOcrExtractor(BaseExtractor):
    name = "pdf_ocr_extractor"

    def supports(self, document_type: str, source_type: str) -> bool:
        return document_type == "scanned_pdf"

    def extract(self, parser_input: ParserInput) -> RawExtractionResult:
        try:
            ocr_result = run_remote_ocr(file_path=parser_input.file_path)
            return RawExtractionResult(
                status=ocr_result.status,  # type: ignore[arg-type]
                document_type="scanned_pdf",
                source_type=parser_input.source_type,
                extractor_name=self.name,
                raw_text=ocr_result.text,
                pages=ocr_result.pages,
                metadata=ocr_result.metadata,
                warnings=ocr_result.warnings,
            )
        except OcrProviderNotConfigured:
            pass

        return RawExtractionResult(
            status="partial_success",
            document_type="scanned_pdf",
            source_type=parser_input.source_type,
            extractor_name=self.name,
            warnings=[
                "Scanned PDF OCR is not enabled in V1. Route this file to Azure Document Intelligence or Google Document AI in V2."
            ],
        )
