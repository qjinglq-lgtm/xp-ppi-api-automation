from __future__ import annotations

from typing import Any


def assert_has_keys(payload: dict[str, Any], required_keys: list[str]) -> None:
    missing = [key for key in required_keys if key not in payload]
    assert not missing, f"Missing keys: {missing}. Payload: {payload}"
