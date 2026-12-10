"""Port setia r14_mechanism/experiment.py (rute, pemulihan, selubung ±SD, Monte Carlo seed 42)."""
import numpy as np
from . import data as D

def run(seed=42, n=100000):
    src = D.load_source_biochar(); els = ["C", "N", "P", "K"]
    raw = np.array([src[e]["raw_kg_per_t"] for e in els]); char = np.array([src[e]["biochar_kg_per_t"] for e in els])
    rsd = np.array([src[e]["raw_sd"] for e in els]); csd = np.array([src[e]["biochar_sd"] for e in els]); y = src["N"]["mass_yield"]; ys = .008
    rec = y * char / raw; low = (y - ys) * (char - csd) / (raw + rsd); high = (y + ys) * (char + csd) / (raw - rsd)
    cap = D.CAP; B = D.BUDGET; c = D.PRIOR_CONC; delivery = .8
    required = np.maximum(0, 1 - B / (cap * c))
    routes = {"export": np.zeros(3), "biochar": np.array([rec[1], 0, rec[3]]), "compost": np.array([.78, 0, .21]), "ash_scenario": np.array([0, .7, .7])}
    res = {}
    for name, r in routes.items():
        loss = c * (1 - delivery * r)
        mt = min(cap, *np.divide(B, loss, out=np.full(3, np.inf), where=loss > 0))
        res[name] = dict(recovery=r.tolist(), loss_per_t=loss.tolist(), max_t=float(mt), limiting=["N", "P", "K"][int(np.argmin(B / loss))] if mt < cap - 1e-9 else "collection")
    rng = np.random.default_rng(seed); nn = rng.uniform(low[1], high[1], n); kk = rng.uniform(low[3], min(1, high[3]), n); dd = rng.uniform(.5, 1, n)
    L = c[None, :] * (1 - dd[:, None] * np.column_stack([nn, np.zeros(n), kk])); total = np.minimum(cap, np.min(B / L, axis=1))
    return dict(recovery=dict(zip(els, rec.tolist())), lower=dict(zip(els, low.tolist())), upper=dict(zip(els, high.tolist())), required_return=required.tolist(), routes=res,
                MC_quantiles=np.quantile(total, [.025, .5, .975]).tolist(), MC_full_collection_violation=float((cap * L > B).any(axis=1).mean()),
                MC_binding_counts=dict(zip(["N", "P", "K"], np.bincount(np.argmin(B / L, axis=1), minlength=3).tolist())), seed=seed, n=n)
