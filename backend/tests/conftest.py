import os

# The tests delete every table, so they use their own setting and never DATABASE_URL.
os.environ.update(LLM_PROVIDER="stub", DATABASE_URL=os.environ.get("TEST_DATABASE_URL") or "sqlite://")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.session import get_engine  # noqa: E402
from app.database.tables import Base  # noqa: E402
from app.main import app  # noqa: E402

SESSION = "test-session-0000000001"


@pytest.fixture
def client():
    Base.metadata.drop_all(get_engine())
    with TestClient(app, headers={"X-Session-Id": SESSION}) as c:
        yield c
