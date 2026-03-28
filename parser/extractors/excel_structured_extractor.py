from __future__ import annotations

from electricity_cost_audit_v1.parser.contracts import ParserInput, RawExtractionResult
from electricity_cost_audit_v1.parser.extractors.base import BaseExtractor
from electricity_cost_audit_v1.parser.loaders.excel_loader import load_excel_workbook
from electricity_cost_audit_v1.parser.mappers.field_mapper import normalize_key, normalize_scalar_value


class ExcelStructuredExtractor(BaseExtractor):
    name = "excel_structured_extractor"

    def supports(self, document_type: str, source_type: str) -> bool:
        return document_type == "excel" and source_type in {"bill", "contract"}

    def extract(self, parser_input: ParserInput) -> RawExtractionResult:
        workbook = load_excel_workbook(parser_input.file_path)
        tables: list[dict] = []
        key_values: list[dict] = []
        raw_text_parts: list[str] = []

        for sheet in workbook.worksheets:
            rows = [
                [normalize_scalar_value(cell) for cell in row]
                for row in sheet.iter_rows(values_only=True)
            ]
            rows = [row for row in rows if any(cell not in (None, "") for cell in row)]
            if not rows:
                continue

            normalized_title = normalize_key(sheet.title)
            is_kv_sheet = normalized_title in {"customer", "contract", "meter_reading", "bill_header"}

            if is_kv_sheet:
                pairs = []
                for row in rows:
                    if len(row) < 2 or row[0] in (None, ""):
                        continue
                    key = normalize_key(str(row[0]))
                    value = row[1]
                    pairs.append({"key": key, "value": value})
                    key_values.append({"sheet_name": sheet.title, "key": key, "value": value})
                    raw_text_parts.append(f"{sheet.title}:{key}={value}")
                tables.append({"sheet_name": sheet.title, "table_type": "key_value", "pairs": pairs})
                continue

            headers = [normalize_key(str(cell)) for cell in rows[0]]
            records = []
            for row in rows[1:]:
                record = {}
                for index, header in enumerate(headers):
                    if not header:
                        continue
                    record[header] = row[index] if index < len(row) else None
                if any(value not in (None, "") for value in record.values()):
                    records.append(record)
                    raw_text_parts.append(f"{sheet.title}:{record}")

            tables.append(
                {
                    "sheet_name": sheet.title,
                    "table_type": "records",
                    "headers": headers,
                    "records": records,
                }
            )

        return RawExtractionResult(
            status="success" if tables else "failed",
            document_type="excel",
            source_type=parser_input.source_type,
            extractor_name=self.name,
            raw_text="\n".join(raw_text_parts),
            tables=tables,
            key_values=key_values,
            metadata={"sheet_count": len(workbook.sheetnames), "sheet_names": list(workbook.sheetnames)},
        )
