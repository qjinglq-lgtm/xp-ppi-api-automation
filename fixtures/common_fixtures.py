from __future__ import annotations

import pytest

from apis.auth_api import AuthApi
from apis.demo_api import DemoApi
from core.client import ApiClient


@pytest.fixture(scope="session")
def auth_api(api_client: ApiClient) -> AuthApi:
    return AuthApi(api_client)


@pytest.fixture(scope="session")
def demo_api(api_client: ApiClient) -> DemoApi:
    return DemoApi(api_client)
