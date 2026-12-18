"""API tests on a fresh copy of the seeded database (tmp folder, never data/air.db)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from app import config as C  # noqa: E402

KEY = {"X-API-Key": C.API_KEY}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    import seed

    db_file = tmp_path / "test.db"
    monkeypatch.setattr(C, "DB_PATH", db_file)
    seed.build(db_file, datetime(2026, 12, 1, tzinfo=timezone.utc), days=2, seed=C.SEED)
    from app.main import app

    with TestClient(app) as c:
        yield c


def new_reading(**kw):
    body = {"station_id": 4, "sensor": "pm25", "value": 17.3, "measured_at": "2026-12-08T10:00:00Z"}
    body.update(kw)
    return body


def test_health_counts_seeded_rows(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["readings"] == 5 * 2 * 24 * 3


def test_stations_and_404(client):
    assert len(client.get("/stations").json()) == 5
    assert client.get("/stations", params={"city": "Lənkəran"}).json()[0]["code"] == "LNK-01"
    assert client.get("/stations/999").status_code == 404


def test_pagination_walks_all_rows_once(client):
    seen, offset = [], 0
    while offset is not None:
        page = client.get("/readings", params={"station_id": 1, "sensor": "pm25",
                                               "limit": 7, "offset": offset}).json()
        seen += [it["reading_id"] for it in page["items"]]
        offset = page["next_offset"]
    assert len(seen) == len(set(seen)) == 48


def test_date_filter_is_inclusive(client):
    page = client.get("/readings", params={"sensor": "humidity", "station_id": 2,
                                           "from": "2026-12-02", "to": "2026-12-02"}).json()
    assert page["total"] == 24
    assert all(it["measured_at"].startswith("2026-12-02") for it in page["items"])


def test_bad_query_params_are_422(client):
    assert client.get("/readings", params={"sensor": "co2"}).status_code == 422
    assert client.get("/readings", params={"limit": 0}).status_code == 422
    assert client.get("/readings", params={"order": "random"}).status_code == 422


def test_writes_need_api_key(client):
    assert client.post("/readings", json=new_reading()).status_code == 401
    assert client.post("/readings", json=new_reading(), headers={"X-API-Key": "x"}).status_code == 401


def test_post_then_duplicate_is_409(client):
    r = client.post("/readings", json=new_reading(), headers=KEY)
    assert r.status_code == 201
    assert client.get(f"/readings/{r.json()['reading_id']}").json()["value"] == 17.3
    assert client.post("/readings", json=new_reading(), headers=KEY).status_code == 409


def test_put_is_idempotent(client):
    before = client.get("/health").json()["readings"]
    first = client.put("/readings", json=new_reading(value=20.0), headers=KEY)
    second = client.put("/readings", json=new_reading(value=20.0), headers=KEY)
    third = client.put("/readings", json=new_reading(value=25.0), headers=KEY)
    assert (first.status_code, second.status_code, third.status_code) == (201, 200, 200)
    assert first.json()["reading_id"] == third.json()["reading_id"]
    assert third.json()["value"] == 25.0
    assert client.get("/health").json()["readings"] == before + 1


def test_timezone_is_stored_as_utc(client):
    r = client.post("/readings", json=new_reading(measured_at="2026-12-08T14:00:00+04:00"), headers=KEY)
    assert r.json()["measured_at"] == "2026-12-08T10:00:00Z"


def test_validation_of_body(client):
    assert client.post("/readings", json=new_reading(value=150), headers=KEY).status_code == 201  # pm25 ok
    assert client.post("/readings", json=new_reading(sensor="humidity", value=150),
                       headers=KEY).status_code == 422
    assert client.post("/readings", json=new_reading(station_id=999), headers=KEY).status_code == 404
    assert client.post("/readings", json=new_reading(value="abc"), headers=KEY).status_code == 422


def test_patch_and_delete(client):
    rid = client.get("/readings", params={"sensor": "temperature", "limit": 1}).json()["items"][0]["reading_id"]
    assert client.patch(f"/readings/{rid}", json={"value": 99}, headers=KEY).status_code == 422
    assert client.patch(f"/readings/{rid}", json={"value": 7.5}, headers=KEY).json()["value"] == 7.5
    assert client.delete(f"/readings/{rid}", headers=KEY).status_code == 204
    assert client.get(f"/readings/{rid}").status_code == 404
    assert client.delete(f"/readings/{rid}", headers=KEY).status_code == 404


def test_sql_injection_is_only_a_value(client):
    r = client.get("/stations", params={"city": "x' OR '1'='1"})
    assert r.status_code == 200 and r.json() == []
    assert client.get("/health").json()["readings"] == 5 * 2 * 24 * 3


def test_daily_stats_match_python(client):
    stats = client.get("/stats/daily", params={"station_id": 1, "from": "2026-12-01",
                                               "to": "2026-12-01"}).json()
    assert len(stats) == 1 and stats[0]["n"] == 24
    values = [it["value"] for it in client.get("/readings", params={
        "station_id": 1, "sensor": "pm25", "from": "2026-12-01", "to": "2026-12-01", "limit": 100,
    }).json()["items"]]
    assert stats[0]["avg"] == round(sum(values) / len(values), 2)
    assert stats[0]["max"] == max(values)
    assert stats[0]["hours_over_limit"] == sum(v > C.PM25_LIMIT for v in values)


def test_ranking_is_ordered(client):
    rank = client.get("/stats/ranking").json()
    assert [r["rank"] for r in rank] == [1, 2, 3, 4, 5]
    assert rank[0]["avg"] >= rank[-1]["avg"]
