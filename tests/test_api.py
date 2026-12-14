"""Integrációs tesztek: végpont + üzleti szabály + valódi SQLite adatbázis együtt."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


def create(client, data):
    response = client.post("/api/requests", json=data)
    assert response.status_code == 201
    return response.json()


def set_status(client, request_id, status):
    return client.patch(f"/api/requests/{request_id}", json={"status": status})


def test_health_reports_version(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "abc1234")
    assert client.get("/health").json() == {"status": "ok", "version": "abc1234"}


def test_index_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Ajánlatkérés-kezelő" in response.text


def test_new_request_is_stored(client, valid):
    created = create(client, valid)
    assert created["status"] == "uj"
    assert client.get("/api/requests").json() == [created]


def test_data_survives_restart(client, valid):
    created = create(client, valid)
    with TestClient(app) as restarted:
        assert restarted.get("/api/requests").json() == [created]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", ""),
        ("name", "   "),
        ("name", "a" * 101),
        ("email", "nem-email"),
        ("email", ""),
        ("description", "rövid"),
        ("description", "a" * 9),
        ("description", "a" * 1001),
    ],
)
def test_invalid_field_is_rejected(client, valid, field, value):
    response = client.post("/api/requests", json=valid | {field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field
    assert client.get("/api/requests").json() == []


@pytest.mark.parametrize("length", [10, 1000])
def test_description_boundaries_are_accepted(client, valid, length):
    create(client, valid | {"description": "a" * length})


def test_full_lifecycle(client, valid):
    request_id = create(client, valid)["id"]
    assert set_status(client, request_id, "folyamatban").json()["status"] == "folyamatban"
    assert set_status(client, request_id, "lezarva").json()["status"] == "lezarva"
    assert client.delete(f"/api/requests/{request_id}").status_code == 204
    assert client.get("/api/requests").json() == []


def test_closed_request_cannot_be_reopened(client, valid):
    request_id = create(client, valid)["id"]
    set_status(client, request_id, "folyamatban")
    set_status(client, request_id, "lezarva")
    assert set_status(client, request_id, "folyamatban").status_code == 409
    assert client.get("/api/requests").json()[0]["status"] == "lezarva"


def test_open_request_cannot_be_deleted(client, valid):
    request_id = create(client, valid)["id"]
    assert client.delete(f"/api/requests/{request_id}").status_code == 409
    assert len(client.get("/api/requests").json()) == 1


def test_list_is_newest_first_and_filterable(client, valid):
    first = create(client, valid)["id"]
    second = create(client, valid)["id"]
    set_status(client, first, "folyamatban")
    assert [r["id"] for r in client.get("/api/requests").json()] == [second, first]
    filtered = client.get("/api/requests", params={"status": "folyamatban"}).json()
    assert [r["id"] for r in filtered] == [first]


def test_unknown_request_returns_404(client):
    assert set_status(client, 999, "folyamatban").status_code == 404
    assert client.delete("/api/requests/999").status_code == 404
