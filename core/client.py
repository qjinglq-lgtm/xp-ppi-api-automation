from __future__ import annotations

from typing import Any

import requests

from core.auth import AuthClient
from core.context import RuntimeContext


class ApiClient:
    def __init__(self, context: RuntimeContext) -> None:
        self.context = context
        self.config = context.config
        self.auth = AuthClient(context)
        self.mode = self.config.get("auth", {}).get("mode", "token")

    def build_headers(self, role: str | None = None, extra_headers: dict[str, str] | None = None) -> dict[str, str]:
        headers = dict(self.config.get("headers", {}))
        if role and self.mode == "token":
            token = self.auth.login(role)
            headers["Authorization"] = f"Bearer {token}"
        if extra_headers:
            headers.update(extra_headers)
        return headers

    def request(
        self,
        method: str,
        path: str,
        *,
        role: str | None = None,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | list[Any] | None = None,
        data: Any = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        url = f'{self.config["base_url"]}{path}'
        session: requests.Session | None = None
        if role and self.mode == "cookie_session":
            self.auth.login(role)
            session = self.context.get_session(role)

        requester = session.request if session else requests.request
        response = requester(
            method=method.upper(),
            url=url,
            params=params,
            json=json,
            data=data,
            headers=self.build_headers(role=role, extra_headers=headers),
            timeout=self.config.get("timeout", 10),
            verify=self.config.get("verify_ssl", False),
        )

        if role and self.mode == "cookie_session" and response.status_code in {401, 403}:
            self.auth.login(role, force_refresh=True)
            refreshed_session = self.context.get_session(role)
            if refreshed_session:
                response = refreshed_session.request(
                    method=method.upper(),
                    url=url,
                    params=params,
                    json=json,
                    data=data,
                    headers=self.build_headers(role=role, extra_headers=headers),
                    timeout=self.config.get("timeout", 10),
                    verify=self.config.get("verify_ssl", False),
                )
        return response
