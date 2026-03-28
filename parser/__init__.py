from electricity_cost_audit_v1.parser.contracts import ParserInput, StandardizedParseResult
from electricity_cost_audit_v1.parser.orchestrator import ParseOrchestrator


def parse_document(parser_input: ParserInput) -> StandardizedParseResult:
    return ParseOrchestrator().parse(parser_input)


__all__ = ["ParserInput", "ParseOrchestrator", "StandardizedParseResult", "parse_document"]
