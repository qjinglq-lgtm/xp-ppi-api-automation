from __future__ import annotations

import pytest

from assertions.product_shelf_statistics_assert import (
    assert_shelf_statistics_matches_db,
    calculate_expected_shelf_statistics,
)
from assertions.response_assert import assert_business_code, assert_status_code
from commons.logger import get_logger
from commons.test_report import add_report_detail
from core.client import ApiClient
from core.context import RuntimeContext
from core.db import MySqlClient


logger = get_logger(__name__)


@pytest.mark.db
def test_user_can_view_required_shelf_remaining_total(
    api_client: ApiClient,
    db_client: MySqlClient,
    runtime_context: RuntimeContext,
) -> None:
    fixture = runtime_context.config["fixtures"]["product_shelf_statistics"]
    config_content_id = fixture["config_content_id"]
    payload = {"configContentId": config_content_id}

    logger.info(
        "Query shelf statistics for project=%s version=%s.%s configContentId=%s payload=%s",
        fixture["project_number"],
        fixture["main_version"],
        fixture["sub_version"],
        config_content_id,
        payload,
    )

    response = api_client.request(
        "POST",
        "/productConfig/shelfStatistics",
        role="default",
        json=payload,
    )
    assert_status_code(response, 200)

    body = response.json()
    assert_business_code(body, expected=200)
    add_report_detail(
        "统计接口响应成功",
        expected={"HTTP状态码": 200, "业务code": 200},
        actual={"HTTP状态码": response.status_code, "业务code": body.get("code")},
        note="确认 /productConfig/shelfStatistics 接口可以正常返回。",
    )

    expected = calculate_expected_shelf_statistics(db_client, config_content_id)
    logger.info(
        "Shelf statistics actual=%s expected=%s",
        body["data"],
        expected,
    )
    assert_shelf_statistics_matches_db(body["data"], expected)
    add_report_detail(
        "必选货架剩余总和与数据库一致",
        expected=expected,
        actual=body["data"],
        note="接口返回值应等于按数据库和后端统计规则计算出的结果。",
    )
