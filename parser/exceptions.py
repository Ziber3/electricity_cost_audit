class ParserError(Exception):
    pass


class UnsupportedDocumentError(ParserError):
    pass


class ValidationFailedError(ParserError):
    pass
