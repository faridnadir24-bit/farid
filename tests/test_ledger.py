import threading, pytest, numpy as np
from reval_npk.ledger import Ledger, LedgerError
from reval_npk import engine as E

def run_full(L, p, route="biochar", mass=.5, rid="R1", conc=(33, 1, 100), pm=.15):
    t = L.request(p, route, mass); assert L.approve_reserve(t)["status"] == "Reserved"; L.dispatch(t); L.advance(t, "Processing"); L.advance(t, "Return pending")
    L.record_return(t, rid, pm, conc); return t

def test_flow_and_balances(ledger):
    p = "DEMO-PLOT-01"; s0 = ledger.summary(p); t = run_full(ledger, p)
    assert ledger.summary(p)["verified_return"] == [0, 0, 0]                    # belum kredit sebelum verifikasi
    ledger.verify_return("R1"); s = ledger.summary(p)
    assert s["verified_return"][2] > 0 and s["verified_return"][1] == 0          # P tidak dikredit
    assert np.allclose(np.array(s["gross_export"]) - s["verified_return"], s["net_export"])
    assert [a["event"] for a in ledger.audit_trail(t)] == ["requested", "approved", "reserved", "dispatched", "processing", "return_pending", "return_recorded", "verified"]
    assert ledger.verify_chain()["ok"] and s0["plot"]["demo"]

def test_oversized_credit_is_clipped(ledger):
    run_full(ledger, "DEMO-PLOT-01", pm=10, conc=(500, 500, 500)); r = ledger.verify_return("R1")
    assert r["clipped"]; s = ledger.summary("DEMO-PLOT-01"); assert all(v >= -1e-9 for v in s["net_export"]) and s["verified_return"][2] <= s["gross_export"][2]

def test_duplicate_credit_and_ids(ledger):
    run_full(ledger, "DEMO-PLOT-01"); ledger.verify_return("R1"); before = ledger.summary("DEMO-PLOT-01")
    with pytest.raises(LedgerError): ledger.verify_return("R1")
    assert ledger.summary("DEMO-PLOT-01") == before
    t = ledger.request("DEMO-PLOT-01", "compost", .1); ledger.approve_reserve(t); ledger.dispatch(t); ledger.advance(t, "Processing"); ledger.advance(t, "Return pending")
    with pytest.raises(LedgerError): ledger.record_return(t, "R1", .1, (1, 1, 1))         # ID pengembalian ganda
    assert ledger.transactions()[-1]["status"] == "Return pending"                          # rollback: status tidak berubah

def test_budget_rejection_and_reservation_blocks_double_approval(ledger):
    p = "DEMO-PLOT-01"; a = ledger.request(p, "export", .5); b = ledger.request(p, "export", .5)
    assert ledger.approve_reserve(a)["status"] == "Reserved"
    r = ledger.approve_reserve(b); assert r["status"] == "Rejected" and "ditahan" in r["reason"]           # 0,5+0,5 t > 0,633 t
    assert ledger.transactions(p)[1]["status"] == "Rejected"

def test_invalid_transitions_and_inputs(ledger):
    p = "DEMO-PLOT-01"; t = ledger.request(p, "biochar", .1)
    with pytest.raises(LedgerError): ledger.dispatch(t)                                      # belum disetujui
    for bad in (0, -1, float("nan"), float("inf")):
        with pytest.raises(E.ValidationError): ledger.request(p, "biochar", bad)
    with pytest.raises(E.ValidationError): ledger.request(p, "nuklir", .1)
    with pytest.raises(LedgerError): ledger.request("TIDAK-ADA", "biochar", .1)

def test_concurrent_allocation_no_overcommit(tmp_path):
    L = Ledger(tmp_path / "c.db"); p = L.ensure_demo(); ids = [L.request(p, "export", .3) for _ in range(8)]; out = []
    def w(t): out.append(L.approve_reserve(t)["status"])
    th = [threading.Thread(target=w, args=(t,)) for t in ids]; [x.start() for x in th]; [x.join() for x in th]
    s = L.summary(p); assert out.count("Reserved") == 2 and out.count("Rejected") == 6      # 2×0,3 t ≤ 0,633 t < 3×0,3 t
    assert all(r >= -1e-9 for r in s["remaining"])

def test_persistence(tmp_path):
    L1 = Ledger(tmp_path / "p.db"); p = L1.ensure_demo(); run_full(L1, p); L1.verify_return("R1"); s = L1.summary(p)
    assert Ledger(tmp_path / "p.db").summary(p) == s

def test_outstanding_obligations_and_reset(ledger):
    p = "DEMO-PLOT-01"; t = ledger.request(p, "biochar", .2); ledger.approve_reserve(t); ledger.dispatch(t)
    assert len(ledger.outstanding_obligations(p)) == 1; ledger.reset_demo(); assert ledger.transactions(p) == []

def test_audit_tamper_detected(ledger):
    run_full(ledger, "DEMO-PLOT-01"); c = ledger._conn(); c.execute("UPDATE audit SET detail='{}' WHERE seq=2"); c.close(); assert not ledger.verify_chain()["ok"]


def test_identifier_injection_rejected(ledger):
    p = "DEMO-PLOT-01"; t = ledger.request(p, "biochar", .1); ledger.approve_reserve(t); ledger.dispatch(t); ledger.advance(t, "Processing"); ledger.advance(t, "Return pending")
    for bad in ("<img src=x onerror=alert(1)>", "a b", "", "x" * 65, "'; DROP TABLE tx;--"):
        with pytest.raises(E.ValidationError): ledger.record_return(t, bad, .1, (1, 1, 1))
    with pytest.raises(E.ValidationError): ledger.request(p, "biochar", .1, batch_id="<script>")
    assert ledger.transactions(p)[0]["status"] == "Return pending"


def test_pending_exposure_never_negative_and_clears_on_verify(ledger):
    p = "DEMO-PLOT-01"; t = ledger.request(p, "biochar", .3); ledger.approve_reserve(t); ledger.dispatch(t)
    assert ledger.summary(p)["pending_return_exposure"][2] > 0
    ledger.advance(t, "Processing"); ledger.advance(t, "Return pending"); ledger.record_return(t, "R9", .1, (5, 1.28, 15.8)); ledger.verify_return("R9")
    assert ledger.summary(p)["pending_return_exposure"] == [0.0, 0.0, 0.0]
