from __future__ import annotations

import pytest

from apis.demo_api import DemoApi
from assertions.response_assert import assert_status_code


@pytest.mark.smoke
def test_get_profile_demo(demo_api: DemoApi) -> None:
    response = demo_api.get_profile()
    assert_status_code(response, 200)
