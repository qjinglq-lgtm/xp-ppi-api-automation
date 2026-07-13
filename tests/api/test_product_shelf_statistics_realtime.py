from __future__ import annotations

"""产品货架必选数量实时统计场景。

这些用例是写数据用例：会有意修改测试数据，然后在 finally 中恢复。
默认情况下这些用例会被跳过，只有显式传入 --enable-write-tests 才会执行。

覆盖的业务点：
1. 产品货架模块把某个货架改为必选/非必选。
2. 配置表模块完成货架选用，或删除货架选用。
3. /productConfig/shelfStatistics 查询接口应该能实时反映变化。
"""

import pytest

from apis.product_shelf_api import ProductShelfApi
from commons.logger import get_logger
from core.client import ApiClient
from core.context import RuntimeContext
from core.db import MySqlClient
from fixtures.product_shelf_test_data import (
    STANDARD_APPLY_SCOPE,
    STANDARD_CONFIG_TYPE,
    STANDARD_TAB,
    ProductShelfTestDataHelper,
)
from workflows.product_shelf_statistics_workflow import ProductShelfStatisticsWorkflow


logger = get_logger(__name__)


@pytest.mark.db
@pytest.mark.write
def test_required_shelf_add_and_delete_refreshes_statistics(
    api_client: ApiClient,
    db_client: MySqlClient,
    runtime_context: RuntimeContext,
) -> None:
    """验证货架被标记为必选/取消必选后，统计接口会实时刷新。"""
    # 使用当前测试库中相对稳定的一组配置表 fixture：
    # 车型项目 P00001594，版本 0.1，入口是 STANDARD 配置表。
    # 后端统计接口会根据这个入口配置表，一起计算 STANDARD / HARDWARE_DIFF / SOFTWARE_DIFF 三个页签。
    config_content_id = runtime_context.config["fixtures"]["product_shelf_statistics"]["config_content_id"]

    # Workflow：封装可复用的业务验证步骤，例如“调接口 + 查 DB + 断言一致”。
    # TestDataHelper：封装可复用的数据库找数、造数、清理逻辑。
    workflow = ProductShelfStatisticsWorkflow(ProductShelfApi(api_client), db_client)
    test_data = ProductShelfTestDataHelper(db_client)

    # baseline 表示业务操作前的基线值。
    # 后续只断言变化量，不硬编码绝对数字，这样即使共享测试库数据有轻微变化，用例也更稳。
    baseline = workflow.query_and_assert_statistics(config_content_id)

    # 动态挑选一个安全候选货架，而不是在用例里写死某个货架编码。
    # helper 会保证这个货架满足：最新已发布、当前非必选、未禁用、没有活跃选用关系。
    candidate = test_data.find_latest_non_required_shelf(STANDARD_APPLY_SCOPE)
    logger.info("Use shelf as temporary required shelf candidate=%s", candidate)

    try:
        # 模拟产品货架模块“新增必选货架”：
        # 把一个最新已发布、当前非必选的货架临时标记为 required。
        test_data.set_required_flag(candidate, "required")
        after_add = workflow.query_and_assert_statistics(config_content_id)
        workflow.assert_tab_delta(
            baseline,
            after_add,
            tab=STANDARD_TAB,
            total_delta=1,
            selected_delta=0,
            remaining_delta=1,
        )

        # 模拟产品货架模块“删除必选货架”：
        # 恢复原始必选标记后，统计结果应该回到基线。
        test_data.restore_required_flag(candidate)
        after_delete = workflow.query_and_assert_statistics(config_content_id)
        assert after_delete == baseline
    finally:
        # 无论中间断言是否失败，都必须恢复共享测试数据。
        # 这是写数据用例最重要的安全规则。
        test_data.restore_required_flag(candidate)


@pytest.mark.db
@pytest.mark.write
def test_select_and_cancel_required_shelf_refreshes_statistics(
    api_client: ApiClient,
    db_client: MySqlClient,
    runtime_context: RuntimeContext,
) -> None:
    """验证配置表完成选用/删除选用后，统计接口会实时刷新。"""
    # fixture 同时提供：
    # 1. 统计接口查询入口 config_content_id。
    # 2. 临时创建选用关系时需要用到的 project_number。
    fixture = runtime_context.config["fixtures"]["product_shelf_statistics"]
    config_content_id = fixture["config_content_id"]
    project_number = fixture["project_number"]

    # 删除选用这一步要走真实后端接口，因为它本身就是本用例要覆盖的业务行为。
    product_shelf_api = ProductShelfApi(api_client)
    workflow = ProductShelfStatisticsWorkflow(product_shelf_api, db_client)
    test_data = ProductShelfTestDataHelper(db_client)

    # 根据入口 config_content_id 找到 STANDARD 页签对应的真实配置表 ID。
    # 货架选用关系表是按具体页签 config_content_id 存储数据的。
    tab_content = test_data.get_tab_content(config_content_id, STANDARD_CONFIG_TYPE)

    # 后端统计逻辑认为：
    # 只有某个货架 SKU 覆盖了当前页签下所有启用配置列，才算这个货架“完整选用”。
    enabled_col_ids = test_data.get_enabled_col_ids(tab_content["id"], tab_content["col_list"])

    # 找一个当前尚未选用的必选货架。
    # 这样测试创建完整选用关系后，remainingRequiredShelfCount 应该稳定减少 1。
    candidate = test_data.find_required_shelf_without_active_selection(
        config_content_id=tab_content["id"],
        apply_scope=STANDARD_APPLY_SCOPE,
    )
    logger.info(
        "Use shelf as temporary selected shelf candidate=%s enabledColCount=%s",
        candidate,
        len(enabled_col_ids),
    )

    # 用例开始前先做防御性清理。
    # 如果上一次执行被中断，残留了自动化创建的数据，这里会先清掉再计算基线。
    test_data.delete_test_selection_rows(tab_content["id"], candidate["code"], candidate["sku_code"])
    baseline = workflow.query_and_assert_statistics(config_content_id)

    try:
        # 模拟“完成选用”：
        # 为同一个货架 SKU 创建覆盖全部启用列的关系数据，使后端判定该货架已完整选用。
        test_data.insert_complete_selection(
            config_content_id=tab_content["id"],
            project_number=project_number,
            shelf_code=candidate["code"],
            shelf_version=candidate["version"],
            sku_code=candidate["sku_code"],
            enabled_col_ids=enabled_col_ids,
        )
        after_select = workflow.query_and_assert_statistics(config_content_id)
        workflow.assert_tab_delta(
            baseline,
            after_select,
            tab=STANDARD_TAB,
            total_delta=-1,
            selected_delta=1,
            remaining_delta=-1,
        )

        # 删除选用走真实接口，而不是直接改 DB。
        # 这样可以覆盖 controller/service/事务/软删除逻辑。
        product_shelf_api.cancel_shelf_selection(
            config_content_id=tab_content["id"],
            shelf_code=candidate["code"],
            sku_code=candidate["sku_code"],
        )
        after_cancel = workflow.query_and_assert_statistics(config_content_id)
        assert after_cancel == baseline
    finally:
        # 最后只硬删除本自动化账号创建的临时数据。
        # 业务已有数据不会被这个清理逻辑删除。
        test_data.delete_test_selection_rows(tab_content["id"], candidate["code"], candidate["sku_code"])
