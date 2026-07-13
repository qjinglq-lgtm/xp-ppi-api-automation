from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LoginResult:
    role: str
    token: str
