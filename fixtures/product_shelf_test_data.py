from __future__ import annotations

import json
from typing import Any

from commons.logger import get_logger
from core.db import MySqlClient


logger = get_logger(__name__)

TEST_USER_ID = "api_auto_test"
TEST_USER_NAME = "api_auto_test"
STANDARD_TAB = "STANDARD"
STANDARD_CONFIG_TYPE = 1
STANDARD_APPLY_SCOPE = "COMMON"

TAB_CONFIG_TYPES = {
    "STANDARD": 1,
    "HARDWARE_DIFF": 3,
    "SOFTWARE_DIFF": 2,
}

TAB_APPLY_SCOPES = {
    "STANDARD": "COMMON",
    "HARDWARE_DIFF": "HARDWARE_DIFF",
    "SOFTWARE_DIFF": "SOFTWARE_DIFF",
}


class ProductShelfTestDataHelper:
    """产品货架场景的数据库测试数据助手。

    写数据用例应该统一使用这个 helper，而不是把 SQL 散落在测试用例文件中。
    这样做的好处是：
    - 测试用例更像业务流程。
    - 找数、造数、清理规则集中维护。
    - 临时数据更容易识别，也更容易安全删除。

    安全约定：
    - 所有临时插入的数据都使用 TEST_USER_ID 作为 create_user_id。
    - 清理逻辑只删除 TEST_USER_ID 创建的数据。
    - 如果必须更新已有业务数据，必须先把原始值保存在 candidate 字典中，并在 finally 中恢复。
    - 写数据用例必须加 @pytest.mark.write，只有显式开启写用例时才允许执行。
    """

    def __init__(self, db_client: MySqlClient) -> None:
        self.db_client = db_client

    def find_latest_non_required_shelf(self, apply_scope: str = STANDARD_APPLY_SCOPE) -> dict[str, Any]:
        """查找一个可以临时改为必选的已发布非必选货架。

        候选数据筛选规则与后端统计逻辑保持一致：
        - status = 2 表示已发布。
        - is_deleted = 0 表示数据未删除。
        - ROW_NUMBER 用于按货架 code 取最新已发布版本。
        - NOT EXISTS 用于排除当前已禁用的货架。

        额外安全规则：
        - 候选货架不能存在任何活跃选用关系。
          如果一个货架已经被选用，再把它改成必选，统计变化可能不是 +1，甚至可能没有变化。

        返回结果中会带上原始审计字段。
        restore_required_flag() 会使用这些字段把共享测试库恢复到执行前状态。
        """
        shelf = self.db_client.fetch_one(
            """
            SELECT t.id, t.code, t.version, t.is_must_choose, t.update_time, t.update_user_id, t.update_user_name
            FROM (
                SELECT
                    id,
                    code,
                    version,
                    version_no,
                    is_must_choose,
                    apply_scope,
                    update_time,
                    update_user_id,
                    update_user_name,
                    ROW_NUMBER() OVER (PARTITION BY code ORDER BY version_no DESC, version DESC) AS rn
                FROM product_shelf_main_info
                WHERE is_deleted = 0
                  AND status = 2
            ) t
            WHERE t.rn = 1
              AND COALESCE(NULLIF(t.is_must_choose, ''), '') <> 'required'
              AND COALESCE(NULLIF(t.apply_scope, ''), 'COMMON') = %s
              AND NOT EXISTS (
                  SELECT 1
                  FROM product_shelf_main_info d
                  WHERE d.code = t.code
                    AND d.is_deleted = 0
                    AND d.is_history = 0
                    AND d.status = -1
              )
              AND NOT EXISTS (
                  SELECT 1
                  FROM product_shelf_sku_config_rel_record r
                  WHERE r.product_shelf_code = t.code
                    AND r.is_deleted = 0
              )
            ORDER BY t.code
            LIMIT 1
            """,
            (apply_scope,),
        )
        assert shelf is not None, f"No non-required published shelf found for applyScope={apply_scope}"
        return shelf

    def set_required_flag(self, shelf: dict[str, Any], is_must_choose: str) -> None:
        """临时修改某个货架的必选标记。

        这个方法用于模拟产品货架模块中“改成必选/改成非必选”的行为。
        这里按 id 只更新一条最新已发布记录，而不是按货架 code 批量更新，
        是为了把数据变更范围控制到最小。
        """
        affected = self.db_client.execute(
            """
            UPDATE product_shelf_main_info
            SET is_must_choose = %s,
                update_user_id = %s,
                update_user_name = %s
            WHERE id = %s
            """,
            (is_must_choose, TEST_USER_ID, TEST_USER_NAME, shelf["id"]),
        )
        assert affected == 1

    def restore_required_flag(self, shelf: dict[str, Any]) -> None:
        """恢复候选货架原始的必选标记和审计字段。"""
        # 恢复所有被测试改动过的字段，避免写用例污染共享测试数据。
        self.db_client.execute(
            """
            UPDATE product_shelf_main_info
            SET is_must_choose = %s,
                update_time = %s,
                update_user_id = %s,
                update_user_name = %s
            WHERE id = %s
            """,
            (
                shelf["is_must_choose"],
                shelf["update_time"],
                shelf["update_user_id"],
                shelf["update_user_name"],
                shelf["id"],
            ),
        )

    def get_tab_content(self, base_config_content_id: str, config_type: int) -> dict[str, Any]:
        """根据车型项目版本和配置表类型，解析兄弟页签配置表。

        统计接口允许传入任意一个兄弟配置表 ID，然后后端会根据：
        project_number + main_version + sub_version + config_type
        找到 STANDARD / HARDWARE_DIFF / SOFTWARE_DIFF 三个页签对应的配置表。

        但是选用关系表中的数据，是按照具体页签 config_content_id 存储的。
        因此写数据用例在插入或取消选用关系前，必须先解析出准确的页签配置表 ID。
        """
        base_content = self.db_client.fetch_one(
            """
            SELECT project_number, main_version, sub_version
            FROM config_content
            WHERE id = %s
              AND is_deleted = 0
            """,
            (base_config_content_id,),
        )
        assert base_content is not None, f"Config content not found: {base_config_content_id}"

        tab_content = self.db_client.fetch_one(
            """
            SELECT id, col_list
            FROM config_content
            WHERE project_number = %s
              AND main_version = %s
              AND sub_version = %s
              AND config_type = %s
              AND is_deleted = 0
            LIMIT 1
            """,
            (
                base_content["project_number"],
                base_content["main_version"],
                base_content["sub_version"],
                config_type,
            ),
        )
        assert tab_content is not None, f"Tab config content not found: configType={config_type}"
        return tab_content

    def get_enabled_col_ids(self, config_content_id: str, col_list: Any) -> list[str]:
        """返回 config_content.col_list 中包含的启用配置列 ID。

        后端统计逻辑使用 ConfigColService.getAllColsByContentId()，其核心规则是：
        - 解析 config_content.col_list。
        - 加载对应的 config_col 记录。
        - 只保留 status = 1 的启用列。

        当前 helper 与后端意图保持一致。
        这里额外过滤 is_deleted = 0，避免临时测试数据覆盖到已删除配置列。
        """
        col_ids = _parse_col_list(col_list)
        assert col_ids, f"No column ids found in config_content.col_list: {config_content_id}"

        placeholders = ",".join(["%s"] * len(col_ids))
        rows = self.db_client.fetch_all(
            f"""
            SELECT id
            FROM config_col
            WHERE id IN ({placeholders})
              AND status = 1
              AND is_deleted = 0
            """,
            tuple(col_ids),
        )
        enabled_col_ids = [row["id"] for row in rows]
        assert enabled_col_ids, f"No enabled columns found for configContentId={config_content_id}"
        return enabled_col_ids

    def find_required_shelf_without_active_selection(
        self,
        *,
        config_content_id: str,
        apply_scope: str = STANDARD_APPLY_SCOPE,
    ) -> dict[str, Any]:
        """查找目标配置表中尚未选用的必选货架。

        为什么需要这个方法：
        - 选用场景需要一个可预测的基线。
        - 如果货架已经被选用，再插入更多关系行，可能不会改变必选剩余数量。
        - 选择“必选货架”是因为完整选用它之后，remainingRequiredShelfCount 应该刚好减少 1。

        查询会关联 product_shelf_detail_info 取一个启用 SKU。
        测试随后会把这个 SKU 关联到所有启用配置列，
        让后端统计逻辑判定该货架已经“完整选用”。
        """
        shelf = self.db_client.fetch_one(
            """
            SELECT s.code, s.version, s.name, d.code AS sku_code
            FROM (
                SELECT
                    code,
                    version,
                    version_no,
                    is_must_choose,
                    apply_scope,
                    name,
                    ROW_NUMBER() OVER (PARTITION BY code ORDER BY version_no DESC, version DESC) AS rn
                FROM product_shelf_main_info
                WHERE is_deleted = 0
                  AND status = 2
            ) s
            JOIN product_shelf_detail_info d
              ON d.product_shelf_main_info_code = s.code
             AND d.status = 1
             AND d.is_deleted = 0
            WHERE s.rn = 1
              AND s.is_must_choose = 'required'
              AND COALESCE(NULLIF(s.apply_scope, ''), 'COMMON') = %s
              AND NOT EXISTS (
                  SELECT 1
                  FROM product_shelf_main_info disabled
                  WHERE disabled.code = s.code
                    AND disabled.is_deleted = 0
                    AND disabled.is_history = 0
                    AND disabled.status = -1
              )
              AND NOT EXISTS (
                  SELECT 1
                  FROM product_shelf_sku_config_rel_record r
                  WHERE r.config_content_id = %s
                    AND r.product_shelf_code = s.code
                    AND r.is_deleted = 0
              )
            ORDER BY s.code, d.code
            LIMIT 1
            """,
            (apply_scope, config_content_id),
        )
        assert shelf is not None, f"No selectable required shelf found for configContentId={config_content_id}"
        return shelf

    def insert_complete_selection(
        self,
        *,
        config_content_id: str,
        project_number: str,
        shelf_code: str,
        shelf_version: str,
        sku_code: str,
        enabled_col_ids: list[str],
    ) -> None:
        """插入足够的临时关系数据，使一个货架被判定为完整选用。

        这里会写入两张关系表，因为真实提交流程也会写这两张表：
        - product_shelf_sku_config_rel_record：统计接口计算会使用这张表。
        - config_row_sku_rel：配置表行与 SKU 的关系功能会使用这张表。

        严格来说，统计服务只依赖 product_shelf_sku_config_rel_record。
        但同时写两张表可以让临时数据更接近真实提交后的状态，
        也能让取消选用接口按真实逻辑同时清理两张表。
        """
        # 后端统计逻辑认为：只有启用 SKU 关系覆盖所有启用配置列，货架才算完整选用。
        for col_id in enabled_col_ids:
            self.db_client.execute(
                """
                INSERT INTO product_shelf_sku_config_rel_record
                    (config_col_id, product_shelf_code, sku_code, config_content_id, project_number,
                     config_data, create_user_id, create_user_name, update_user_id, update_user_name,
                     is_deleted, product_shelf_version, excluded_features)
                VALUES
                    (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0, %s, %s)
                """,
                (
                    col_id,
                    shelf_code,
                    sku_code,
                    config_content_id,
                    project_number,
                    "{}",
                    TEST_USER_ID,
                    TEST_USER_NAME,
                    TEST_USER_ID,
                    TEST_USER_NAME,
                    shelf_version,
                    "[]",
                ),
            )
            self.db_client.execute(
                """
                INSERT INTO config_row_sku_rel
                    (config_content_id, project_number, product_shelf_code, product_shelf_version,
                     sku_code, col_id, config_row_code, sku_data, col_data, create_user_id,
                     create_user_name, update_user_id, update_user_name, is_deleted, operation_type)
                VALUES
                    (%s, %s, %s, %s, %s, %s, '', '', '', %s, %s, %s, %s, 0, 'ADD')
                """,
                (
                    config_content_id,
                    project_number,
                    shelf_code,
                    shelf_version,
                    sku_code,
                    col_id,
                    TEST_USER_ID,
                    TEST_USER_NAME,
                    TEST_USER_ID,
                    TEST_USER_NAME,
                ),
            )

    def delete_test_selection_rows(self, config_content_id: str, shelf_code: str, sku_code: str) -> None:
        """删除当前自动化 helper 创建的临时关系数据。

        取消选用接口本身是软删除，也就是把 is_deleted 设置为 1。
        但为了避免测试库堆积垃圾数据，测试清理阶段会硬删除自动化创建的临时行。
        注意：只删除 create_user_id = TEST_USER_ID 的数据，不会删除共享业务数据。
        """
        # 只硬删除自动化创建的数据，绝不删除共享测试库中的人工/业务数据。
        params = (config_content_id, shelf_code, sku_code, TEST_USER_ID)
        self.db_client.execute(
            """
            DELETE FROM product_shelf_sku_config_rel_record
            WHERE config_content_id = %s
              AND product_shelf_code = %s
              AND sku_code = %s
              AND create_user_id = %s
            """,
            params,
        )
        self.db_client.execute(
            """
            DELETE FROM config_row_sku_rel
            WHERE config_content_id = %s
              AND product_shelf_code = %s
              AND sku_code = %s
              AND create_user_id = %s
            """,
            params,
        )

    def get_sibling_tab_contents(self, base_config_content_id: str) -> dict[str, dict[str, Any]]:
        """解析同一车型项目版本下的三页签配置表。

        第一批只读用例都会从一个稳定的 STANDARD 配置表 ID 出发，
        再按 project_number + main_version + sub_version 找到兄弟页签。
        这样测试入参不会散落多个硬编码 ID，也能保持和后端解析逻辑一致。
        """
        base_content = self.db_client.fetch_one(
            """
            SELECT project_number, main_version, sub_version
            FROM config_content
            WHERE id = %s
              AND is_deleted = 0
            """,
            (base_config_content_id,),
        )
        assert base_content is not None, f"Config content not found: {base_config_content_id}"

        result: dict[str, dict[str, Any]] = {}
        for tab, config_type in TAB_CONFIG_TYPES.items():
            row = self.db_client.fetch_one(
                """
                SELECT id, project_number, main_version, sub_version, config_type, config_content_code, col_list
                FROM config_content
                WHERE project_number = %s
                  AND main_version = %s
                  AND sub_version = %s
                  AND config_type = %s
                  AND is_deleted = 0
                LIMIT 1
                """,
                (
                    base_content["project_number"],
                    base_content["main_version"],
                    base_content["sub_version"],
                    config_type,
                ),
            )
            assert row is not None, f"Sibling tab content not found: tab={tab}"
            result[tab] = row
        return result

    def query_scope_for_shelf_versions(self, shelf_versions: list[tuple[str, str | None]]) -> dict[str, str]:
        """批量查询货架版本对应的 apply_scope。

        货架列表接口返回的是树形节点，只包含 code/version，不直接告诉我们页签。
        因此断言时要回表查询产品货架主表，确认返回的货架确实属于当前页签。
        """
        if not shelf_versions:
            return {}

        conditions = []
        params: list[Any] = []
        for shelf_code, version in shelf_versions:
            if version:
                conditions.append("(code = %s AND version = %s)")
                params.extend([shelf_code, version])
            else:
                conditions.append("(code = %s)")
                params.append(shelf_code)

        rows = self.db_client.fetch_all(
            f"""
            SELECT code, version, COALESCE(NULLIF(apply_scope, ''), 'COMMON') AS apply_scope
            FROM product_shelf_main_info
            WHERE is_deleted = 0
              AND ({' OR '.join(conditions)})
            """,
            tuple(params),
        )
        return {f"{row['code']}::{row['version']}": row["apply_scope"] for row in rows}

    def find_submitted_relation_sample(
        self,
        *,
        base_config_content_id: str,
        apply_scope: str | None = None,
    ) -> dict[str, Any] | None:
        """查找一个真实已提交的货架选用关系样本。

        这个样本用于货架详情、SKU 对比、符合性分析等只读接口。
        如果测试库没有合适样本，用例会跳过，而不是构造不可靠的假数据。
        """
        base_content = self.db_client.fetch_one(
            """
            SELECT project_number, main_version, sub_version
            FROM config_content
            WHERE id = %s
              AND is_deleted = 0
            """,
            (base_config_content_id,),
        )
        assert base_content is not None, f"Config content not found: {base_config_content_id}"

        scope_filter = ""
        params: list[Any] = [
            base_content["project_number"],
            base_content["main_version"],
            base_content["sub_version"],
        ]
        if apply_scope:
            scope_filter = "AND COALESCE(NULLIF(s.apply_scope, ''), 'COMMON') = %s"
            params.append(apply_scope)

        return self.db_client.fetch_one(
            f"""
            SELECT
                r.config_content_id,
                r.config_col_id,
                r.product_shelf_code,
                r.product_shelf_version,
                r.sku_code,
                c.project_number,
                c.config_type,
                s.name AS shelf_name,
                COALESCE(NULLIF(s.apply_scope, ''), 'COMMON') AS apply_scope,
                d.name AS sku_name,
                d.group_code,
                d.country_code
            FROM product_shelf_sku_config_rel_record r
            JOIN config_content c
              ON c.id = r.config_content_id
             AND c.is_deleted = 0
            JOIN product_shelf_main_info s
              ON s.code = r.product_shelf_code
             AND s.version = r.product_shelf_version
             AND s.is_deleted = 0
            LEFT JOIN product_shelf_detail_info d
              ON d.product_shelf_main_info_code = r.product_shelf_code
             AND d.code = r.sku_code
             AND d.is_deleted = 0
            WHERE c.project_number = %s
              AND c.main_version = %s
              AND c.sub_version = %s
              AND r.is_deleted = 0
              {scope_filter}
            ORDER BY c.config_type, r.product_shelf_code, r.sku_code
            LIMIT 1
            """,
            tuple(params),
        )

    def count_active_rel_records(self, config_content_id: str) -> int:
        """统计某个配置表下已提交且未删除的货架选用关系数量。"""
        row = self.db_client.fetch_one(
            """
            SELECT COUNT(*) AS count
            FROM product_shelf_sku_config_rel_record
            WHERE config_content_id = %s
              AND is_deleted = 0
            """,
            (config_content_id,),
        )
        return int((row or {}).get("count") or 0)

    def find_analysis_sample(self, base_config_content_id: str) -> dict[str, Any] | None:
        """查找符合性分析接口可用的样本。

        符合性分析接口需要 shelfCode、SKU code 和 projectNumber。
        这些字段都从已提交关系里取，能确保接口查询的是数据库真实存在的组合。
        """
        sample = self.find_submitted_relation_sample(base_config_content_id=base_config_content_id)
        if not sample:
            return None
        return {
            "project_number": sample["project_number"],
            "shelf_code": sample["product_shelf_code"],
            "version": sample["product_shelf_version"],
            "sku_code": sample["sku_code"],
            "config_content_id": sample["config_content_id"],
        }


def _parse_col_list(value: Any) -> list[str]:
    """解析 config_content.col_list。

    当前测试库中，这个字段可能出现多种形态：
    - 标准 JSON 数组：["col1", "col2"]
    - JSON 字符串包裹的逗号分隔 ID："col1,col2"
    - DB 驱动已经解析过的 Python 数据结构

    这里把解析逻辑写得宽容一些，是为了避免数据库 JSON 形态稍有差异时，
    断言逻辑误以为启用列数量为 0，从而算出错误期望值。
    """
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value if item]
    if not isinstance(value, str):
        return []

    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = value

    if isinstance(parsed, list):
        return [str(item) for item in parsed if item]
    if isinstance(parsed, str):
        return [item for item in parsed.strip('"').split(",") if item]
    return []
