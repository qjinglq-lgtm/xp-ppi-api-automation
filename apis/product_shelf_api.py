from __future__ import annotations

from typing import Any

from assertions.response_assert import assert_business_code, assert_status_code
from commons.logger import get_logger
from commons.test_report import add_report_detail
from core.client import ApiClient


logger = get_logger(__name__)


class ProductShelfApi:
    """产品货架相关接口封装。

    设计目的：
    - 测试用例应该描述业务行为，而不是关心 HTTP 路径、请求方法这些底层细节。
    - 接口路径、请求方法、入参结构、通用响应校验统一放在这里。
    - 后续如果后端接口路径调整，只需要改这个文件，不需要逐个修改测试用例。
    """

    def __init__(self, api_client: ApiClient, role: str = "default") -> None:
        self.api_client = api_client
        self.role = role

    def query_shelf_statistics(self, config_content_id: str) -> dict[str, Any]:
        """查询配置表的必选货架统计信息。

        参数：
            config_content_id：同一个车型项目版本下任意页签配置表 ID。
                后端会根据 project_number + 主版本 + 子版本，自动找到
                STANDARD / HARDWARE_DIFF / SOFTWARE_DIFF 三个兄弟配置表。

        返回：
            接口响应中的 data 节点，例如：
            {
                "totalRemainingRequired": 67,
                "tabStats": {
                    "STANDARD": {"selectedShelfCount": 0, "remainingRequiredShelfCount": 45},
                    ...
                }
            }
        """
        payload = {"configContentId": config_content_id}
        logger.info("Query shelf statistics payload=%s", payload)
        response = self.api_client.request(
            "POST",
            "/productConfig/shelfStatistics",
            role=self.role,
            json=payload,
        )
        assert_status_code(response, 200)
        body = response.json()
        assert_business_code(body, expected=200)
        add_report_detail(
            "统计接口响应成功",
            expected={"HTTP状态码": 200, "业务code": 200},
            actual={"HTTP状态码": response.status_code, "业务code": body.get("code")},
            note="确认 /productConfig/shelfStatistics 接口本身调用成功。",
        )
        return body["data"]

    def cancel_shelf_selection(
        self,
        *,
        config_content_id: str,
        shelf_code: str,
        sku_code: str,
    ) -> dict[str, Any]:
        """通过真实后端接口取消一个已选用货架。

        这里刻意走真实接口，而不是直接改数据库，是为了覆盖：
        - 入参校验是否正确
        - service 层事务逻辑是否正确
        - product_shelf_sku_config_rel_record 表的软删除逻辑
        - config_row_sku_rel 表的软删除逻辑

        参数：
            config_content_id：货架选用关系所在的具体页签配置表 ID。
            shelf_code：产品货架主编码。
            sku_code：SKU 编码。传入 SKU 可以让取消范围更精确，避免误删同一货架下其他 SKU 的选用关系。
        """
        payload = {
            "configContentId": config_content_id,
            "shelfCode": shelf_code,
            "skuCode": sku_code,
        }
        logger.info("Cancel shelf selection payload=%s", payload)
        response = self.api_client.request(
            "POST",
            "/configContent/shelfChoose/cancel",
            role=self.role,
            json=payload,
        )
        assert_status_code(response, 200)
        body = response.json()
        assert_business_code(body, expected=200)
        add_report_detail(
            "取消选用接口响应成功",
            expected={"HTTP状态码": 200, "业务code": 200},
            actual={"HTTP状态码": response.status_code, "业务code": body.get("code"), "data": body.get("data")},
            note="确认 /configContent/shelfChoose/cancel 已按真实后端接口执行。",
        )
        return body

    def query_shelf_list(
        self,
        *,
        project_number: str,
        config_content_id: str,
        apply_scope: str,
        filter_type: str = "ALL",
        show_only_required: bool | None = None,
    ) -> dict[str, Any]:
        """查询货架选用页左侧货架树。

        这个接口是“货架列表按页签过滤”的核心验证对象：
        - STANDARD 页签实际传 COMMON。
        - HARDWARE_DIFF / SOFTWARE_DIFF 页签直接传同名 applyScope。
        - 返回结果本身是树形结构，所以具体断言会在 assertion 层统一递归解析。
        """
        payload: dict[str, Any] = {
            "projectNumber": project_number,
            "configContentId": config_content_id,
            "filterType": filter_type,
            "applyScope": apply_scope,
        }
        if show_only_required is not None:
            payload["showOnlyRequired"] = show_only_required

        logger.info("Query shelf list payload=%s", payload)
        response = self.api_client.request(
            "POST",
            "/productshelf/choose/getShelfList",
            role=self.role,
            json=payload,
        )
        assert_status_code(response, 200)
        body = response.json()
        assert_business_code(body, expected=200)
        return body["data"]

    def query_shelf_detail_with_config(
        self,
        *,
        config_content_id: str,
        shelf_code: str,
        version: str,
        apply_scope: str | None = None,
    ) -> dict[str, Any]:
        """查询带配置表关联信息的货架详情。

        第一批只读用例主要验证：
        - 接口能返回目标货架基础信息。
        - rowInfo 中包含“已引用款型/配置列关系”这类由配置表关系生成的数据。
        """
        payload: dict[str, Any] = {
            "configContentId": config_content_id,
            "productShelfMainInfoCode": shelf_code,
            "version": version,
        }
        if apply_scope:
            payload["applyScope"] = apply_scope

        logger.info("Query shelf detail with config payload=%s", payload)
        response = self.api_client.request(
            "POST",
            "/productshelf/choose/productShelfDetailQueryWithConfig",
            role=self.role,
            json=payload,
        )
        assert_status_code(response, 200)
        body = response.json()
        assert_business_code(body, expected=200)
        return body["data"]

    def compare_sku_with_config_col(
        self,
        *,
        config_content_id: str,
        rel_data: list[dict[str, str]],
        compare_status: str = "ALL",
        view: str | None = None,
    ) -> dict[str, Any]:
        """对比 SKU 与配置列差异。

        rel_data 来自真实已提交关系，避免为了只读用例硬造复杂 chooseData。
        compare_status 先覆盖 ALL，后续拿到更多稳定样本后再扩展 UPDATE/NEW/CHANGE。
        """
        payload: dict[str, Any] = {
            "configContentId": config_content_id,
            "relData": rel_data,
            "filterValue": {"compareStatus": compare_status},
            "isRuleCheck": False,
        }
        if view:
            payload["view"] = view

        logger.info("Compare sku with config col payload=%s", payload)
        response = self.api_client.request(
            "POST",
            "/productshelf/choose/compareSkuWithConfigCol",
            role=self.role,
            json=payload,
        )
        assert_status_code(response, 200)
        body = response.json()
        assert_business_code(body, expected=200)
        return body["data"]

    def query_choose_record(self, *, config_content_id: str, apply_scope: str) -> dict[str, Any]:
        """查询提交后的货架选用信息。

        该接口的数据源应为已提交关系，不应该把待提交暂存数据混进来。
        第一批先做只读结构与基础数据断言，写入暂存隔离用例放到第二批。
        """
        return self._post_config_content_query(
            path="/configContent/chooseRecord",
            payload={"configContentId": config_content_id, "applyScope": apply_scope},
            log_name="Query choose record",
        )

    def query_rule_check_by_scope(self, *, config_content_id: str, apply_scope: str) -> dict[str, Any]:
        """查询规则检查结果。"""
        return self._post_config_content_query(
            path="/configContent/ruleCheckByScope",
            payload={"configContentId": config_content_id, "applyScope": apply_scope},
            log_name="Query rule check by scope",
        )

    def query_config_statistics(self, *, config_content_id: str, dimension: str) -> dict[str, Any]:
        """查询应用率/破坏率统计。"""
        return self._post_config_content_query(
            path="/configContent/statistics",
            payload={"configContentId": config_content_id, "dimension": dimension},
            log_name="Query config statistics",
        )

    def query_pre_release_check(self, *, config_content_id: str) -> dict[str, Any]:
        """查询发布前二次确认检查结果。"""
        return self._post_config_content_query(
            path="/configContent/preReleaseCheck",
            payload={"configContentId": config_content_id},
            log_name="Query pre release check",
        )

    def query_analysis_detail_rate(self, *, shelf_code: str, version: str | None = None) -> dict[str, Any]:
        """查询货架详情符合率分析。"""
        params = {"shelfCode": shelf_code}
        if version:
            params["version"] = version
        return self._get_business_data(
            path="/productShelf/analysis/detailRate",
            params=params,
            log_name="Query analysis detail rate",
        )

    def query_analysis_overview(
        self,
        *,
        shelf_code: str,
        sku_code: str,
        row_code: str | None = None,
        version: str | None = None,
    ) -> dict[str, Any]:
        """查询 SKU 整体符合性分析。"""
        params = {"shelfCode": shelf_code, "colCode": sku_code}
        if row_code:
            params["rowCode"] = row_code
        if version:
            params["version"] = version
        return self._get_business_data(
            path="/productShelf/analysis/overview",
            params=params,
            log_name="Query analysis overview",
        )

    def query_analysis_data_compare(
        self,
        *,
        shelf_code: str,
        project_number: str,
        sku_code: str | None = None,
        row_code: str | None = None,
        version: str | None = None,
    ) -> dict[str, Any]:
        """查询单车型数据对比。"""
        params = {"shelfCode": shelf_code, "projectNumber": project_number}
        if sku_code:
            params["colCode"] = sku_code
        if row_code:
            params["rowCode"] = row_code
        if version:
            params["version"] = version
        return self._get_business_data(
            path="/productShelf/analysis/dataCompare",
            params=params,
            log_name="Query analysis data compare",
        )

    def _post_config_content_query(
        self,
        *,
        path: str,
        payload: dict[str, Any],
        log_name: str,
    ) -> dict[str, Any]:
        """配置表相关只读 POST 接口的通用调用模板。"""
        logger.info("%s payload=%s", log_name, payload)
        response = self.api_client.request("POST", path, role=self.role, json=payload)
        assert_status_code(response, 200)
        body = response.json()
        assert_business_code(body, expected=200)
        return body["data"]

    def _get_business_data(
        self,
        *,
        path: str,
        params: dict[str, Any],
        log_name: str,
    ) -> dict[str, Any]:
        """只读 GET 接口的通用调用模板。"""
        logger.info("%s params=%s", log_name, params)
        response = self.api_client.request("GET", path, role=self.role, params=params)
        assert_status_code(response, 200)
        body = response.json()
        assert_business_code(body, expected=200)
        return body["data"]
