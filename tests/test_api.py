"""Uji integrasi API (FastAPI TestClient)."""
import pytest
pytest.importorskip("fastapi"); pytest.importorskip("httpx")
from fastapi.testclient import TestClient

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("REVAL_DB", str(tmp_path / "api.db"))
    import reval_npk.api as api; api._ledger = None
    return TestClient(api.app)

def test_balance_and_validation(client):
    r = client.post("/api/balance", json={"mass_t": 1.0}); assert r.status_code == 200 and r.json()["binding"] == "K"
    for bad in ({"conc": [-1, 1, 1]}, {"mass_t": -2}, {"conc": [1, 1]}, {"unit": "x"}, {"mass_is_wet": True, "moisture": 1.0}):
        assert client.post("/api/balance", json=bad).status_code == 422
    for raw in ('{"mass_t": NaN}', '{"mass_t": Infinity}', '{"conc": [NaN, 1, 1]}'):                   # NaN/Infinity lewat JSON mentah
        assert client.post("/api/balance", content=raw, headers={"Content-Type": "application/json"}).status_code == 422, raw

def test_optimize_infeasible_target_and_inverse(client):
    j = client.post("/api/optimize", json={"delivery": .5, "target": 1.5}).json()
    assert j["lp"]["total"] == pytest.approx(1.0525054692052338) and j["target"]["feasible"] is False
    assert j["ledger_gate"]["total"] != j["lp"]["total"]
    inf = client.post("/api/optimize", json={"delivery": .5, "balance": [0, 0, 25]}).json(); assert inf["lp"]["status"] == "infeasible"

def test_ledger_http_flow_and_fail_closed(client):
    t = client.post("/api/ledger/request", json={"route": "biochar", "mass_t": 0.3}).json()["id"]
    assert client.post(f"/api/ledger/{t}/approve").json()["status"] == "Reserved"
    assert client.post(f"/api/ledger/{t}/return", json={"return_id": "R", "product_mass_t": .1, "conc": [1, 1, 1]}).status_code == 409   # status salah
    for a in ("dispatch", "processing", "return-pending"): assert client.post(f"/api/ledger/{t}/{a}").status_code == 200
    assert client.post(f"/api/ledger/{t}/return", json={"return_id": "R", "product_mass_t": .1, "conc": [5, 1.28, 15.8]}).status_code == 200
    assert client.post("/api/ledger/verify/R").status_code == 200 and client.post("/api/ledger/verify/R").status_code == 409
    big = client.post("/api/ledger/request", json={"route": "export", "mass_t": 1.5}).json()["id"]
    assert client.post(f"/api/ledger/{big}/approve").json()["status"] == "Rejected"
    assert client.get("/api/ledger/audit").json()["chain"]["ok"]
    assert client.post("/api/ledger/request", json={"route": "export", "mass_t": -1}).status_code == 422

def test_risk_endpoints_reproducible(client):
    a = client.post("/api/risk/simulate", json={"fail_rate": .3, "seed": 5}).json()["result"]; b = client.post("/api/risk/simulate", json={"fail_rate": .3, "seed": 5}).json()["result"]
    assert a["total"] == b["total"]
    mc = client.post("/api/risk/montecarlo", json={"n": 100000, "seed": 2027}).json()
    assert mc["policies"]["Robust lama (d=0,5, konsentrasi 8/1,2/16,5)"]["violation"] == pytest.approx(0.95218)
    assert client.post("/api/risk/montecarlo", json={"n": -1}).status_code == 422

def test_downloads_whitelist(client):
    assert client.get("/downloads/bulungan_table3.csv").status_code == 200 and client.get("/downloads/..%2Fetc%2Fpasswd").status_code == 404
