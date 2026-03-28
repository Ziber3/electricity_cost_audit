from __future__ import annotations

from pypdf import PdfReader

from electricity_cost_audit_v1.parser.loaders.file_loader import ensure_file_exists


def load_pdf_reader(file_path: str) -> PdfReader:
    ensure_file_exists(file_path)
    return PdfReader(file_path)
