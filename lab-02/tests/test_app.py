import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as catshop


@pytest.fixture()
def client(tmp_path, monkeypatch):
    visits_file = tmp_path / "visits.txt"
    monkeypatch.setattr(catshop, "COUNTER_FILE", visits_file)
    monkeypatch.setattr(catshop, "DATABASE_URL", None)
    catshop.app.config["TESTING"] = True
    with catshop.app.test_client() as test_client:
        yield test_client


def test_health_returns_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.data.decode() == "ok\n"


def test_ready_file_store(client):
    res = client.get("/ready")
    assert res.status_code == 200
    data = res.get_json()
    assert data["ready"] is True
    assert data["store"].startswith("file:")


def test_visits_increments_sequentially(client):
    r1 = client.get("/visits")
    assert r1.status_code == 200
    assert r1.get_json() == {"visits": 1, "store": "file"}

    r2 = client.get("/visits")
    assert r2.status_code == 200
    assert r2.get_json() == {"visits": 2, "store": "file"}


def test_ready_fails_when_db_unreachable(client, monkeypatch):
    monkeypatch.setattr(catshop, "DATABASE_URL", "postgresql://invalid:invalid@127.0.0.1:1/none")
    res = client.get("/ready")
    assert res.status_code == 503
    assert res.get_json()["ready"] is False


# BONUS: Stubbed partner test for /price/<sku>
def test_price_stubbed_partner(client):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"sku": "MK-II", "price": "1234.56", "currency": "UAH"}
    mock_resp.raise_for_status.return_value = None

    with patch("app.requests.get", return_value=mock_resp) as mock_get:
        res = client.get("/price/MK-II")
        assert res.status_code == 200
        body = res.get_json()
        assert body["sku"] == "MK-II"
        assert body["price"] == "1234.56"
        assert body["currency"] == "UAH"
        mock_get.assert_called_once()
