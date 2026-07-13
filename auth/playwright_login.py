from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError, sync_playwright

from commons.logger import get_logger


logger = get_logger(__name__)


class PlaywrightLoginManager:
    def __init__(self, config: dict, users: dict) -> None:
        self.config = config
        self.users = users
        self.auth_config = config.get("auth", {})
        self.playwright_config = self.auth_config.get("playwright", {})

    def login_and_save_state(self, role: str = "default", force_refresh: bool = False) -> Path:
        state_path = Path(self.playwright_config.get("state_file", "states/test_state.json"))
        if state_path.exists() and not force_refresh:
            logger.info("Using existing Playwright state file: %s", state_path)
            return state_path

        state_path.parent.mkdir(parents=True, exist_ok=True)
        if state_path.exists() and force_refresh:
            state_path.unlink()

        user = self.users.get(role)
        if not user:
            raise KeyError(f"User role not found in users config: {role}")

        login_url = self.playwright_config.get("login_url")
        if not login_url:
            raise ValueError("auth.playwright.login_url is required for Playwright login mode.")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=self.playwright_config.get("headless", True),
                slow_mo=self.playwright_config.get("slow_mo", 0),
            )
            context = browser.new_context()
            page = context.new_page()
            self._perform_login(page, user["username"], user["password"])

            wait_url_contains = self.playwright_config.get("wait_for_url_contains")
            if wait_url_contains:
                page.wait_for_url(f"**{wait_url_contains}**", timeout=self.playwright_config.get("timeout_ms", 30000))

            success_selector = self.playwright_config.get("success_selector")
            if success_selector:
                page.wait_for_selector(success_selector, timeout=self.playwright_config.get("timeout_ms", 30000))

            context.storage_state(path=str(state_path))
            logger.info("Saved Playwright storage state to %s", state_path)
            context.close()
            browser.close()
        return state_path

    def _perform_login(self, page: Page, username: str, password: str) -> None:
        timeout_ms = self.playwright_config.get("timeout_ms", 30000)
        verify_code = self.playwright_config.get("verify_code", "11")
        login_tab_text = self.playwright_config.get("login_tab_text", "账号登录")
        username_label = self.playwright_config.get("username_label", "邮箱/用户名/任意门LDAP账号")
        password_label = self.playwright_config.get("password_label", "密码")
        submit_button_text = self.playwright_config.get("submit_button_text", "登录")

        page.goto(self.playwright_config["login_url"], wait_until="domcontentloaded")
        page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)

        try:
            page.get_by_text(login_tab_text).click(timeout=timeout_ms)
        except PlaywrightTimeoutError:
            logger.info("Login tab text not found, continue with current page state.")

        page.get_by_role("textbox", name=username_label).click(timeout=timeout_ms)
        page.get_by_role("textbox", name=username_label).fill(username)

        page.get_by_role("textbox", name=password_label).click(timeout=timeout_ms)
        page.get_by_role("textbox", name=password_label).fill(password)

        if verify_code:
            code_input_index = self.playwright_config.get("verify_code_input_index", 2)
            page.get_by_role("textbox").nth(code_input_index).click(timeout=timeout_ms)
            page.get_by_role("textbox").nth(code_input_index).fill(verify_code)

        page.get_by_role("button", name=submit_button_text).click(timeout=timeout_ms)
