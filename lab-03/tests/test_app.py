import sys
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as catshop


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(catshop, "COUNTER_FILE", tmp_path / "visits.txt")
    monkeypatch.setattr(catshop, "DATABASE_URL", None)
    catshop.app.config["TESTING"] = True
    with catshop.app.test_client() as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.data.decode() == "ok\n"


def test_ready_file(client):
    r = client.get("/ready")
    assert r.status_code == 200
    body = r.get_json()
    assert body["ready"] is True
    assert body["store"].startswith("file:")


def test_visits_increment(client):
    assert client.get("/visits").get_json() == {"visits": 1, "store": "file"}
    assert client.get("/visits").get_json() == {"visits": 2, "store": "file"}


def test_ready_db_down(client, monkeypatch):
    monkeypatch.setattr(catshop, "DATABASE_URL", "postgresql://bad:bad@127.0.0.1:1/none")
    r = client.get("/ready")
    assert r.status_code == 503
    assert r.get_json()["ready"] is False


def test_price_mocked(client):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"sku": "MK-II", "price": "1234.56", "currency": "UAH"}
    mock_resp.raise_for_status.return_value = None

    with patch("app.requests.get", return_value=mock_resp) as mock_get:
        r = client.get("/price/MK-II")
        assert r.status_code == 200
        assert r.get_json()["price"] == "1234.56"
        mock_get.assert_called_once()
