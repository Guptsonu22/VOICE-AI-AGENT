from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture(scope="function")
def client():
    """FastAPI TestClient with live PostgreSQL & MongoDB reset cleanly before each test."""
    app = create_app()
    with TestClient(app) as test_client:
        resp = test_client.post("/api/reset-demo-data")
        assert resp.status_code == 200
        yield test_client
