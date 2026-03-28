from __future__ import annotations

from openpyxl import load_workbook

from electricity_cost_audit_v1.parser.loaders.file_loader import ensure_file_exists


def load_excel_workbook(file_path: str):
    ensure_file_exists(file_path)
    return load_workbook(file_path, data_only=True, read_only=True)
