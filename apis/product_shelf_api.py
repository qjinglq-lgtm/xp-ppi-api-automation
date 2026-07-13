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
