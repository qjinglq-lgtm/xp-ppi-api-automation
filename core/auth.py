from __future__ import annotations

from typing import Any

import requests

from auth.session_manager import SessionManager
from core.context import RuntimeContext


def _extract_by_path(payload: dict[str, Any], path: str) -> Any:
    current: Any = payload
    for segment in path.split("."):
        if not isinstance(current, dict) or segment not in current:
            raise KeyError(f"Field path not found: {path}")
        current = current[segment]
    return current


class AuthClient:
    def __init__(self, context: RuntimeContext) -> None:
        self.context = context
        self.config = context.config
        self.mode = self.config.get("auth", {}).get("mode", "token")
        self.session_manager = SessionManager(context)

    def login(self, role: str = "default", force_refresh: bool = False) -> str:
        if self.mode == "cookie_session":
            session = self.session_manager.build_session(role=role, force_refresh=force_refresh)
            self.context.set_session(role, session)
            return f"session:{role}"

        cached_token = self.context.get_token(role)
        if cached_token and not force_refresh:
            return cached_token

        user = self.context.users.get(role)
        if not user:
            raise KeyError(f"User role not found in users.yaml: {role}")

        auth_config = self.config["auth"]
        payload = {
            auth_config["username_field"]: user["username"],
            auth_config["password_field"]: user["password"],
        }

        url = f'{self.config["base_url"]}{auth_config["login_path"]}'
        method = auth_config.get("method", "POST").upper()
        headers = dict(self.config.get("headers", {}))
        timeout = self.config.get("timeout", 10)
        verify = self.config.get("verify_ssl", False)

        if method != "POST":
            raise ValueError("Only POST login is supported in the initial scaffold.")

        response = requests.post(url, json=payload, headers=headers, timeout=timeout, verify=verify)
        response.raise_for_status()
        body = response.json()

        success_code_field = auth_config.get("success_code_field")
        success_code_value = auth_config.get("success_code_value")
        if success_code_field is not None:
            actual_code = _extract_by_path(body, success_code_field)
            if actual_code != success_code_value:
                raise AssertionError(
                    f"Login failed for role={role}, expected code {success_code_value}, got {actual_code}"
                )

        token = _extract_by_path(body, auth_config["token_field"])
        self.context.set_token(role, token)
        return token
