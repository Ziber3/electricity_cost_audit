from __future__ import annotations

from electricity_cost_audit_v1.parser.contracts import ParserInput, RawExtractionResult
from electricity_cost_audit_v1.parser.extractors.base import BaseExtractor
from electricity_cost_audit_v1.parser.loaders.pdf_loader import load_pdf_reader
from electricity_cost_audit_v1.parser.mappers.field_mapper import normalize_key


class PdfNativeExtractor(BaseExtractor):
    name = "pdf_native_extractor"

    def supports(self, document_type: str, source_type: str) -> bool:
        return document_type == "digital_pdf"

    def extract(self, parser_input: ParserInput) -> RawExtractionResult:
        reader = load_pdf_reader(parser_input.file_path)
        pages = []
        key_values = []
        raw_parts = []

        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            pages.append({"page_number": index, "text": text})
            raw_parts.append(text)
            for line in text.splitlines():
                if ":" in line:
                    left, right = line.split(":", 1)
                    key_values.append({"page_number": index, "key": normalize_key(left), "value": right.strip()})

        raw_text = "\n".join(item for item in raw_parts if item)
        return RawExtractionResult(
            status="success" if raw_text else "partial_success",
            document_type="digital_pdf",
            source_type=parser_input.source_type,
            extractor_name=self.name,
            raw_text=raw_text,
            pages=pages,
            key_values=key_values,
            warnings=[] if raw_text else ["PDF parsed but no text extracted from pages."],
        )
