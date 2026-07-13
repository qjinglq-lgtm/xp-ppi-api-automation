from __future__ import annotations

from dataclasses import dataclass, field

import requests


@dataclass
class RuntimeContext:
    env: str
    config: dict
    users: dict
    tokens: dict[str, str] = field(default_factory=dict)
    sessions: dict[str, requests.Session] = field(default_factory=dict)

    def get_token(self, role: str) -> str | None:
        return self.tokens.get(role)

    def set_token(self, role: str, token: str) -> None:
        self.tokens[role] = token

    def get_session(self, role: str) -> requests.Session | None:
        return self.sessions.get(role)

    def set_session(self, role: str, session: requests.Session) -> None:
        self.sessions[role] = session
