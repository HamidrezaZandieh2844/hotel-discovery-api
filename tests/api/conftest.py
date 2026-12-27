import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client() -> TestClient:
    """The real application over the real seed data, called in process."""
    return TestClient(app)
