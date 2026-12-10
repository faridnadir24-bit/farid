"""Mesin komputasi ilmiah REVAL-NPK (Engine 01-05, 07).

Persamaan esai:  (1) G_i = M c_i   (2) r_ij = m_j c_ij /(m_0 c_i0)   (3) r_i,min = max(0, 1 - B_i/(X c_i))
                 (4)(5) LP robust   (6)(7) ledger -> lihat ledger_logic.py
Semua fungsi fail-closed: input tidak valid -> ValidationError, bukan angka tebakan.
"""
from __future__ import annotations
import math
import numpy as np
from scipy.optimize import linprog
from . import data as D

ELS = D.ELEMENTS


class ValidationError(ValueError):
    pass


def vec(x, name, n=3, allow_zero=True):
    try:
        a = np.asarray(x, dtype=float)
    except (TypeError, ValueError):
        raise ValidationError(f"{name}: bukan angka")
    if a.shape != (n,):
        raise ValidationError(f"{name}: harus {n} nilai (N, P, K)")
    if not np.all(np.isfinite(a)) or np.any(np.abs(a) > 1e9):
        raise ValidationError(f"{name}: mengandung NaN/Infinity")
    if np.any(a < 0) or (not allow_zero and np.any(a == 0)):
        raise ValidationError(f"{name}: nilai negatif/nol tidak valid")
    return a


def scalar(x, name, lo=0.0, hi=math.inf, allow_lo=True):
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise ValidationError(f"{name}: bukan angka")
    if not math.isfinite(v):
        raise ValidationError(f"{name}: NaN/Infinity")
    if abs(v) > 1e9 or v < lo or (not allow_lo and v == lo) or v > hi:
        raise ValidationError(f"{name}: di luar rentang [{lo}, {hi}]")
    return v


# ---------- Engine 01: material ----------
def to_kg_per_t(value, unit):
    if unit not in D.UNIT_TO_KG_PER_T:
        raise ValidationError(f"satuan tidak dikenal: {unit}")
    return scalar(value, "konsentrasi") * D.UNIT_TO_KG_PER_T[unit]


def dry_mass(wet_t, moisture_frac):
    w = scalar(wet_t, "massa basah"); m = scalar(moisture_frac, "kadar air", 0, 1, True)
    if m >= 1: raise ValidationError("kadar air harus < 1")
    return w * (1 - m)


def design_range_warnings(conc):
    """Peringatan bila konsentrasi di luar rentang data Bulungan (rentang desain)."""
    _, tab = D.load_bulungan()
    lo, hi = tab.min(axis=0), tab.max(axis=0)
    c = vec(conc, "konsentrasi")
    return [f"{e}: {c[i]:.4g} kg/t di luar rentang data Bulungan [{lo[i]:.4g}; {hi[i]:.4g}]" for i, e in enumerate(ELS) if c[i] < lo[i] or c[i] > hi[i]]


# ---------- Engine 02: neraca massa ----------
def nutrient_export(M, conc):
    return scalar(M, "massa kering") * vec(conc, "konsentrasi")          # (1)


def mass_balance(M, conc, budget, verified_return=(0, 0, 0), prior_balance=(0, 0, 0)):
    c = vec(conc, "konsentrasi"); B = vec(budget, "anggaran"); V = vec(verified_return, "pengembalian"); D0 = vec(prior_balance, "saldo awal")
    G = nutrient_export(M, c)
    if np.any(V > G + D0 + 1e-12):
        raise ValidationError("pengembalian terverifikasi melebihi massa unsur yang diekspor (kredit tidak valid)")
    net = D0 + G - V                                                       # (6) satu langkah
    remaining = B - net
    with np.errstate(divide="ignore", invalid="ignore"):
        cap_i = np.where(c > 0, remaining / c, np.inf)                      # t BK tambahan per unsur
    binding = ELS[int(np.argmin(cap_i))] if np.isfinite(cap_i).any() else None
    return dict(gross=G.tolist(), verified_return=V.tolist(), net=net.tolist(), remaining=remaining.tolist(),
                additional_capacity_t_per_element=[None if not np.isfinite(v) else float(v) for v in cap_i],
                binding=binding, over_budget=[bool(r < -1e-12) for r in remaining])


# ---------- Engine 03: pemulihan ----------
def recovery_fraction(m0, c0, mj, cj):
    m0 = scalar(m0, "m0", 0, allow_lo=False); mj = scalar(mj, "mj"); c0 = scalar(c0, "c0", 0, allow_lo=False); cj = scalar(cj, "cj")
    r = mj * cj / (m0 * c0)                                                # (2)
    return dict(ratio=r, anomaly=bool(r > 1 + 1e-12), credit=0.0 if r > 1 + 1e-12 else r,
                note="Rasio > 1: anomali, butuh rekonsiliasi basis massa; tidak diberi kredit." if r > 1 + 1e-12 else "")


def recovery_matrix_from_source():
    src = D.load_source_biochar(); y = src["N"]["mass_yield"]
    out = {}
    for e in ("C", "N", "P", "K"):
        r = recovery_fraction(1.0, src[e]["raw_kg_per_t"], y, src[e]["biochar_kg_per_t"] / 1.0)
        out[e] = r
    # catatan: rumus (2) dengan m_j/m_0 = rendemen
    for e in out:
        out[e]["ratio"] = y * src[e]["biochar_kg_per_t"] / src[e]["raw_kg_per_t"]
        out[e]["anomaly"] = bool(out[e]["ratio"] > 1 + 1e-12)
        out[e]["credit"] = 0.0 if out[e]["anomaly"] else out[e]["ratio"]
    return dict(yield_=y, elements=out)


def recovery_table(delivery=0.8, conc=None, recovery=None):
    r = D.RECOVERY if recovery is None else np.asarray(recovery, float)
    c = D.bulungan_box() if conc is None else vec(conc, "konsentrasi")
    d = scalar(delivery, "fraksi kembali", 0, 1)
    rows = []
    for j, name in enumerate(D.ROUTES):
        rows.append(dict(route=name, recovery=r[j].tolist(), loss_fraction=(1 - d * r[j]).tolist(),
                         loss_per_t=(c * (1 - d * r[j])).tolist(), returned_per_t=(c * d * r[j]).tolist()))
    return rows


# ---------- Engine 04: inverse recovery ----------
def min_recovery(X, conc, budget, balance=(0, 0, 0), max_effective=None):
    X = scalar(X, "target X"); c = vec(conc, "konsentrasi"); B = vec(budget, "anggaran"); D0 = vec(balance, "saldo")
    rem = B - D0
    rmin = np.zeros(3); notes = []
    for i in range(3):
        if rem[i] < 0:
            rmin[i] = math.inf; notes.append(f"{ELS[i]}: saldo sudah melampaui anggaran — fail-closed")
        elif X == 0 or c[i] == 0:
            rmin[i] = 0.0
        else:
            rmin[i] = max(0.0, 1 - rem[i] / (X * c[i]))                    # (3)
    rmax = np.zeros(3) if max_effective is None else vec(max_effective, "pemulihan efektif maksimum")
    feasible_i = rmin <= rmax + 1e-12
    with np.errstate(divide="ignore", invalid="ignore"):
        xmax = np.array([math.inf if (c[i] == 0 or rmax[i] >= 1) else max(0.0, rem[i]) / (c[i] * (1 - rmax[i])) for i in range(3)])
    limiting = ELS[int(np.argmax(np.where(np.isfinite(rmin), rmin, 1e9) - rmax))] if X > 0 else None
    return dict(X=X, r_min=[None if not math.isfinite(v) else float(v) for v in rmin], r_max_effective=rmax.tolist(),
                feasible=bool(feasible_i.all()), feasible_by_element=feasible_i.tolist(), limiting=limiting,
                max_feasible_X=[None if not math.isfinite(v) else float(v) for v in xmax],
                reduce_target_to=None if feasible_i.all() else float(min((v for v in xmax if math.isfinite(v)), default=0.0)),
                notes=notes)


# ---------- Engine 05: optimasi robust ----------
def solve_allocation(conc, delivery, budget=None, cap=None, recovery=None, route_caps=None, balance=(0, 0, 0), tie_break_export=False):
    """max sum x_j  s.t. sum x_j <= R ; sum_j x_j c_is (1 - d r_ij) <= B_i - D_i  utk setiap skenario s ; 0<=x_j<=L_j."""
    try: conc = np.atleast_2d(np.asarray(conc, float))
    except (TypeError, ValueError): raise ValidationError("matriks konsentrasi tidak valid")
    if conc.ndim != 2 or conc.shape[1] != 3 or not 1 <= len(conc) <= 1000: raise ValidationError("dataset harus 1–1000 baris N/P/K")
    for cc in conc: vec(cc, "konsentrasi skenario")
    d = scalar(delivery, "fraksi kembali", 0, 1)
    B = vec(D.BUDGET if budget is None else budget, "anggaran"); R = scalar(D.CAP if cap is None else cap, "potensi R")
    r = np.asarray(D.RECOVERY if recovery is None else recovery, float)
    if r.shape != (3, 3) or not np.all(np.isfinite(r)) or np.any((r < 0) | (r > 1)): raise ValidationError("matriks pemulihan harus 3×3 dengan fraksi 0–1")
    L = vec([R, R / 2, R / 2] if route_caps is None else route_caps, "kapasitas jalur")
    rem = B - vec(balance, "saldo")
    if np.any(rem < 0):
        return dict(status="infeasible", reason="saldo ekspor sudah melampaui anggaran; pengambilan ditahan", allocation=[0] * len(L), total=0.0, binding=[])
    mat = np.vstack([cc[:, None] * (1 - d * r.T) for cc in conc])
    A = np.vstack([np.ones(len(L)), mat]); b = np.r_[R, np.tile(rem, len(conc))]
    res = linprog(-np.ones(len(L)), A_ub=A, b_ub=b, bounds=[(0, u) for u in L], method="highs")
    if not res.success:
        return dict(status="infeasible", reason=str(res.message), allocation=[0] * len(L), total=0.0, binding=[])
    x = res.x
    if tie_break_export and d == 0:
        # All routes have identical nutrient coefficients when there is no return.
        # Allocate optimal total to export first, then biochar, then compost.
        left = float(x.sum()); x = np.zeros(3)
        for j in range(3):
            x[j] = min(left, L[j]); left = max(0.0, left - x[j])
    slack = b - A @ x; tol = 1e-7
    binding = []
    if slack[0] <= tol: binding.append(dict(type="availability", name="Potensi tersedia R", slack=float(slack[0])))
    for k in range(1, len(b)):
        if slack[k] <= tol * max(1, abs(b[k])):
            s, i = divmod(k - 1, 3); binding.append(dict(type="nutrient", element=ELS[i], scenario=int(s), name=f"Anggaran {ELS[i]} (skenario {s})", slack=float(slack[k])))
    for j, u in enumerate(L):
        if x[j] >= u - tol: binding.append(dict(type="route_capacity", route=D.ROUTES[j], name=f"Kapasitas jalur {D.ROUTES[j]}", slack=float(u - x[j])))
    usage = (mat.reshape(len(conc), 3, -1) @ x).max(axis=0)                # pemakaian anggaran terburuk per unsur
    return dict(status="optimal", allocation=x.tolist(), total=float(x.sum()), binding=binding,
                nutrient_use_worst_case=usage.tolist(), nutrient_slack=(rem - usage).tolist(), routes=list(D.ROUTES)[:len(L)],
                degenerate_note="Jika beberapa jalur identik pada batasan (mis. d=0) solusi simpul tidak unik; total tetap unik.")


# ---------- Engine 07: simulasi risiko ----------
def monte_carlo_policies(policies: dict, conc_table, recovery=None, budget=None, n=100000, seed=2027, dmin=0.5, dmax=1.0):
    """Persis validate.py: pengambilan ulang baris perlakuan + fraksi kembali seragam; seed dapat dikonfigurasi."""
    c = np.asarray(conc_table, float); r = np.asarray(D.RECOVERY if recovery is None else recovery, float); B = vec(D.BUDGET if budget is None else budget, "anggaran")
    n = int(scalar(n, "n", 1, 100_000)); rng = np.random.default_rng(int(scalar(seed, "seed", 0, 1_000_000_000)))
    cs = c[rng.integers(0, len(c), n)]; d = rng.uniform(dmin, dmax, n)
    out = {}
    for k, x in policies.items():
        x = np.asarray(x, float)
        ret = d[:, None] * cs * (x @ r); removed = cs * x.sum(); loss = removed - ret
        out[k] = dict(throughput=float(x.sum()), violation=float(np.mean(np.any(loss > B + 1e-9, axis=1))),
                      K_quantiles=np.quantile(loss[:, 2], [.025, .5, .975]).tolist(), residual=float(np.max(np.abs(removed - ret - loss))),
                      loss_K_sample=loss[:: max(1, n // 4000), 2].tolist())
    return dict(seed=int(seed), n=n, policies=out, classification="Simulation result (skenario, bukan estimasi risiko populasi)")


def sensitivity(base: dict | None = None, multipliers=(0.8, 0.9, 1.1, 1.2)):
    """One-at-a-time pada LP robust lokal (kotak maksimum Bulungan). Hasil: total alokasi t/ha."""
    b = dict(delivery=0.5, conc=D.bulungan_box().tolist(), budget=D.BUDGET.tolist(), route_cap_scale=1.0)
    if base: b.update(base)
    def run(p):
        R = D.CAP
        return solve_allocation(np.array(p["conc"]), min(1.0, p["delivery"]), np.array(p["budget"]), R, route_caps=[R, R / 2 * p["route_cap_scale"], R / 2 * p["route_cap_scale"]])["total"]
    t0 = run(b); rows = []
    for name, getter in [("Fraksi kembali", lambda m: {**b, "delivery": b["delivery"] * m}), ("Konsentrasi K", lambda m: {**b, "conc": [b["conc"][0], b["conc"][1], b["conc"][2] * m]}),
                         ("Konsentrasi N", lambda m: {**b, "conc": [b["conc"][0] * m, b["conc"][1], b["conc"][2]]}),
                         ("Anggaran K", lambda m: {**b, "budget": [b["budget"][0], b["budget"][1], b["budget"][2] * m]}),
                         ("Anggaran N", lambda m: {**b, "budget": [b["budget"][0] * m, b["budget"][1], b["budget"][2]]}),
                         ("Kapasitas jalur olah", lambda m: {**b, "route_cap_scale": m})]:
        rows.append(dict(parameter=name, points=[dict(multiplier=m, total=run(getter(m))) for m in multipliers]))
    return dict(base_total=t0, rows=rows, classification="Simulation result (OAT)")


def allocation_vs_return(rates=None, conc=None):
    rates = np.linspace(0, 1, 11) if rates is None else rates
    c = D.bulungan_box() if conc is None else conc
    return [dict(rate=float(d), adaptive=solve_allocation(c, d)["total"]) for d in rates]  # historical field name: static LP, not ledger
