from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from commons.logger import get_logger
from core.db import MySqlClient


logger = get_logger(__name__)

TAB_TO_CONFIG_TYPE = {
    "STANDARD": 1,
    "HARDWARE_DIFF": 3,
    "SOFTWARE_DIFF": 2,
}

TAB_TO_APPLY_SCOPE = {
    "STANDARD": "COMMON",
    "HARDWARE_DIFF": "HARDWARE_DIFF",
    "SOFTWARE_DIFF": "SOFTWARE_DIFF",
}


def calculate_expected_shelf_statistics(db_client: MySqlClient, config_content_id: str) -> dict[str, Any]:
    """Calculate the expected response using the same core rules as ShelfStatisticsService."""
    base_content = db_client.fetch_one(
        """
        SELECT id, project_number, main_version, sub_version
        FROM config_content
        WHERE id = %s
          AND is_deleted = 0
        """,
        (config_content_id,),
    )
    assert base_content is not None, f"Config content not found: {config_content_id}"
    logger.info(
        "Calculate DB expected shelf statistics for project=%s version=%s.%s baseConfigContentId=%s",
        base_content["project_number"],
        base_content["main_version"],
        base_content["sub_version"],
        config_content_id,
    )

    tab_stats: dict[str, dict[str, int]] = {}
    total_remaining_required = 0
    required_shelves_by_tab = _query_latest_published_required_shelves_by_tab(db_client)

    # The backend resolves sibling config_content by project + version + config_type,
    # so any tab's configContentId should produce the same three-tab total.
    for tab, config_type in TAB_TO_CONFIG_TYPE.items():
        tab_content = db_client.fetch_one(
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
        if tab_content is None:
            logger.info("Skip tab=%s because sibling config_content does not exist", tab)
            continue

        stat = _calculate_tab_stat(db_client, tab_content, required_shelves_by_tab[tab])
        tab_stats[tab] = stat
        total_remaining_required += stat["remainingRequiredShelfCount"]

    return {
        "totalRemainingRequired": total_remaining_required,
        "tabStats": tab_stats,
    }


def assert_shelf_statistics_matches_db(response_data: dict[str, Any], expected: dict[str, Any]) -> None:
    logger.info(
        "Assert totalRemainingRequired actual=%s expected=%s",
        response_data["totalRemainingRequired"],
        expected["totalRemainingRequired"],
    )
    assert response_data["totalRemainingRequired"] == expected["totalRemainingRequired"]

    actual_tab_stats = response_data.get("tabStats", {})
    assert set(actual_tab_stats) == set(expected["tabStats"])

    for tab, expected_stat in expected["tabStats"].items():
        actual_stat = actual_tab_stats[tab]
        logger.info("Assert tab=%s actual=%s expected=%s", tab, actual_stat, expected_stat)
        assert actual_stat["selectedShelfCount"] == expected_stat["selectedShelfCount"]
        assert actual_stat["remainingRequiredShelfCount"] == expected_stat["remainingRequiredShelfCount"]


def _calculate_tab_stat(
    db_client: MySqlClient,
    tab_content: dict[str, Any],
    required_shelves: list[dict[str, Any]],
) -> dict[str, int]:
    required_shelf_codes = {shelf["code"] for shelf in required_shelves}
    enabled_col_ids = _get_enabled_col_ids(db_client, tab_content.get("col_list"))
    logger.info(
        "Calculate tab stat configContentId=%s requiredShelves=%s enabledCols=%s",
        tab_content["id"],
        len(required_shelf_codes),
        len(enabled_col_ids),
    )

    if not enabled_col_ids:
        return {
            "selectedShelfCount": 0,
            "remainingRequiredShelfCount": len(required_shelf_codes),
        }

    rel_records = db_client.fetch_all(
        """
        SELECT product_shelf_code, sku_code, config_col_id
        FROM product_shelf_sku_config_rel_record
        WHERE config_content_id = %s
          AND is_deleted = 0
        """,
        (tab_content["id"],),
    )
    logger.info("Found relRecords=%s for configContentId=%s", len(rel_records), tab_content["id"])
    if not rel_records:
        return {
            "selectedShelfCount": 0,
            "remainingRequiredShelfCount": len(required_shelf_codes),
        }

    selected_shelf_codes = {
        record["product_shelf_code"]
        for record in rel_records
        if record.get("product_shelf_code")
    }
    shelf_sku_map = _query_enabled_sku_codes_by_shelf(db_client, selected_shelf_codes)

    selected_shelf_count = sum(
        1
        for shelf_code in selected_shelf_codes
        if _is_shelf_fully_selected(shelf_code, enabled_col_ids, rel_records, shelf_sku_map)
    )

    selected_required_fully_count = sum(
        1
        for shelf_code in selected_shelf_codes & required_shelf_codes
        if _is_shelf_fully_selected(shelf_code, enabled_col_ids, rel_records, shelf_sku_map)
    )
    remaining_required = max(len(required_shelf_codes) - selected_required_fully_count, 0)

    return {
        "selectedShelfCount": selected_shelf_count,
        "remainingRequiredShelfCount": remaining_required,
    }


def _query_latest_published_required_shelves_by_tab(db_client: MySqlClient) -> dict[str, list[dict[str, Any]]]:
    # Keep this SQL aligned with ProductShelfMainInfoMapper.selectLatestPublishedShelves:
    # each shelf code uses the latest published version and excludes currently disabled shelves.
    rows = db_client.fetch_all(
        """
        SELECT t.code, t.apply_scope
        FROM (
            SELECT
                code,
                version,
                version_no,
                is_must_choose,
                apply_scope,
                ROW_NUMBER() OVER (PARTITION BY code ORDER BY version_no DESC, version DESC) AS rn
            FROM product_shelf_main_info
            WHERE is_deleted = 0
              AND status = 2
        ) t
        WHERE t.rn = 1
          AND t.is_must_choose = 'required'
          AND NOT EXISTS (
              SELECT 1
              FROM product_shelf_main_info d
              WHERE d.code = t.code
                AND d.is_deleted = 0
                AND d.is_history = 0
                AND d.status = -1
          )
        """
    )

    shelves_by_tab: dict[str, list[dict[str, Any]]] = {tab: [] for tab in TAB_TO_CONFIG_TYPE}
    for row in rows:
        tab = _normalize_tab(row.get("apply_scope"))
        shelves_by_tab[tab].append(row)
    logger.info(
        "Required shelves by tab: %s",
        {tab: len(rows) for tab, rows in shelves_by_tab.items()},
    )
    return shelves_by_tab


def _get_enabled_col_ids(db_client: MySqlClient, col_list: Any) -> set[str]:
    # ConfigColService.getAllColsByContentId reads IDs from config_content.col_list and keeps status=1 columns.
    col_ids = _parse_json_list(col_list)
    if not col_ids:
        return set()

    placeholders = ",".join(["%s"] * len(col_ids))
    rows = db_client.fetch_all(
        f"""
        SELECT id
        FROM config_col
        WHERE id IN ({placeholders})
          AND status = 1
        """,
        tuple(col_ids),
    )
    return {row["id"] for row in rows}


def _query_enabled_sku_codes_by_shelf(
    db_client: MySqlClient,
    shelf_codes: set[str],
) -> dict[str, set[str]]:
    if not shelf_codes:
        return {}

    placeholders = ",".join(["%s"] * len(shelf_codes))
    rows = db_client.fetch_all(
        f"""
        SELECT product_shelf_main_info_code, code
        FROM product_shelf_detail_info
        WHERE product_shelf_main_info_code IN ({placeholders})
          AND status = 1
          AND is_deleted = 0
        """,
        tuple(shelf_codes),
    )

    result: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        result[row["product_shelf_main_info_code"]].add(row["code"])
    return result


def _is_shelf_fully_selected(
    shelf_code: str,
    enabled_col_ids: set[str],
    rel_records: list[dict[str, Any]],
    shelf_sku_map: dict[str, set[str]],
) -> bool:
    # A shelf is "selected" only when its enabled SKUs cover every enabled config column.
    enabled_sku_codes = shelf_sku_map.get(shelf_code, set())
    if not enabled_sku_codes:
        return False

    associated_col_ids = {
        record["config_col_id"]
        for record in rel_records
        if record["product_shelf_code"] == shelf_code and record["sku_code"] in enabled_sku_codes
    }
    return enabled_col_ids.issubset(associated_col_ids)


def _normalize_tab(apply_scope: str | None) -> str:
    if apply_scope == "HARDWARE_DIFF":
        return "HARDWARE_DIFF"
    if apply_scope == "SOFTWARE_DIFF":
        return "SOFTWARE_DIFF"
    return "STANDARD"


def _parse_json_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            parsed = value
    else:
        parsed = value
    if not isinstance(parsed, list):
        if isinstance(parsed, str):
            return [item for item in parsed.strip('"').split(",") if item]
        return []
    return [str(item) for item in parsed if item]
