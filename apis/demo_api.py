from __future__ import annotations

from requests import Response

from core.client import ApiClient


class DemoApi:
    def __init__(self, client: ApiClient) -> None:
        self.client = client

    def get_profile(self, role: str = "default") -> Response:
        path = self.client.config.get("demo", {}).get("profile_path", "/api/user/profile")
        return self.client.request("GET", path, role=role)
