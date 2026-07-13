from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ApiResponse:
    status_code: int
    body: dict[str, Any]
