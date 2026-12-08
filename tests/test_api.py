import pytest
pytest.importorskip("fastapi"); pytest.importorskip("httpx")
import importlib

KEY = "k" * 32


@pytest.fixture()
def client(built, monkeypatch):
    monkeypatch.setenv("TIDEMARK_API_KEY", KEY); monkeypatch.setenv("TIDEMARK_ENV", "production")
    monkeypatch.setenv("TIDEMARK_RATE_LIMIT_PER_MIN", "50")
    from api import main
    importlib.reload(main)
    from fastapi.testclient import TestClient
    return TestClient(main.app)


H = {"X-API-Key": KEY}


def test_health_is_open(client):
    assert client.get("/health").json()["status"] == "ok"


def test_auth_required_and_constant_time_check(client):
    assert client.get("/api/v1/kpis").status_code == 401
    assert client.get("/api/v1/kpis", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/v1/kpis", headers=H).status_code == 200


def test_security_headers_and_no_docs_in_prod(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert client.get("/docs").status_code == 404


def test_input_validation(client):
    assert client.get("/api/v1/timeseries?granularity=hourly", headers=H).status_code == 422
    assert client.get("/api/v1/kpis?start=not-a-date", headers=H).status_code == 422
    assert client.get("/api/v1/kpis?start=2025-01-02&end=2025-01-01", headers=H).status_code == 422
    assert client.get("/api/v1/kpis?start=2030-01-01", headers=H).status_code == 404
    assert client.get("/api/v1/quality?limit=999999", headers=H).status_code == 422
    assert client.get("/api/v1/quality?rule=' OR 1=1--", headers=H).status_code == 422


def test_endpoints_return_expected_shapes(client, built):
    ts = client.get("/api/v1/timeseries?granularity=monthly", headers=H).json()
    assert ts["rows"] == 36
    assert client.get("/api/v1/forecast", headers=H).json()["model"]["selected_model"] == built["forecast"]["selected_model"]
    assert client.get("/api/v1/kpis", headers=H).json() == built["kpis_all"]
    assert len(client.get("/api/v1/episodes?kind=strain", headers=H).json()["episodes"]) >= 1


def test_rate_limit(client):
    codes = [client.get("/api/v1/meta", headers=H).status_code for _ in range(60)]
    assert 429 in codes


def test_refuses_to_start_without_key(monkeypatch):
    monkeypatch.delenv("TIDEMARK_API_KEY", raising=False); monkeypatch.setenv("TIDEMARK_ENV", "production")
    import sys
    sys.modules.pop("api.main", None)
    with pytest.raises(RuntimeError):
        importlib.import_module("api.main")