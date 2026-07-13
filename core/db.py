from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pymysql
from pymysql.cursors import DictCursor


class MySqlClient:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.connection = pymysql.connect(
            host=config["host"],
            port=int(config.get("port", 3306)),
            user=config["username"],
            password=config["password"],
            database=config["database"],
            charset=config.get("charset", "utf8mb4"),
            autocommit=bool(config.get("autocommit", True)),
            cursorclass=DictCursor,
        )
        self.allow_write_queries = bool(config.get("allow_write_queries", False))

    def fetch_one(self, sql: str, params: Iterable[Any] | dict[str, Any] | None = None) -> dict[str, Any] | None:
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    def fetch_all(self, sql: str, params: Iterable[Any] | dict[str, Any] | None = None) -> list[dict[str, Any]]:
        with self.connection.cursor() as cursor:
            cursor.execute(sql, params)
            return list(cursor.fetchall())

    def execute(self, sql: str, params: Iterable[Any] | dict[str, Any] | None = None) -> int:
        if not self.allow_write_queries and not sql.lstrip().lower().startswith("select"):
            raise PermissionError("Write SQL is disabled. Set database.allow_write_queries=true if cleanup needs it.")
        with self.connection.cursor() as cursor:
            affected_rows = cursor.execute(sql, params)
        return affected_rows

    def close(self) -> None:
        self.connection.close()
