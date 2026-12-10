"""Regresi terhadap results.json ASLI (presisi penuh). Vertex LP degeneratif hanya dibandingkan pada lingkungan terpin (NumPy 2.3.5/SciPy 1.17.0);
di lingkungan lain hanya total (nilai objektif) yang dibandingkan karena solusi optimum alternatif sah."""
import numpy as np, pytest
from conftest import PINNED
from reval_npk import data as D, engine as E, ledger_logic as L, mechanism as M

TOL = 1e-9
def close(a, b, tol=TOL): np.testing.assert_allclose(np.asarray(a, float), np.asarray(b, float), rtol=tol, atol=tol)
C6 = D.load_bulungan()[1]

def test_synthesis_lp(fx):
    s = fx["r14_synthesis"]
    fixed = E.solve_allocation(C6, .5); close(fixed["allocation"], s["local_fixed_robust"])
    lin = E.solve_allocation(C6, 0); close(lin["total"], sum(s["linear"]))
    prior = E.solve_allocation(D.PRIOR_CONC, .8); close(prior["total"], sum(s["prior_nominal"]))
    if PINNED:
        close(lin["allocation"], s["linear"]); close(prior["allocation"], s["prior_nominal"])

def test_synthesis_derived(fx):
    s = fx["r14_synthesis"]; x = np.array(s["local_fixed_robust"]); C = C6.max(axis=0); r = D.RECOVERY
    close(C[2] * x.sum(), s["fixed_no_delivery_K"])
    for d, v in s["fixed_at_delivery"].items(): close(C * (x.sum() - float(d) * (x @ r)), v)
    close(E.min_recovery(D.CAP, C, D.BUDGET)["r_min"], s["full_recovery_requirements"])
    old = np.array(s["prior_nominal"]); close(C6[:, 2] * (old.sum() - .8 * (old @ r)[2]), s["prior_K_losses"])

@pytest.mark.parametrize("d", ["0", "0.5", "0.8", "1"])
def test_gated_matches_fixture(fx, d):
    g = L.gate(float(d)); o = fx["r14_synthesis"]["gated"][d]
    for k in ["total", "allocation", "end_debt", "peak", "events", "residual"]:
        close(g[k], o[k], 1e-9 if k != "residual" else 1)

def test_gated_vs_lp_not_identical(fx):
    """Ledger bertahap ≠ LP statis: throughput hampir sama, alokasi/jalur dan aliran saldo berbeda."""
    g0 = L.gate(0.0); lp0 = E.solve_allocation(C6.max(axis=0), 0.0)
    close(g0["total"], lp0["total"], 1e-9)                              # throughput sama...
    assert g0["allocation"] != lp0["allocation"] or not PINNED          # ...tetapi gate memakai prioritas biochar>kompos>ekspor
    g5 = L.gate(.5); lp5 = E.solve_allocation(C6.max(axis=0), .5)
    assert abs(g5["total"] - lp5["total"]) > 0                          # selisih numerik ~1e-7: bukan algoritma identik
    assert abs(g5["total"] - lp5["total"]) < 1e-5

def test_independent_validation_seed_2027(fx):
    v = fx["r14_independent"]
    pol = {"old_nominal": E.solve_allocation(D.PRIOR_CONC, .8)["allocation"], "old_delivery_robust": E.solve_allocation(D.PRIOR_CONC, .5)["allocation"],
           "local_six_case_robust": E.solve_allocation(C6, .5)["allocation"], "local_box_robust": E.solve_allocation(C6.max(axis=0), .5)["allocation"],
           "no_return_robust": E.solve_allocation(C6, 0)["allocation"]}
    mc = E.monte_carlo_policies(pol, C6, seed=2027, n=100000)
    for k, p in mc["policies"].items():
        o = v["policy"][k]; close(p["throughput"], o["throughput"])
        if PINNED or k not in ("no_return_robust",):
            close(p["violation"], o["violation"]); close(p["K_quantiles"], o["K_quantiles"])
    for i, row in enumerate(v["rows"]):
        close(E.solve_allocation(C6[i], .8)["total"], row["local_mix"])

@pytest.mark.parametrize("h", ["10", "30", "60"])
@pytest.mark.parametrize("delay", ["0", "1", "7", "30", "60"])
def test_redteam_delay_table(fx, h, delay):
    o = fx["r14_redteam"]["delay_table"][h][delay]; s = L.simulate(int(h), int(delay), .8)
    for k in ["total", "peak_K", "end_K", "book_K"]: close(s[k], o[k])
    assert (s["dispatches"], s["outstanding_returns"], s["violates"]) == (o["dispatches"], o["outstanding_returns"], o["violates"])

def test_redteam_other_tables(fx):
    r = fx["r14_redteam"]
    def chk(s, o):
        for k in ["total", "peak_K", "end_K", "book_K"]: close(s[k], o[k])
        assert (s["dispatches"], s["outstanding_returns"], s["violates"]) == (o["dispatches"], o["outstanding_returns"], o["violates"])
    for v, o in r["delivery_table"].items(): chk(L.simulate(30, 7, float(v)), o)
    chk(L.simulate(30, 7, .8, actual_scale=1.2), r["misestimated"]); chk(L.simulate(30, 7, .8, actual_scale=1.2, conservative_scale=1.2), r["adjusted"])
    for b, o in r["min_batch"].items(): chk(L.simulate(30, 7, .8, min_batch=float(b)), o)
    for b, o in r["min_batch_skip_small"].items(): chk(L.simulate(30, 7, .8, min_batch=float(b), skip_small=True), o)
    chk(L.simulate(30, 7, .8, duplicate=True), r["duplicate_replay"])
    for k, v in L.concurrency_counterexample().items(): close(v, r["counterexamples"][k])

def test_mechanism_seed_42(fx):
    o = fx["r14_mechanism"]; m = M.run()
    for e in "CNPK": close(m["recovery"][e], o["recovery"][e]); close(m["lower"][e], o["lower"][e]); close(m["upper"][e], o["upper"][e])
    close(m["required_return"], o["required_return"]); close(m["MC_quantiles"], o["MC_quantiles"]); close(m["MC_full_collection_violation"], o["MC_full_collection_violation"])
    assert m["MC_binding_counts"] == o["MC_binding_counts"]
    for r, v in o["routes"].items(): close(m["routes"][r]["max_t"], v["max_t"]); assert m["routes"][r]["limiting"] == v["limiting"]
    assert o["recovery"]["P"] > 1                                        # anomali P ditandai
    assert E.recovery_matrix_from_source()["elements"]["P"]["credit"] == 0.0

def test_binding_constraint_at_50_percent_is_K_not_P():
    r = E.solve_allocation(C6, .5)
    els = {b.get("element") for b in r["binding"] if b["type"] == "nutrient"}
    assert els == {"K"} and r["nutrient_slack"][1] > 0.7 and r["nutrient_slack"][0] > 2
    assert {b["route"] for b in r["binding"] if b["type"] == "route_capacity"} == {"biochar"}
