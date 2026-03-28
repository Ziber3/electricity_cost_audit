from __future__ import annotations

from electricity_cost_audit_v1.parser.contracts import ParserInput, RawExtractionResult
from electricity_cost_audit_v1.parser.normalizers.base import BaseNormalizer


class ContractNormalizer(BaseNormalizer):
    name = "contract_normalizer"

    def supports(self, source_type: str) -> bool:
        return source_type == "contract"

    def normalize(self, parser_input: ParserInput, raw_result: RawExtractionResult) -> dict:
        return {
            "source_type": parser_input.source_type,
            "file_path": parser_input.file_path,
            "key_values": raw_result.key_values,
            "metadata": raw_result.metadata,
        }
