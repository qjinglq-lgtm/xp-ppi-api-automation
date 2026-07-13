from __future__ import annotations

import pytest

from apis.auth_api import AuthApi
from commons.constants import DEFAULT_ROLE


@pytest.mark.auth
@pytest.mark.smoke
def test_default_user_can_login(auth_api: AuthApi) -> None:
    result = auth_api.login(DEFAULT_ROLE)
    assert result.token
