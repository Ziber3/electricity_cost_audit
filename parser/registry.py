from __future__ import annotations

from electricity_cost_audit_v1.parser.extractors.base import BaseExtractor
from electricity_cost_audit_v1.parser.extractors.excel_structured_extractor import ExcelStructuredExtractor
from electricity_cost_audit_v1.parser.extractors.pdf_native_extractor import PdfNativeExtractor
from electricity_cost_audit_v1.parser.extractors.pdf_ocr_extractor import PdfOcrExtractor
from electricity_cost_audit_v1.parser.normalizers.base import BaseNormalizer
from electricity_cost_audit_v1.parser.normalizers.contract_normalizer import ContractNormalizer
from electricity_cost_audit_v1.parser.normalizers.electricity_bill_normalizer import ElectricityBillNormalizer


class ParserRegistry:
    def __init__(self) -> None:
        self.extractors: list[BaseExtractor] = [
            ExcelStructuredExtractor(),
            PdfNativeExtractor(),
            PdfOcrExtractor(),
        ]
        self.normalizers: list[BaseNormalizer] = [
            ElectricityBillNormalizer(),
            ContractNormalizer(),
        ]

    def find_extractor(self, *, document_type: str, source_type: str) -> BaseExtractor | None:
        return next(
            (item for item in self.extractors if item.supports(document_type=document_type, source_type=source_type)),
            None,
        )

    def find_normalizer(self, *, source_type: str) -> BaseNormalizer | None:
        return next((item for item in self.normalizers if item.supports(source_type=source_type)), None)
