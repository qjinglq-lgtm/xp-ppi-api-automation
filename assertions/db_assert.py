from __future__ import annotations

from typing import Any


def assert_record_exists(record: dict[str, Any] | None, message: str = "Expected DB record to exist") -> None:
    assert record is not None, message


def assert_record_not_exists(record: dict[str, Any] | None, message: str = "Expected DB record not to exist") -> None:
    assert record is None, message


def assert_field_equals(record: dict[str, Any], field: str, expected: Any) -> None:
    actual = record.get(field)
    assert actual == expected, f"DB field mismatch: field={field}, expected={expected}, actual={actual}, record={record}"


def assert_response_list_matches_db_count(response_items: list[Any], db_count: int) -> None:
    assert len(response_items) == db_count, (
        f"Response item count does not match DB count: response={len(response_items)}, db={db_count}"
    )
