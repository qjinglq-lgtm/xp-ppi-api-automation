from __future__ import annotations

from core.client import ApiClient
from models.auth_models import LoginResult


class AuthApi:
    def __init__(self, client: ApiClient) -> None:
        self.client = client

    def login(self, role: str = "default") -> LoginResult:
        token = self.client.auth.login(role)
        return LoginResult(role=role, token=token)
