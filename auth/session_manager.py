from __future__ import annotations

import json
from pathlib import Path

import requests

from auth.playwright_login import PlaywrightLoginManager
from commons.logger import get_logger
from core.context import RuntimeContext


logger = get_logger(__name__)


class SessionManager:
    def __init__(self, context: RuntimeContext) -> None:
        self.context = context
        self.config = context.config
        self.auth_config = self.config.get("auth", {})
        self.mode = self.auth_config.get("mode", "token")
        self.login_manager = PlaywrightLoginManager(context.config, context.users)

    def build_session(self, role: str = "default", force_refresh: bool = False) -> requests.Session:
        session = requests.Session()
        session.headers.update(self.config.get("headers", {}))

        if self.mode == "cookie_session":
            state_path = self.login_manager.login_and_save_state(role=role, force_refresh=force_refresh)
            self._load_cookies_from_storage_state(session, state_path)
        return session

    def _load_cookies_from_storage_state(self, session: requests.Session, state_path: Path) -> None:
        with state_path.open("r", encoding="utf-8") as file:
            state = json.load(file)

        cookies = state.get("cookies", [])
        for cookie in cookies:
            session.cookies.set(
                name=cookie["name"],
                value=cookie["value"],
                domain=cookie.get("domain"),
                path=cookie.get("path", "/"),
            )
        logger.info("Loaded %s cookies from %s", len(cookies), state_path)
