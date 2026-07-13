from __future__ import annotations

import pytest

from assertions.db_assert import assert_response_list_matches_db_count
from assertions.response_assert import assert_status_code
from core.client import ApiClient
from core.db import MySqlClient


@pytest.mark.db
def test_config_group_query_count_matches_db(api_client: ApiClient, db_client: MySqlClient) -> None:
    project_number = "P00001017"

    response = api_client.request(
        "POST",
        "/configGroupInfo/query",
        role="default",
        json={"projectNumber": project_number},
    )
    assert_status_code(response, 200)

    db_record = db_client.fetch_one(
        """
        SELECT COUNT(*) AS group_count
        FROM config_group_info
        WHERE project_number = %s
          AND is_deleted = 0
        """,
        (project_number,),
    )

    assert db_record is not None
    assert_response_list_matches_db_count(response.json(), db_record["group_count"])
