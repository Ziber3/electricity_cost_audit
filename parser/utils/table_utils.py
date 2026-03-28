from __future__ import annotations


def drop_empty_records(records: list[dict]) -> list[dict]:
    return [record for record in records if any(value not in (None, "") for value in record.values())]
