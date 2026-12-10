import numpy as np
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from reval_npk import api, engine as E, ledger_logic as L, data as D

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('REVAL_DB',str(tmp_path/'ledger.db'))
    return TestClient(api.app)

def test_gate_initial_balance(client):
    j=client.post('/api/optimize',json={'delivery':.8,'balance':[0,0,19]}).json()
    g=j['ledger_gate']; assert 0 < g['total'] <= j['lp']['total'] + 1e-7
    assert g['peak'][2] <=20+1e-8
    np.testing.assert_allclose(np.array(g['initial_balance'])+g['gross']-np.array(g['returned']),g['end_debt'],atol=1e-9)
    assert j['baseline_fixed_design']==pytest.approx(E.solve_allocation(D.load_bulungan()[1],.5,balance=[0,0,19])['total'])

def test_route_caps(client):
    j=client.post('/api/optimize',json={'delivery':.8,'route_caps':[1.754,0,0]}).json()
    assert j['ledger_gate']['allocation']==pytest.approx([20/31.6,0,0])
    assert j['baseline_fixed_design']==pytest.approx(20/31.6)

def test_zero_route_and_zero_concentration(client):
    j=client.post('/api/optimize',json={'route_caps':[0,0,0]}).json()
    assert j['ledger_gate']['total']==0
    j=client.post('/api/optimize',json={'scenarios':[[0,0,0]]}).json()
    assert j['ledger_gate']['total']==0 # gate requires meaningful data
    assert L.x_max([10,2,20],[11,0,0],[0,1,1],1)==0

@pytest.mark.parametrize('payload',[{'route_caps':[1,2]},{'route_caps':[1,-1,0]},{'scenarios':[[1,2],[1,2,3]]},{'scenarios':[]},{'target':-1},{'cap':1e300},{'balance':[0,0,-1]}])
def test_bad_opt(client,payload):
    assert client.post('/api/optimize',json=payload).status_code==422

@pytest.mark.parametrize('payload',[{'actual_scale':-1},{'conservative_scale':0},{'horizon':366},{'delay':-1},{'min_batch':-1},{'seed':-1},{'horizon':1.5},{'fail_rate':1.1}])
def test_bad_sim(client,payload):
    assert client.post('/api/risk/simulate',json=payload).status_code==422

@pytest.mark.parametrize('text',['N_kg_t_DM,P_kg_t_DM,K_kg_t_DM\nabc,1,2','N_kg_t_DM,P_kg_t_DM,K_kg_t_DM\n1,,3','N_kg_t_DM,P_kg_t_DM,K_kg_t_DM\nNaN,1,2'])
def test_bad_csv(client,text):
    assert client.post('/api/validate-csv',json={'text':text}).status_code==422

def test_montecarlo_limits(client):
    assert client.post('/api/risk/montecarlo',json={'n':100001}).status_code==422
    assert client.post('/api/risk/montecarlo',json={'seed':-1}).status_code==422

def test_session_isolation_and_reset(client):
    b=TestClient(api.app)
    t=client.post('/api/ledger/request',json={'route':'biochar','mass_t':.3}).json()['id']
    assert client.post(f'/api/ledger/{t}/approve').json()['status']=='Reserved'
    assert b.get('/api/ledger/transactions').json()['transactions']==[]
    assert b.post(f'/api/ledger/{t}/dispatch').status_code==409
    assert b.post('/api/ledger/reset-demo').status_code==200
    assert len(client.get('/api/ledger/transactions').json()['transactions'])==1
    assert client.get('/api/ledger/summary').headers['cache-control']=='no-store'

def test_cross_origin_and_body_limit(client):
    assert client.post('/api/ledger/reset-demo',headers={'Origin':'https://other.example'}).status_code==403
    assert client.post('/api/validate-csv',json={'text':'x'*520000}).status_code==413

def test_zero_return_tie_break(client):
    j=client.post('/api/optimize',json={'delivery':0}).json()
    assert j['lp']['allocation']==pytest.approx([20/31.6,0,0])
    assert j['ledger_gate']['total']==pytest.approx(j['lp']['total'])

def test_expired_demo_session_files_are_reclaimed(tmp_path, monkeypatch):
    import os, time
    base = tmp_path / "ledger.db"
    folder = tmp_path / "ledger_sessions"
    folder.mkdir()
    stale = folder / ("a" * 48 + ".db")
    stale.write_bytes(b"expired-demo-session")
    wal = Path(str(stale) + "-wal")
    shm = Path(str(stale) + "-shm")
    wal.write_bytes(b"stale-wal")
    shm.write_bytes(b"stale-shm")
    old = time.time() - 49 * 60 * 60
    os.utime(stale, (old, old))
    monkeypatch.setenv("REVAL_DB", str(base))
    monkeypatch.setattr(api, "_SESSION_CLEANUP_AT", 0.0)
    c = TestClient(api.app)
    assert c.get("/api/ledger/summary").status_code == 200
    assert not stale.exists() and not wal.exists() and not shm.exists()
    active = list(folder.glob("*.db"))
    assert len(active) == 1
    assert active[0].stat().st_mtime > time.time() - 5

def test_security_headers_and_api_no_store(client):
    home = client.get("/")
    assert home.headers["x-content-type-options"] == "nosniff"
    assert home.headers["x-frame-options"] == "DENY"
    assert home.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "frame-ancestors 'none'" in home.headers["content-security-policy"]
    cookie = home.headers.get("set-cookie", "")
    assert "httponly" in cookie.lower() and "samesite=strict" in cookie.lower()
    meta = client.get("/api/meta")
    assert meta.headers["cache-control"] == "no-store"

def test_monte_carlo_per_session_rate_limit(client, monkeypatch):
    monkeypatch.setitem(api._RATE_LIMITS, "/api/risk/montecarlo", (2, 60))
    payload = {"n": 10, "seed": 2027}
    assert client.post("/api/risk/montecarlo", json=payload).status_code == 200
    assert client.post("/api/risk/montecarlo", json=payload).status_code == 200
    limited = client.post("/api/risk/montecarlo", json=payload)
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0
    # A separate demo session receives an independent allowance.
    other = TestClient(api.app)
    assert other.post("/api/risk/montecarlo", json=payload).status_code == 200

def test_security_headers_apply_to_rejections(client):
    bad_origin = client.post("/api/ledger/reset-demo", headers={"Origin": "https://other.example"})
    assert bad_origin.status_code == 403
    assert bad_origin.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in bad_origin.headers["content-security-policy"]
    oversized = client.post("/api/validate-csv", content=b"x" * 520_000, headers={"content-type": "application/json"})
    assert oversized.status_code == 413
    assert oversized.headers["x-content-type-options"] == "nosniff"

def test_https_sets_secure_cookie_and_hsts(monkeypatch, tmp_path):
    monkeypatch.setenv("REVAL_DB", str(tmp_path / "ledger.db"))
    monkeypatch.setenv("REVAL_SECURE_COOKIE", "1")
    c = TestClient(api.app, base_url="https://testserver")
    response = c.get("/")
    assert "secure" in response.headers["set-cookie"].lower()
    assert response.headers["strict-transport-security"].startswith("max-age=31536000")
