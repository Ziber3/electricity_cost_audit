from __future__ import annotations

from abc import ABC, abstractmethod

from electricity_cost_audit_v1.parser.contracts import ParserInput, RawExtractionResult


class BaseExtractor(ABC):
    name: str

    @abstractmethod
    def supports(self, document_type: str, source_type: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def extract(self, parser_input: ParserInput) -> RawExtractionResult:
        raise NotImplementedError
