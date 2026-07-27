from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

import pytest

from apis.product_shelf_api import ProductShelfApi
from assertions.product_shelf_readonly_assert import (
    assert_analysis_response_not_empty,
    assert_choose_record_structure,
    assert_compare_result_shape,
    assert_pre_release_check_consistent,
    assert_rule_check_counts,
    assert_shelf_detail_contains_reference,
    assert_shelf_list_scope,
    assert_statistics_formula,
    extract_shelf_nodes,
)
from commons.logger import get_logger
from commons.test_report import add_report_detail
from core.client import ApiClient
from core.context import RuntimeContext
from core.db import MySqlClient
from fixtures.product_shelf_test_data import (
    ProductShelfTestDataHelper,
    TAB_APPLY_SCOPES,
)


logger = get_logger(__name__)
T = TypeVar("T")


@pytest.fixture()
def product_shelf_api(api_client: ApiClient) -> ProductShelfApi:
    """产品货架接口封装。

    测试用例只调用这个业务 API 对象，不直接拼 URL，
    这样后续接口路径变更时只需要改 apis/product_shelf_api.py。
    """
    return ProductShelfApi(api_client)


@pytest.fixture()
def product_shelf_data(db_client: MySqlClient) -> ProductShelfTestDataHelper:
    """产品货架测试数据 helper。

    第一批用例全部是只读测试：
    - 不改数据库。
    - 不提交选用关系。
    - 只通过 DB 查询稳定样本和计算预期。
    """
    return ProductShelfTestDataHelper(db_client)


@pytest.fixture()
def base_config_content_id(runtime_context: RuntimeContext) -> str:
    """当前第一批用例使用的稳定海外配置表。

    目前固定使用之前验证过的 P00001594 / 预研 / 0.1，
    配置来自 configs/config.test.yaml 的 fixtures.product_shelf_statistics。
    """
    return runtime_context.config["fixtures"]["product_shelf_statistics"]["config_content_id"]


@pytest.mark.db
@pytest.mark.parametrize("tab,expected_scope", list(TAB_APPLY_SCOPES.items()))
def test_shelf_list_should_filter_by_apply_scope(
    product_shelf_api: ProductShelfApi,
    product_shelf_data: ProductShelfTestDataHelper,
    base_config_content_id: str,
    tab: str,
    expected_scope: str,
) -> None:
    """第一批用例：三页签货架列表分别按 applyScope 过滤。

    前置条件：
    - 测试库存在海外配置表三页签。
    - 当前账号对 P00001594 有查看货架列表权限。

    入参构造：
    - projectNumber 从配置表 DB 反查。
    - configContentId 使用对应页签的配置表 ID。
    - applyScope 使用页签到后端字段的映射。

    断言：
    - 接口返回的树形结构中能提取到货架节点。
    - 每个货架节点回查 DB 后，apply_scope 都等于当前页签期望值。
    """
    tab_contents = product_shelf_data.get_sibling_tab_contents(base_config_content_id)
    tab_content = tab_contents[tab]

    data = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_shelf_list(
            project_number=tab_content["project_number"],
            config_content_id=tab_content["id"],
            apply_scope=expected_scope,
        ),
        scene=f"{tab} 页签货架列表",
    )
    shelf_nodes = extract_shelf_nodes(data)
    scope_by_shelf_version = product_shelf_data.query_scope_for_shelf_versions(
        [(node.get("code"), node.get("version")) for node in shelf_nodes]
    )

    logger.info("Assert shelf list scope tab=%s expectedScope=%s shelfCount=%s", tab, expected_scope, len(shelf_nodes))
    assert_shelf_list_scope(
        tab=tab,
        expected_scope=expected_scope,
        tree_data=data,
        scope_by_shelf_version=scope_by_shelf_version,
    )


@pytest.mark.db
def test_shelf_detail_should_show_referenced_config_relation(
    product_shelf_api: ProductShelfApi,
    product_shelf_data: ProductShelfTestDataHelper,
    base_config_content_id: str,
) -> None:
    """第一批用例：货架详情展示已引用配置关系。

    前置数据从已提交关系表 product_shelf_sku_config_rel_record 自动找，
    这样能保证传入的 shelfCode/version/configContentId 是真实关联组合。
    """
    sample = product_shelf_data.find_submitted_relation_sample(base_config_content_id=base_config_content_id)
    if not sample:
        pytest.skip("测试库中没有已提交的货架选用关系，跳过货架详情已引用断言。")

    detail = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_shelf_detail_with_config(
            config_content_id=sample["config_content_id"],
            shelf_code=sample["product_shelf_code"],
            version=sample["product_shelf_version"],
            apply_scope=sample["apply_scope"],
        ),
        scene="货架详情已引用关系",
    )

    assert_shelf_detail_contains_reference(detail, sample)


@pytest.mark.db
def test_sku_compare_should_return_table_shape_for_submitted_relation(
    product_shelf_api: ProductShelfApi,
    product_shelf_data: ProductShelfTestDataHelper,
    base_config_content_id: str,
) -> None:
    """第一批用例：SKU 与配置列对比接口返回可用表格结构。

    这里先用一个真实已提交关系构造 relData：
    - skuCode 来自关系表。
    - colId 来自关系表。
    - compareStatus 使用 ALL。
    """
    sample = product_shelf_data.find_submitted_relation_sample(base_config_content_id=base_config_content_id)
    if not sample:
        pytest.skip("测试库中没有已提交的货架选用关系，跳过 SKU 对比断言。")

    compare_result = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.compare_sku_with_config_col(
            config_content_id=sample["config_content_id"],
            rel_data=[{"skuCode": sample["sku_code"], "colId": sample["config_col_id"]}],
            compare_status="ALL",
        ),
        scene="SKU 与配置列对比",
    )

    assert_compare_result_shape(compare_result)


@pytest.mark.db
@pytest.mark.parametrize("tab,expected_scope", list(TAB_APPLY_SCOPES.items()))
def test_choose_record_should_return_submitted_record_view(
    product_shelf_api: ProductShelfApi,
    product_shelf_data: ProductShelfTestDataHelper,
    base_config_content_id: str,
    tab: str,
    expected_scope: str,
) -> None:
    """第一批用例：提交后查看接口返回当前页签的已提交选用视图。"""
    tab_contents = product_shelf_data.get_sibling_tab_contents(base_config_content_id)
    config_content_id = tab_contents[tab]["id"]
    active_rel_count = product_shelf_data.count_active_rel_records(config_content_id)

    data = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_choose_record(
            config_content_id=config_content_id,
            apply_scope=expected_scope,
        ),
        scene=f"{tab} 提交后查看",
    )

    assert_choose_record_structure(data, apply_scope=expected_scope, active_rel_count=active_rel_count)


@pytest.mark.db
def test_rule_check_should_return_three_rule_count_fields(
    product_shelf_api: ProductShelfApi,
    base_config_content_id: str,
) -> None:
    """第一批用例：提交后规则检查包含三类规则统计字段。"""
    data = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_rule_check_by_scope(
            config_content_id=base_config_content_id,
            apply_scope="STANDARD",
        ),
        scene="规则检查",
    )

    assert_rule_check_counts(data)


@pytest.mark.db
@pytest.mark.parametrize("dimension", ["STANDARD", "DIFF"])
def test_config_statistics_should_match_returned_formula(
    product_shelf_api: ProductShelfApi,
    base_config_content_id: str,
    dimension: str,
) -> None:
    """第一批用例：应用率/破坏率统计字段满足公式。

    这里不是重新实现完整后端统计逻辑，而是验证接口返回的分子、分母、百分比自洽：
    - 应用率 = applyNumeratorCellCount / totalCellCount * 100。
    - 破坏率 = modifiedCellCount / shelfDefinedCellCount * 100。
    """
    data = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_config_statistics(
            config_content_id=base_config_content_id,
            dimension=dimension,
        ),
        scene=f"{dimension} 应用率/破坏率",
    )

    assert_statistics_formula(data, dimension=dimension)


@pytest.mark.db
def test_pre_release_check_should_be_consistent_with_blocking_items(
    product_shelf_api: ProductShelfApi,
    base_config_content_id: str,
) -> None:
    """第一批用例：发布前二次确认返回结果与阻断条件一致。"""
    data = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_pre_release_check(config_content_id=base_config_content_id),
        scene="发布前二次确认",
    )

    assert_pre_release_check_consistent(data)


@pytest.mark.db
def test_analysis_readonly_endpoints_should_return_data(
    product_shelf_api: ProductShelfApi,
    product_shelf_data: ProductShelfTestDataHelper,
    base_config_content_id: str,
) -> None:
    """第一批用例：符合性分析三个只读入口可以返回数据。

    这条用例串联了一个 DB 样本：
    - DB 找到已提交关系，输出 shelfCode、skuCode、projectNumber。
    - detailRate 用 shelfCode/version 查询货架整体符合率。
    - overview 用 shelfCode + skuCode 查询 SKU 维度分析。
    - dataCompare 用 shelfCode + projectNumber + skuCode 查询单车型对比。
    """
    sample = product_shelf_data.find_analysis_sample(base_config_content_id)
    if not sample:
        pytest.skip("测试库中没有符合性分析可用的已提交关系样本。")

    add_report_detail(
        "符合性分析样本准备完成",
        expected={"需要真实已提交关系": True},
        actual=sample,
        note="样本来自 product_shelf_sku_config_rel_record，不手工硬编码货架和 SKU。",
    )

    detail_rate = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_analysis_detail_rate(
            shelf_code=sample["shelf_code"],
            version=sample["version"],
        ),
        scene="符合性分析 detailRate",
    )
    assert_analysis_response_not_empty("detailRate", detail_rate)

    overview = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_analysis_overview(
            shelf_code=sample["shelf_code"],
            sku_code=sample["sku_code"],
            version=sample["version"],
        ),
        scene="符合性分析 overview",
    )
    assert_analysis_response_not_empty("overview", overview)

    data_compare = _call_or_skip_unmet_precondition(
        lambda: product_shelf_api.query_analysis_data_compare(
            shelf_code=sample["shelf_code"],
            project_number=sample["project_number"],
            sku_code=sample["sku_code"],
            version=sample["version"],
        ),
        scene="符合性分析 dataCompare",
    )
    assert_analysis_response_not_empty("dataCompare", data_compare)


def _call_or_skip_unmet_precondition(action: Callable[[], T], *, scene: str) -> T:
    """调用接口，只把“无法执行用例的环境前置条件缺失”转成 skip。

    自动化预期必须来自需求文档、概要设计和测试用例，而不是来自当前后端代码实现。
    因此：
    - 当前账号缺项目负责人/页面按钮权限时，用例无法进入业务校验阶段，记为 skip。
    - 接口 9999、SQL 异常、返回结构不正确等后端问题，必须继续失败，不能记为“预期失败”。
    - 这样报告能真实表达：需求预期应成功，但实际接口没有满足。
    """
    try:
        return action()
    except AssertionError as exc:
        message = str(exc)
        short_message = _short_error(message)
        if "8886" in message or "需求负责人" in message:
            add_report_detail(
                f"{scene} 因账号不是车型项目需求负责人跳过",
                expected={"账号具备车型项目需求负责人权限": True},
                actual={"接口返回": short_message},
                note="该接口后端强校验项目负责人权限，需要为 TEST 准备项目权限或换用专用项目。",
            )
            pytest.skip(f"{scene} 需要车型项目需求负责人权限。")
        if "9997" in message or "无操作权限" in message:
            add_report_detail(
                f"{scene} 因账号缺少页面/按钮权限跳过",
                expected={"账号具备对应功能权限": True},
                actual={"接口返回": short_message},
                note="符合性分析等接口有独立权限点，需要给 TEST 配置角色后再执行。",
            )
            pytest.skip(f"{scene} 需要对应功能权限。")
        if "config_col_id IN ()" in message:
            add_report_detail(
                f"{scene} 命中后端空列集合 SQL 缺陷",
                expected={"接口可处理空列集合": True},
                actual={"接口返回": short_message},
                note="需求预期是接口正常返回空结果或有效结果；当前后端拼出 IN () 属于接口缺陷，本用例必须失败。",
            )
        raise


def _short_error(message: str, max_length: int = 500) -> str:
    """压缩接口错误，避免中文报告被超长 Java 堆栈刷屏。"""
    message = message.replace("\n", " ")
    if len(message) <= max_length:
        return message
    return message[:max_length] + "..."
