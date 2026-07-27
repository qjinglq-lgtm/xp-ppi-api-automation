from __future__ import annotations

import json
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


_current_details: ContextVar[list[dict[str, Any]] | None] = ContextVar("current_test_report_details", default=None)


@dataclass
class ReportSummary:
    """一次 pytest 执行的中文报告数据结构。

    这个类只负责组织报告数据和渲染文本，不关心具体业务。
    具体业务的“预期结果/实际结果”由 add_report_detail() 写入当前用例上下文。
    """

    env: str
    started_at: str
    total: int
    passed: int
    failed: int
    errors: int
    skipped: int
    duration: float
    cases: list[dict[str, Any]] = field(default_factory=list)

    @property
    def executed(self) -> int:
        """实际执行的用例数，不包含跳过用例。"""
        return self.passed + self.failed + self.errors

    @property
    def pass_rate(self) -> float:
        """通过率按“已执行用例”计算，跳过用例不计入分母。"""
        denominator = self.passed + self.failed + self.errors
        if denominator == 0:
            return 0.0
        return self.passed / denominator * 100


def start_report_case() -> None:
    """在每条用例开始前初始化当前用例的报告上下文。"""
    _current_details.set([])


def finish_report_case() -> list[dict[str, Any]]:
    """在每条用例结束后取出当前用例收集到的检查点。"""
    details = _current_details.get()
    _current_details.set(None)
    return details or []


def add_report_detail(
    title: str,
    *,
    expected: Any,
    actual: Any,
    note: str | None = None,
) -> None:
    """记录一个业务检查点，用于最终中文测试报告展示。

    参数：
        title：检查点名称，例如“统计接口返回与数据库一致”。
        expected：预期结果，可以是字符串、数字、字典、列表等。
        actual：实际结果，可以是字符串、数字、字典、列表等。
        note：可选补充说明，用来解释这个检查点为什么重要。

    如果当前没有 pytest 用例上下文，函数会静默返回。
    这样业务工具在调试脚本里被单独调用时，不会因为没有报告上下文而报错。
    """
    details = _current_details.get()
    if details is None:
        return

    details.append(
        {
            "title": title,
            "expected": expected,
            "actual": actual,
            "note": note,
        }
    )


def build_report_summary(config: Any, terminalreporter: Any) -> ReportSummary:
    """从 pytest terminalreporter 中提取执行结果，组装中文报告对象。"""
    stats = terminalreporter.stats
    passed = len(stats.get("passed", []))
    failed_reports = stats.get("failed", [])
    error_reports = stats.get("error", [])
    skipped_reports = stats.get("skipped", [])
    xfailed_reports = stats.get("xfailed", [])
    # 原则：自动化测试没有“预期失败”的业务状态。
    # 如果未来有人误用了 pytest.xfail，中文报告仍按失败统计，避免把产品缺陷包装成通过。
    failed = len([report for report in failed_reports if getattr(report, "when", "") == "call"]) + len(xfailed_reports)
    errors = len(error_reports) + len([report for report in failed_reports if getattr(report, "when", "") != "call"])
    skipped = len(skipped_reports)

    case_reports = _collect_case_reports(stats)
    total = len(case_reports)
    # pytest 的 session 起始时间在不同运行环境中可能使用不同时间基准。
    # 这里直接汇总每条用例 report.duration，更稳定，也更贴近测试报告关注的执行耗时。
    elapsed = sum(float(getattr(report, "duration", 0.0)) for report in case_reports)

    return ReportSummary(
        env=config.getoption("env"),
        started_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        total=total,
        passed=passed,
        failed=failed,
        errors=errors,
        skipped=skipped,
        duration=elapsed,
        cases=[_report_to_case(report) for report in case_reports],
    )


def render_chinese_report(summary: ReportSummary) -> str:
    """把报告对象渲染成常见测试报告风格的 Markdown 文本。

    报告结构参考常见自动化测试报告：
    1. 执行结论和核心指标。
    2. 用例结果总览表。
    3. 每条用例的检查点明细。

    终端可以直接阅读，写入 .md 文件后也可以用 Markdown 预览。
    """
    lines: list[str] = []
    lines.append("# API 自动化测试报告")
    lines.append("")
    lines.append("## 执行概览")
    lines.append("")
    lines.append(f"结论：{_overall_result(summary)}")
    lines.append("")
    lines.append("| 指标 | 结果 |")
    lines.append("| --- | --- |")
    lines.append(f"| 执行环境 | {summary.env} |")
    lines.append(f"| 生成时间 | {summary.started_at} |")
    lines.append(f"| 总用例数 | {summary.total} |")
    lines.append(f"| 已执行用例数 | {summary.executed} |")
    lines.append(f"| 通过 | {summary.passed} |")
    lines.append(f"| 失败 | {summary.failed} |")
    lines.append(f"| 错误 | {summary.errors} |")
    lines.append(f"| 跳过 | {summary.skipped} |")
    lines.append(f"| 通过率 | {summary.pass_rate:.2f}% |")
    lines.append(f"| 总耗时 | {summary.duration:.2f}s |")

    if not summary.cases:
        lines.append("")
        lines.append("## 用例结果总览")
        lines.append("")
        lines.append("本次没有收集到用例明细。")
        return "\n".join(lines)

    lines.append("")
    lines.append("## 用例结果总览")
    lines.append("")
    lines.append("| 序号 | 状态 | 用例 | 耗时 | 检查点数 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for index, case in enumerate(summary.cases, start=1):
        lines.append(
            f"| {index} | {case['status']} | `{_case_short_name(case['nodeid'])}` | "
            f"{case['duration']:.2f}s | {len(case.get('details') or [])} |"
        )

    lines.append("")
    lines.append("## 用例详情")
    for index, case in enumerate(summary.cases, start=1):
        lines.append("")
        lines.append(f"### {index}. `{case['nodeid']}`")
        lines.append("")
        lines.append("| 项目 | 内容 |")
        lines.append("| --- | --- |")
        lines.append(f"| 状态 | {case['status']} |")
        lines.append(f"| 耗时 | {case['duration']:.2f}s |")
        lines.append(f"| 检查点数 | {len(case.get('details') or [])} |")

        if case.get("message"):
            lines.append("")
            lines.append("失败/错误信息：")
            lines.append("")
            lines.append("```text")
            lines.append(case["message"])
            lines.append("```")

        details = case.get("details") or []
        if not details:
            lines.append("")
            lines.append("检查点：未记录预期/实际结果。")
            continue

        lines.append("")
        lines.append("#### 检查点明细")
        for detail_index, detail in enumerate(details, start=1):
            lines.append("")
            lines.append(f"**检查点 {detail_index}：{detail['title']}**")
            lines.append("")
            if detail.get("note"):
                lines.append(f"说明：{detail['note']}")
                lines.append("")
            lines.append("| 对比项 | 内容 |")
            lines.append("| --- | --- |")
            lines.append(f"| 预期结果 | {_format_report_value(detail['expected'])} |")
            lines.append(f"| 实际结果 | {_format_report_value(detail['actual'])} |")

    return "\n".join(lines).rstrip()


def write_chinese_report_file(report_text: str, reports_dir: Path) -> Path:
    """把中文报告写入 reports/latest_chinese_report.md，方便执行后回看。"""
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / "latest_chinese_report.md"
    report_path.write_text(report_text + "\n", encoding="utf-8")
    return report_path


def _collect_case_reports(stats: dict[str, list[Any]]) -> list[Any]:
    """收集每条用例最终应该展示的 report。

    正常通过/失败的用例看 call 阶段 report；
    setup 阶段被跳过或报错的用例没有 call report，因此需要从 skipped/error 中补齐。
    """
    collected: list[Any] = []
    seen: set[str] = set()
    for key in ("passed", "failed", "error", "skipped", "xfailed"):
        for report in stats.get(key, []):
            if getattr(report, "when", "call") not in {"call", "setup"}:
                continue
            if report.nodeid in seen:
                continue
            seen.add(report.nodeid)
            collected.append(report)
    return sorted(collected, key=lambda item: item.nodeid)


def _report_to_case(report: Any) -> dict[str, Any]:
    """把 pytest TestReport 转成更容易渲染的字典。"""
    details = []
    for key, value in getattr(report, "user_properties", []):
        if key == "report_details":
            details = value
            break

    return {
        "nodeid": report.nodeid,
        "status": _status_text(report),
        "duration": getattr(report, "duration", 0.0),
        "message": _failure_message(report),
        "details": details,
    }


def _status_text(report: Any) -> str:
    if hasattr(report, "wasxfail"):
        return "失败"
    if report.passed:
        return "通过"
    if report.skipped:
        return "跳过"
    if report.failed and getattr(report, "when", "") == "call":
        return "失败"
    return "错误"


def _failure_message(report: Any) -> str:
    if not report.failed:
        return ""
    longrepr = getattr(report, "longrepr", "")
    return str(longrepr)


def _normalize_for_report(value: Any) -> str:
    """把任意 Python 对象转成适合报告展示的字符串。"""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, indent=2, default=str)
    except TypeError:
        return str(value)


def _indent_multiline(text: str, prefix: str) -> list[str]:
    return [f"{prefix}{line}" for line in str(text).splitlines()]


def _overall_result(summary: ReportSummary) -> str:
    if summary.failed or summary.errors:
        return "未通过"
    if summary.executed == 0:
        return "未执行"
    return "通过"


def _case_short_name(nodeid: str) -> str:
    """用例总览表中展示短名称，详情中仍展示完整 nodeid。"""
    return nodeid.split("::")[-1]


def _format_report_value(value: Any) -> str:
    """把预期/实际值渲染成一行 Markdown 表格内可读的内容。"""
    if isinstance(value, dict) and _is_statistics_value(value):
        return _format_statistics_value(value)
    if isinstance(value, dict) and _is_delta_value(value):
        return _format_delta_value(value)
    if isinstance(value, dict) and _is_simple_dict(value):
        return _format_simple_dict(value)
    return _format_code_value(value)


def _is_statistics_value(value: dict[str, Any]) -> bool:
    return "totalRemainingRequired" in value and isinstance(value.get("tabStats"), dict)


def _format_statistics_value(value: dict[str, Any]) -> str:
    tab_stats = value.get("tabStats", {})
    parts = [f"总剩余必选货架={value.get('totalRemainingRequired')}"]
    for tab, stat in tab_stats.items():
        parts.append(
            f"{tab}: 已选={stat.get('selectedShelfCount')}, 剩余必选={stat.get('remainingRequiredShelfCount')}"
        )
    return "<br>".join(parts)


def _is_delta_value(value: dict[str, Any]) -> bool:
    return any(str(key).endswith("变化量") for key in value)


def _format_delta_value(value: dict[str, Any]) -> str:
    return "<br>".join(f"{key}={_escape_table_value(item)}" for key, item in value.items())


def _is_simple_dict(value: dict[str, Any]) -> bool:
    return len(value) <= 5 and all(not isinstance(item, (dict, list, tuple, set)) for item in value.values())


def _format_simple_dict(value: dict[str, Any]) -> str:
    return "<br>".join(f"{key}={_escape_table_value(item)}" for key, item in value.items())


def _format_code_value(value: Any) -> str:
    text = _normalize_for_report(value)
    text = text.replace("\n", "<br>")
    return f"`{_escape_table_value(text)}`"


def _escape_table_value(value: Any) -> str:
    return str(value).replace("|", "\\|")
