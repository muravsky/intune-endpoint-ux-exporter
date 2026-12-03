import os

import pytest

os.environ.setdefault("TENANT_ID", "11111111-1111-1111-1111-111111111111")
os.environ.setdefault("CLIENT_ID", "22222222-2222-2222-2222-222222222222")
os.environ.setdefault("CLIENT_SECRET", "test-secret")


@pytest.fixture
def settings():
    from app.config import Settings

    return Settings()