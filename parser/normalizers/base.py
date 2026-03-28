from __future__ import annotations

from abc import ABC, abstractmethod

from electricity_cost_audit_v1.parser.contracts import ParserInput, RawExtractionResult


class BaseNormalizer(ABC):
    name: str

    @abstractmethod
    def supports(self, source_type: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def normalize(self, parser_input: ParserInput, raw_result: RawExtractionResult) -> dict:
        raise NotImplementedError
