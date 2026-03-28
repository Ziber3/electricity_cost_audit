from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from electricity_cost_audit_v1.parser.contracts import DocumentType, ParserInput


def detect_document_type(parser_input: ParserInput) -> DocumentType:
    suffix = Path(parser_input.file_path).suffix.lower()
    if suffix in {".xlsx", ".xlsm", ".xltx", ".xltm"}:
        return "excel"
    if suffix == ".pdf":
        try:
            reader = PdfReader(parser_input.file_path)
            extracted = []
            for page in reader.pages[:2]:
                extracted.append(page.extract_text() or "")
            text = "\n".join(extracted).strip()
            if len(text) >= 50:
                return "digital_pdf"
            return "scanned_pdf"
        except Exception:
            return "unknown"
    return "unknown"
