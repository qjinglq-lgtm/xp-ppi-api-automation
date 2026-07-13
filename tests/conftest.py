from __future__ import annotations

from pathlib import Path
import os

import pytest

from commons.constants import DEFAULT_ROLE
from core.client import ApiClient
from core.config import PROJECT_ROOT, load_env_config, load_users_config
from core.context import RuntimeContext
from core.db import MySqlClient
from commons.test_report import (
    build_report_summary,
    finish_report_case,
    render_chinese_report,
    start_report_case,
    write_chinese_report_file,
)
from fixtures.common_fixtures import *  # noqa: F401,F403


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--env", action="store", default="test", help="Target environment, such as dev/test")
    parser.addoption(
        "--enable-write-tests",
        action="store_true",
        default=False,
        help="Run tests marked with @pytest.mark.write. These tests may mutate and restore test data.",
    )


def _is_write_tests_enabled(pytestconfig: pytest.Config, config: dict | None = None) -> bool:
    env_value = os.getenv("PPI_ENABLE_WRITE_TESTS", "").lower()
    enabled_by_env = env_value in {"1", "true", "yes", "y", "on"}
    enabled_by_config = bool((config or {}).get("write_tests", {}).get("enabled", False))
    return bool(pytestconfig.getoption("enable_write_tests") or enabled_by_env or enabled_by_config)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    env = config.getoption("env")
    env_config = load_env_config(env)
    if _is_write_tests_enabled(config, env_config):
        return

    skip_write = pytest.mark.skip(
        reason="Write test is disabled. Use --enable-write-tests or PPI_ENABLE_WRITE_TESTS=true to run it."
    )
    for item in items:
        if "write" in item.keywords:
            item.add_marker(skip_write)


def pytest_runtest_setup(item: pytest.Item) -> None:
    # 每条用例开始前初始化报告上下文，后续业务步骤可以写入“预期/实际”检查点。
    start_report_case()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    outcome = yield
    report = outcome.get_result()

    # call 阶段代表用例主体执行结束，此时把本用例收集到的检查点挂到 pytest report 上。
    # 如果用例在 setup 阶段就跳过或失败，也尽量挂上已有检查点，避免报告缺失。
    should_finish = report.when == "call" or (report.when == "setup" and (report.failed or report.skipped))
    if should_finish:
        report.user_properties.append(("report_details", finish_report_case()))


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter, exitstatus: int, config: pytest.Config) -> None:
    summary = build_report_summary(config, terminalreporter)
    report_text = render_chinese_report(summary)
    report_path = write_chinese_report_file(report_text, PROJECT_ROOT / "reports")

    terminalreporter.section("中文测试报告", sep="=")
    terminalreporter.write_line(report_text)
    terminalreporter.write_line("")
    terminalreporter.write_line(f"中文报告文件：{report_path}")


@pytest.fixture(scope="session")
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture(scope="session")
def runtime_context(pytestconfig: pytest.Config) -> RuntimeContext:
    env = pytestconfig.getoption("env")
    config = load_env_config(env)
    if _is_write_tests_enabled(pytestconfig, config):
        config.setdefault("database", {})["allow_write_queries"] = True
    users = load_users_config()
    context = RuntimeContext(env=env, config=config, users=users)
    if config.get("auth", {}).get("mode") == "cookie_session":
        ApiClient(context).auth.login(DEFAULT_ROLE, force_refresh=True)
    return context


@pytest.fixture(scope="session")
def api_client(runtime_context: RuntimeContext) -> ApiClient:
    return ApiClient(runtime_context)


@pytest.fixture(scope="session")
def auth_token(runtime_context: RuntimeContext) -> str:
    return ApiClient(runtime_context).auth.login("default")


@pytest.fixture(scope="session")
def db_client(runtime_context: RuntimeContext):
    db_config = runtime_context.config.get("database", {})
    if not db_config.get("enabled", False):
        pytest.skip("Database assertion is disabled in current environment config.")
    if not db_config.get("password"):
        pytest.skip("Database password is empty. Set PPI_DB_PASSWORD before running DB assertions.")

    client = MySqlClient(db_config)
    yield client
    client.close()
