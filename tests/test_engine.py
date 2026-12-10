import math, numpy as np, pytest
from reval_npk import engine as E, data as D, ledger_logic as L
V = E.ValidationError

def test_units_and_dry_mass():
    assert E.to_kg_per_t(0.88, "%") == pytest.approx(8.8); assert E.to_kg_per_t(8800, "mg/kg") == pytest.approx(8.8)
    assert E.dry_mass(10, 0.2) == pytest.approx(8.0)
    with pytest.raises(V): E.to_kg_per_t(1, "ton")
    with pytest.raises(V): E.dry_mass(1, 1.0)

@pytest.mark.parametrize("bad", [[-1, 1, 1], [float("nan"), 1, 1], [float("inf"), 1, 1], [1, 1], "abc"])
def test_invalid_vectors(bad):
    with pytest.raises(V): E.nutrient_export(1, bad)

def test_mass_balance_consistency():
    r = E.mass_balance(1.0, [9, 1.2, 31.6], [10, 2, 20], verified_return=[1, 0, 10])
    assert np.allclose(np.array(r["gross"]) - r["verified_return"], r["net"]); assert r["binding"] == "K"; assert r["over_budget"] == [False, False, True]
    with pytest.raises(V): E.mass_balance(1.0, [9, 1.2, 31.6], [10, 2, 20], verified_return=[0, 0, 99])   # kredit melebihi ekspor

def test_zero_division_and_inverse():
    assert E.min_recovery(0, [9, 1.2, 31.6], D.BUDGET)["r_min"] == [0, 0, 0]
    assert E.min_recovery(1, [0, 0, 0], D.BUDGET)["r_min"] == [0, 0, 0]
    r = E.min_recovery(1.754, [9, 1.2, 31.6], D.BUDGET, max_effective=[1, 0, 1])
    assert not r["feasible"] and r["limiting"] == "P" and r["reduce_target_to"] == pytest.approx(2 / 1.2)
    r2 = E.min_recovery(1, [9, 1.2, 31.6], D.BUDGET, balance=[0, 0, 25]); assert r2["r_min"][2] is None and not r2["feasible"]

def test_recovery_anomaly_gets_no_credit():
    a = E.recovery_fraction(1, 0.3615, 0.301, 1.2816); assert a["anomaly"] and a["credit"] == 0 and a["ratio"] == pytest.approx(1.0671, abs=1e-4)

def test_solver_edges():
    assert E.solve_allocation(D.bulungan_box(), .5, balance=[0, 0, 25])["status"] == "infeasible"
    with pytest.raises(V): E.solve_allocation(np.empty((0, 3)), .5)
    with pytest.raises(V): E.solve_allocation(D.bulungan_box(), 1.5)
    r = E.solve_allocation(D.bulungan_box(), .5, balance=[0, 0, 19.9]); assert r["total"] < .1
    assert abs(E.solve_allocation(D.bulungan_box(), 0)["total"] - 20 / 31.6) < 1e-12

def test_xmax_fail_closed():
    assert L.x_max([10, 2, 20], [0, 0, 0], [9, 1.2, 31.6], 1.754) == pytest.approx(20 / 31.6)
    assert L.x_max([10, 2, 20], [0, 0, 25], [9, 1.2, 31.6], 1.754) == 0.0
    with pytest.raises(V): L.x_max([10, 2, 20], [0, 0, 0], [0, 0, 0], 1.754)
    with pytest.raises(V): L.x_max([10, 2, 20], [float("nan"), 0, 0], [9, 1, 1], 1.754)

def test_seed_reproducible_and_sensitivity():
    c = D.load_bulungan()[1]; p = {"a": E.solve_allocation(c, .5)["allocation"]}
    a = E.monte_carlo_policies(p, c, n=2000, seed=7); b = E.monte_carlo_policies(p, c, n=2000, seed=7); c2 = E.monte_carlo_policies(p, c, n=2000, seed=8)
    assert a["policies"]["a"]["K_quantiles"] == b["policies"]["a"]["K_quantiles"] and a["policies"]["a"]["K_quantiles"] != c2["policies"]["a"]["K_quantiles"]
    s = E.sensitivity(); assert s["base_total"] == pytest.approx(1.0525054692052338)
