from __future__ import annotations

from typing import Any

from apis.product_shelf_api import ProductShelfApi
from assertions.product_shelf_statistics_assert import (
    assert_shelf_statistics_matches_db,
    calculate_expected_shelf_statistics,
)
from commons.logger import get_logger
from commons.test_report import add_report_detail
from core.db import MySqlClient


logger = get_logger(__name__)


class ProductShelfStatisticsWorkflow:
    """产品货架统计相关的可复用业务步骤。

    为什么需要 workflow 层：
    - apis 层只负责“怎么调接口”。
    - assertions 层只负责“怎么计算期望值、怎么断言”。
    - tests 层应该尽量像业务流程，而不是堆接口调用和 SQL 细节。

    这个类把每个用例都会重复的步骤沉淀下来：
    1. 调用统计接口。
    2. 查询数据库并计算期望结果。
    3. 对比接口返回和数据库期望。
    4. 输出足够的排查日志。
    """

    def __init__(self, product_shelf_api: ProductShelfApi, db_client: MySqlClient) -> None:
        self.product_shelf_api = product_shelf_api
        self.db_client = db_client

    def query_and_assert_statistics(self, config_content_id: str) -> dict[str, Any]:
        """调用统计接口，并与数据库计算出的期望结果做对比。

        这是产品货架统计用例里最核心的复用步骤。
        用例可以在业务操作前后分别调用它，从而证明：
        查询接口能够实时反映数据库或业务操作产生的变化。
        """
        actual = self.product_shelf_api.query_shelf_statistics(config_content_id)
        expected = calculate_expected_shelf_statistics(self.db_client, config_content_id)
        logger.info("Shelf statistics actual=%s expected=%s", actual, expected)
        assert_shelf_statistics_matches_db(actual, expected)
        add_report_detail(
            "统计接口返回与数据库计算结果一致",
            expected=expected,
            actual=actual,
            note="用数据库按后端核心规则计算期望值，再与接口返回值对比。",
        )
        return actual

    @staticmethod
    def assert_tab_delta(
        before: dict[str, Any],
        after: dict[str, Any],
        *,
        tab: str,
        total_delta: int,
        selected_delta: int,
        remaining_delta: int,
    ) -> None:
        """断言某个页签的统计值变化量符合预期。

        示例：
        - 把一个 STANDARD 货架临时改成必选：
          totalRemainingRequired +1，STANDARD remainingRequiredShelfCount +1
        - 完整选用一个 STANDARD 必选货架：
          totalRemainingRequired -1，STANDARD selectedShelfCount +1，
          STANDARD remainingRequiredShelfCount -1

        把变化量断言放在 workflow 中，可以让测试用例更短，
        也避免每个场景文件里都散落一堆手写加减法。
        """
        before_tab = before["tabStats"][tab]
        after_tab = after["tabStats"][tab]
        logger.info("Assert delta tab=%s before=%s after=%s", tab, before_tab, after_tab)
        assert after["totalRemainingRequired"] == before["totalRemainingRequired"] + total_delta
        assert after_tab["selectedShelfCount"] == before_tab["selectedShelfCount"] + selected_delta
        assert after_tab["remainingRequiredShelfCount"] == before_tab["remainingRequiredShelfCount"] + remaining_delta
        add_report_detail(
            f"{tab} 页签统计变化量符合预期",
            expected={
                "totalRemainingRequired变化量": total_delta,
                "selectedShelfCount变化量": selected_delta,
                "remainingRequiredShelfCount变化量": remaining_delta,
            },
            actual={
                "totalRemainingRequired变化量": after["totalRemainingRequired"] - before["totalRemainingRequired"],
                "selectedShelfCount变化量": after_tab["selectedShelfCount"] - before_tab["selectedShelfCount"],
                "remainingRequiredShelfCount变化量": (
                    after_tab["remainingRequiredShelfCount"] - before_tab["remainingRequiredShelfCount"]
                ),
            },
            note="用操作前后的统计差值验证实时刷新，而不是依赖固定绝对值。",
        )
