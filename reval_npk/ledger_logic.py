"""Engine 06 (logika murni): persamaan (6)-(7) dan simulasi bertahap.
Port setia dari synthesis.py (gate) dan audit.py (simulate); diuji terhadap results.json asli.
BEDA dengan LP statis: LP memutuskan rencana sekali; ledger memutuskan per pengiriman memakai saldo aktual.
"""
from __future__ import annotations
import numpy as np
from . import data as D
from .engine import ValidationError, vec, scalar

C_BOX = np.array([9.0, 1.2, 31.6])


def x_max(B, Dbal, cplus, R):
    """(7): x_max = max(0, min[R, min_i (B_i - D_i)/c_i+]). Fail-closed bila c+ <= 0 untuk semua unsur atau data tidak valid."""
    B = vec(B, "B"); Dv = vec(Dbal, "saldo"); cp = vec(cplus, "c+")
    if not np.all(np.isfinite(Dv)): raise ValidationError("saldo tidak finit")
    R = scalar(R, "R")
    if np.any(Dv > B + 1e-10): return 0.0
    pos = cp > 0
    if not pos.any(): raise ValidationError("semua c+ nol: kapasitas tidak dapat ditentukan (fail-closed)")
    return float(max(0.0, min(R, float(np.min((B[pos] - Dv[pos]) / cp[pos])))))


def gate(d, batch=0.1, C=C_BOX, B=D.BUDGET, cap=D.CAP, r=D.RECOVERY, balance=(0,0,0), route_caps=None):
    """Persis synthesis.gate: biaya bruto dibebankan sebelum kirim, kredit setelah; prioritas biochar>kompos>ekspor."""
    d = scalar(d, "fraksi kembali", 0, 1); batch = scalar(batch, "batch", 0, allow_lo=False)
    C = vec(C, "konsentrasi"); B = vec(B, "anggaran"); cap = scalar(cap, "potensi")
    initial = vec(balance, "saldo awal"); r = np.asarray(r, float)
    if r.shape != (3,3) or not np.all(np.isfinite(r)) or np.any((r < 0) | (r > 1)): raise ValidationError("matriks pemulihan tidak valid")
    x = np.zeros(3); debt = initial.copy(); gross = np.zeros(3); returned = np.zeros(3); peak = initial.copy(); events = 0
    limits = vec([cap, cap / 2, cap / 2] if route_caps is None else route_caps, "kapasitas jalur"); log = []
    for _ in range(10000):
        if np.any(debt > B + 1e-10) or not np.any(C > 0): break
        pos = C > 0
        room = max(0, min((B[pos] - debt[pos]) / C[pos])); q = min(batch, room, cap - x.sum())
        if q < 1e-7: break
        j = next((j for j in [1, 2, 0] if limits[j] - x[j] > 1e-7), None)
        if j is None: break
        q = min(q, limits[j] - x[j]); x[j] += q; gross += q * C; debt += q * C; peak = np.maximum(peak, debt)
        assert np.all(debt <= B + 1e-9)
        credit = q * C * r[j] * d; returned += credit; debt -= credit; events += 1
        assert np.all(debt >= -1e-9)
        log.append([events, j, q, *debt])
    assert np.allclose(initial + gross - returned, debt)
    return dict(total=float(x.sum()), allocation=x.tolist(), end_debt=debt.tolist(), peak=peak.tolist(), events=events,
                residual=float(np.max(np.abs(initial + gross - returned - debt))), initial_balance=initial.tolist(), gross=gross.tolist(), returned=returned.tolist(), log=log)


def simulate(horizon, delay, delivery, actual_scale=1., conservative_scale=1., min_batch=0., duplicate=False, skip_small=False,
             fail_rate=0.0, seed=0, C=C_BOX, B=D.BUDGET, cap=D.CAP, r=D.RECOVERY):
    """Persis audit.simulate (fail_rate=0). fail_rate>0 adalah EKSTENSI baru (bukan dari paket asli): tiap pengiriman gagal kembali dengan peluang p (seed tetap)."""
    horizon = int(scalar(horizon, "horizon", 1, 365)); delay = int(scalar(delay, "jeda", 0, 365))
    actual_scale = scalar(actual_scale, "skala aktual", 0, 100, allow_lo=False)
    conservative_scale = scalar(conservative_scale, "skala konservatif", 0, 100, allow_lo=False)
    min_batch = scalar(min_batch, "minimum batch", 0, cap)
    seed = int(scalar(seed, "seed", 0, 1_000_000_000))
    delivery = scalar(delivery, "delivery", 0, 1); fail_rate = scalar(fail_rate, "fail_rate", 0, 1)
    rng = np.random.default_rng(int(seed))
    limits = np.array([cap, cap / 2, cap / 2])
    x = np.zeros(3); debit = np.zeros(3); returned = np.zeros(3); actual = np.zeros(3); actual_return = np.zeros(3); peak = np.zeros(3)
    events = []; queue = []; used = set(); Cbound = C * conservative_scale; Ca = C * actual_scale; ledger = []

    def verify(day):
        nonlocal returned, actual_return
        for due, uid, credit in queue:
            if due <= day and uid not in used:
                returned += credit; actual_return += credit; used.add(uid)
                ledger.append(dict(day=day, type="credit", id=uid, K=float(credit[2])))
    for day in range(horizon):
        verify(day)
        debt = debit - returned
        room = max(0., float(np.min((B - debt) / Cbound)))
        q = min(.1, room, cap - x.sum())
        j = next((j for j in (1, 2, 0) if limits[j] - x[j] > 1e-10 and (not skip_small or min(q, limits[j] - x[j]) + 1e-10 >= min_batch)), None)
        if j is not None:
            q = min(q, limits[j] - x[j])
            if q > 1e-10 and q + 1e-10 >= min_batch:
                x[j] += q; debit += q * Cbound; actual += q * Ca
                ok = (fail_rate == 0) or (rng.random() >= fail_rate)
                queue.append((day + delay, len(events), q * np.minimum(Ca, Cbound) * r[j] * delivery * (1.0 if ok else 0.0)))
                if duplicate: queue.append(queue[-1])
                events.append((day, int(j), float(q)))
                ledger.append(dict(day=day, type="dispatch", route=D.ROUTES[j], q=float(q), book_K=float((debit - returned)[2]), true_K=float((actual - actual_return)[2])))
                peak = np.maximum(peak, actual - actual_return)
                assert np.all(debit - returned <= B + 1e-8)
        verify(day)
    verify(horizon - 1)
    return dict(total=float(x.sum()), peak_K=float(peak[2]), end_K=float((actual - actual_return)[2]), book_K=float((debit - returned)[2]),
                dispatches=len(events), outstanding_returns=len({uid for _, uid, _ in queue} - used), violates=bool(np.any(peak > B + 1e-8)),
                timeline=ledger[:400])


def concurrency_counterexample(base=18.0, credit=1.0, q=0.06, ck=31.6):
    """Contoh aritmetika Lampiran G: pembacaan saldo basi oleh dua permintaan serentak."""
    debit = q * ck
    return dict(duplicate_credit_true_debt=base - credit + 0.12 * ck, duplicate_credit_book_debt=base - 2 * credit + 0.12 * ck,
                concurrent_true_debt=base + 2 * debit, individual_debt=base + debit)
