import pytest
from fastapi.testclient import TestClient

from app.main import app

VALID = {
    "name": "Teszt Elek",
    "email": "teszt.elek@example.com",
    "description": "Kazáncserére kérek ajánlatot.",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Minden teszt saját, üres adatbázist kap."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "teszt.db"))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def valid():
    return dict(VALID)
