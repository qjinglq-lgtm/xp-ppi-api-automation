from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from commons.test_report import add_report_detail


def extract_shelf_nodes(tree_data: dict[str, Any]) -> list[dict[str, Any]]:
    """从货架树响应中递归提取 type=shelf 的节点。

    getShelfList 返回结构是：体验分类 -> 大类 -> 中类 -> 货架 -> SKU。
    API 自动化不关心页面如何展开树，只关心当前页签返回了哪些货架，
    所以这里把树压平成货架节点列表，方便后续做 DB 反查断言。
    """
    shelf_nodes: list[dict[str, Any]] = []
    for group in tree_data.get("treeList") or []:
        _collect_shelf_nodes(group.get("children") or [], shelf_nodes)
    return shelf_nodes


def assert_shelf_list_scope(
    *,
    tab: str,
    expected_scope: str,
    tree_data: dict[str, Any],
    scope_by_shelf_version: dict[str, str],
) -> None:
    """断言货架列表只返回当前页签对应 applyScope 的货架。"""
    shelf_nodes = extract_shelf_nodes(tree_data)
    assert shelf_nodes, f"{tab} shelf list should not be empty"

    actual_scopes: dict[str, str] = {}
    for node in shelf_nodes:
        shelf_code = node.get("code")
        version = node.get("version")
        key = f"{shelf_code}::{version}"
        actual_scope = scope_by_shelf_version.get(key)
        assert actual_scope is not None, f"Shelf scope not found in DB: {key}"
        actual_scopes[key] = actual_scope
        assert actual_scope == expected_scope, (
            f"{tab} should only return applyScope={expected_scope}, "
            f"but shelf={key} applyScope={actual_scope}"
        )

    add_report_detail(
        f"{tab} 页签货架列表按 applyScope 过滤正确",
        expected={"applyScope": expected_scope, "返回货架均属于当前页签": True},
        actual={"货架数量": len(shelf_nodes), "实际applyScope集合": sorted(set(actual_scopes.values()))},
        note="递归解析接口返回的树形货架节点，再回查 product_shelf_main_info.apply_scope 做断言。",
    )


def assert_shelf_detail_contains_reference(detail: dict[str, Any], sample: dict[str, Any]) -> None:
    """断言货架详情返回基础信息，并包含配置表关联行。"""
    assert detail.get("code") == sample["product_shelf_code"]
    assert detail.get("version") == sample["product_shelf_version"]

    row_info = detail.get("rowInfo") or []
    referenced_rows = [row for row in row_info if row.get("flag") == -1]
    assert referenced_rows, "Shelf detail should include referenced style/config relation row with flag=-1"

    add_report_detail(
        "货架详情包含已引用配置关系",
        expected={
            "货架编码": sample["product_shelf_code"],
            "货架版本": sample["product_shelf_version"],
            "存在flag=-1关联行": True,
        },
        actual={
            "货架编码": detail.get("code"),
            "货架版本": detail.get("version"),
            "关联行数量": len(referenced_rows),
            "rowInfo总行数": len(row_info),
        },
        note="flag=-1 是后端用于表示 SKU 与配置列关联关系的特殊行。",
    )


def assert_compare_result_shape(compare_result: dict[str, Any]) -> None:
    """断言 SKU 与配置列对比接口返回可用的表格结构。"""
    col_header = compare_result.get("colHeader")
    row_header = compare_result.get("rowHeader")
    assert isinstance(col_header, list), "colHeader should be a list"
    assert isinstance(row_header, list), "rowHeader should be a list"
    assert compare_result.get("addRowCount") is not None
    assert compare_result.get("updateCellCount") is not None
    assert compare_result.get("deleteRowCount") is not None

    add_report_detail(
        "SKU 与配置列对比接口返回结构正确",
        expected={"包含列头": True, "包含行数据": True, "包含三类统计字段": True},
        actual={
            "列头数量": len(col_header),
            "行数量": len(row_header),
            "新增行数": compare_result.get("addRowCount"),
            "修改单元格数": compare_result.get("updateCellCount"),
            "删除行数": compare_result.get("deleteRowCount"),
        },
        note="第一批先验证接口结构和统计字段存在，复杂差异状态筛选留到有稳定 payload 后扩展。",
    )


def assert_choose_record_structure(data: dict[str, Any], *, apply_scope: str, active_rel_count: int) -> None:
    """断言提交后查看接口返回当前页签结构。"""
    assert data.get("applyScope") == apply_scope
    assert isinstance(data.get("cols"), list)
    assert isinstance(data.get("rows"), list)
    assert isinstance(data.get("cells"), list)

    if active_rel_count > 0:
        assert data["cols"], "Choose record should contain cols when active rel records exist"

    add_report_detail(
        f"{apply_scope} 提交后查看接口结构正确",
        expected={"applyScope": apply_scope, "cols/rows/cells均为列表": True},
        actual={
            "applyScope": data.get("applyScope"),
            "配置列数量": len(data.get("cols") or []),
            "配置项行数量": len(data.get("rows") or []),
            "单元格数量": len(data.get("cells") or []),
            "DB已提交关系数": active_rel_count,
        },
        note="该接口用于查看已提交选用信息；暂存数据隔离会在第二批写入用例中单独覆盖。",
    )


def assert_rule_check_counts(data: dict[str, Any]) -> None:
    """断言规则检查三类计数字段与编码明细字段自洽。"""
    count_fields = [
        "loadAdviceViolationCount",
        "configModifiedCount",
        "requiredNotSelectedCount",
    ]
    for field in count_fields:
        assert isinstance(data.get(field), int), f"{field} should be int"
        assert data[field] >= 0, f"{field} should not be negative"

    detail_fields = [
        "loadAdviceViolationShelfCodes",
        "configModifiedShelfCodes",
        "requiredNotSelectedShelfCodes",
        "totalViolationShelfCodes",
    ]
    for field in detail_fields:
        value = data.get(field)
        assert value is None or isinstance(value, dict), f"{field} should be dict or null"

    add_report_detail(
        "规则检查返回三类统计字段且结构自洽",
        expected={"三类计数字段非负": True, "明细字段为字典或空": True},
        actual={field: data.get(field) for field in count_fields},
        note="提交后规则检查应覆盖：搭载建议不符、配置被修改、必选未选三类问题。",
    )


def assert_statistics_formula(data: dict[str, Any], *, dimension: str) -> None:
    """断言应用率/破坏率满足后端返回的分子分母公式。"""
    assert data.get("dimension") == dimension
    total_cell_count = int(data.get("totalCellCount") or 0)
    apply_numerator = int(data.get("applyNumeratorCellCount") or 0)
    shelf_defined_count = int(data.get("shelfDefinedCellCount") or 0)
    modified_count = int(data.get("modifiedCellCount") or 0)

    expected_apply_rate = _percent(apply_numerator, total_cell_count)
    expected_destroy_rate = _percent(modified_count, shelf_defined_count)
    actual_apply_rate = _decimal(data.get("applyRate"))
    actual_destroy_rate = _decimal(data.get("destroyRate"))

    assert actual_apply_rate == expected_apply_rate
    assert actual_destroy_rate == expected_destroy_rate

    add_report_detail(
        f"{dimension} 应用率/破坏率公式正确",
        expected={"应用率": str(expected_apply_rate), "破坏率": str(expected_destroy_rate)},
        actual={
            "应用率": str(actual_apply_rate),
            "破坏率": str(actual_destroy_rate),
            "总单元格": total_cell_count,
            "货架定义单元格": shelf_defined_count,
            "修改单元格": modified_count,
        },
        note="用接口返回的分子分母反算百分比，验证统计字段之间的自洽性。",
    )


def assert_pre_release_check_consistent(data: dict[str, Any]) -> None:
    """断言发布前二次确认结果和阻断条件自洽。"""
    required_not_selected = data.get("requiredNotSelected") or []
    pending_notifications = data.get("pendingNotifications") or []
    destroy_rate = _decimal(data.get("destroyRate"))
    threshold = _decimal(data.get("destroyRateThreshold"))
    releasable = bool(data.get("releasable"))

    expected_releasable = not required_not_selected and destroy_rate <= threshold
    assert releasable == expected_releasable
    assert isinstance(pending_notifications, list)

    add_report_detail(
        "发布前二次确认结果与阻断条件一致",
        expected={"可发布": expected_releasable},
        actual={
            "可发布": releasable,
            "必选未选数量": len(required_not_selected),
            "未处理通知数量": len(pending_notifications),
            "破坏率": str(destroy_rate),
            "阈值": str(threshold),
        },
        note="当前后端阻断条件主要由必选未选与破坏率阈值决定；通知为软提醒。",
    )


def assert_analysis_response_not_empty(name: str, data: dict[str, Any]) -> None:
    """断言符合性分析接口返回了对象结构。"""
    assert isinstance(data, dict), f"{name} response data should be dict"
    assert data, f"{name} response data should not be empty"
    add_report_detail(
        f"{name} 符合性分析接口返回成功",
        expected={"返回非空对象": True},
        actual={"顶层字段": sorted(data.keys())},
        note="第一批先覆盖符合性分析三类只读入口，详细计算口径可在稳定样本沉淀后继续增强。",
    )


def _collect_shelf_nodes(nodes: list[dict[str, Any]], result: list[dict[str, Any]]) -> None:
    for node in nodes:
        if node.get("type") == "shelf":
            result.append(node)
        _collect_shelf_nodes(node.get("children") or [], result)


def _percent(numerator: int, denominator: int) -> Decimal:
    if denominator <= 0:
        return Decimal("0.00")
    return (Decimal(numerator) * Decimal("100") / Decimal(denominator)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def _decimal(value: Any) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
