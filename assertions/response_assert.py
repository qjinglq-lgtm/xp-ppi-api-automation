from __future__ import annotations

from typing import Any

from requests import Response


def assert_status_code(response: Response, expected: int = 200) -> None:
    assert response.status_code == expected, (
        f"Expected status code {expected}, got {response.status_code}. Body: {response.text}"
    )


def assert_business_code(payload: dict[str, Any], field: str = "code", expected: Any = 0) -> None:
    actual = payload.get(field)
    assert actual == expected, f"Expected business code {expected}, got {actual}. Payload: {payload}"
