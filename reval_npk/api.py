"""FastAPI: mesin ilmiah + ledger + berkas statis. Jalankan: uvicorn reval_npk.api:app"""
from __future__ import annotations
import csv, io, json, os, re, secrets, time
from collections import deque
from contextvars import ContextVar
from threading import Lock
from pathlib import Path
import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
import scipy
from . import __version__, data as D, engine as E, ledger_logic as LL, mechanism as M
from .ledger import Ledger, LedgerError

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="REVAL-NPK", version=__version__)
_ledger = None  # compatibility with old test fixture; never shared by requests
_session = ContextVar("demo_session", default=None)
_session_lock = Lock()
COOKIE = "reval_demo"
_SESSION_CLEANUP_AT = 0.0
_SESSION_TTL_SECONDS = 48 * 60 * 60  # cookie lifetime is 24h; retain a one-day safety margin
_SESSION_CLEANUP_INTERVAL = 60 * 60
_RATE_LOCK = Lock()
_RATE_HITS: dict[str, deque] = {}
_RATE_LIMITS = {
    "/api/risk/montecarlo": (3, 60),
    "/api/validate-csv": (20, 60),
    "POST": (120, 60),
}


def _rate_limit_retry_after(session_id: str, bucket: str, limit: int, window: int) -> int | None:
    """Soft per-demo-session rate limit; edge/proxy limits are still required in production."""
    now = time.monotonic()
    key = f"{session_id}:{bucket}"
    with _RATE_LOCK:
        hits = _RATE_HITS.setdefault(key, deque())
        while hits and now - hits[0] >= window:
            hits.popleft()
        if len(hits) >= limit:
            return max(1, int(window - (now - hits[0])))
        hits.append(now)
        # Bound memory if many short-lived demo sessions are created.
        if len(_RATE_HITS) > 10000:
            stale = [k for k, q in _RATE_HITS.items() if not q or now - q[-1] >= 2 * window]
            for k in stale:
                _RATE_HITS.pop(k, None)
        return None

def _security_headers(response, request: Request):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if request.url.scheme == "https" and os.getenv("REVAL_SECURE_COOKIE", "0") == "1":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

@app.middleware("http")
async def isolate_demo(request: Request, call_next):
    # No external login; random bearer cookie grants access only to this demo DB.
    if request.method == "POST":
        if request.headers.get("content-length", "").isdigit() and int(request.headers["content-length"]) > 512_000:
            return _security_headers(JSONResponse(status_code=413, content={"detail":"Ukuran request melebihi 512 KB"}), request)
        origin = request.headers.get("origin")
        if origin and origin != f"{request.url.scheme}://{request.headers.get('host')}":
            return _security_headers(JSONResponse(status_code=403, content={"detail":"Origin tidak diizinkan"}), request)
        raw = await request.body()
        if len(raw) > 512_000:
            return _security_headers(JSONResponse(status_code=413, content={"detail":"Ukuran request melebihi 512 KB"}), request)
    sid = request.cookies.get(COOKIE, "")
    fresh = not re.fullmatch(r"[0-9a-f]{48}", sid)
    if fresh: sid = secrets.token_hex(24)
    if request.method == "POST" and request.url.path.startswith("/api/"):
        bucket = request.url.path if request.url.path in _RATE_LIMITS else "POST"
        limit, window = _RATE_LIMITS[bucket]
        retry = _rate_limit_retry_after(sid, bucket, limit, window)
        if retry is not None:
            return _security_headers(JSONResponse(status_code=429, headers={"Retry-After": str(retry)}, content={"detail":"Batas permintaan sesi demonstrasi tercapai. Coba kembali setelah jeda."}), request)
    token = _session.set(sid)
    try:
        response = await call_next(request)
        secure_cookie = request.url.scheme == "https" or os.getenv("REVAL_SECURE_COOKIE", "0") == "1"
        if fresh and (request.url.path == "/" or request.url.path.startswith("/api/")):
            response.set_cookie(COOKIE, sid, httponly=True, samesite="strict", secure=secure_cookie, max_age=86400)
        return _security_headers(response, request)
    finally: _session.reset(token)

def led() -> Ledger:
    sid = _session.get()
    if sid is None: raise LedgerError("sesi demonstrasi tidak tersedia")
    default_db = Path("/tmp/reval_npk/ledger.db") if os.environ.get("VERCEL") else ROOT / "data" / "ledger.db"
    base = Path(os.environ.get("REVAL_DB", default_db))
    folder = base.parent / (base.stem + "_sessions")
    folder.mkdir(parents=True, exist_ok=True)
    global _SESSION_CLEANUP_AT
    with _session_lock:
        now = time.time()
        if now - _SESSION_CLEANUP_AT >= _SESSION_CLEANUP_INTERVAL:
            cutoff = now - _SESSION_TTL_SECONDS
            for stale in folder.glob("*.db"):
                try:
                    if stale.stat().st_mtime < cutoff:
                        # Remove SQLite sidecars together with the expired session DB.
                        stale.unlink(missing_ok=True)
                        Path(str(stale) + "-wal").unlink(missing_ok=True)
                        Path(str(stale) + "-shm").unlink(missing_ok=True)
                except FileNotFoundError:
                    pass
            _SESSION_CLEANUP_AT = now
        db_path = folder / (sid + ".db")
        db = Ledger(db_path)
        db.ensure_demo()
        # Touch the session DB on ledger activity so inactive sessions can be reclaimed.
        os.utime(db_path, None)
    return db

@app.exception_handler(RequestValidationError)
async def _request_invalid(_, e):
    return JSONResponse(status_code=422, content={"detail": "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())})

class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

@app.exception_handler(E.ValidationError)
async def _v(_, e): return JSONResponse(status_code=422, content=dict(error="validasi", detail=str(e)))
@app.exception_handler(LedgerError)
async def _l(_, e): return JSONResponse(status_code=409, content=dict(error="ledger", detail=str(e)))

class Calc(StrictInput):
    mass_t: float = 1.0; moisture: float = 0.0; mass_is_wet: bool = False
    conc: list[float] = [9, 1.2, 31.6]; unit: str = "kg/t"
    budget: list[float] = [10, 2, 20]; verified_return: list[float] = [0, 0, 0]; prior_balance: list[float] = [0, 0, 0]
class Inv(StrictInput):
    X: float = 1.754; conc: list[float] = [9, 1.2, 31.6]; budget: list[float] = [10, 2, 20]; balance: list[float] = [0, 0, 0]; delivery: float = 0.8
class Opt(StrictInput):
    delivery: float = 0.5; scenarios: list[list[float]] | None = None; budget: list[float] = [10, 2, 20]; cap: float = D.CAP
    route_caps: list[float] | None = None; target: float | None = None; balance: list[float] = [0, 0, 0]
class Sim(StrictInput):
    horizon: int = 30; delay: int = 7; delivery: float = 0.8; actual_scale: float = 1.0; conservative_scale: float = 1.0
    min_batch: float = 0.0; skip_small: bool = False; duplicate: bool = False; fail_rate: float = 0.0; seed: int = 0
class MC(StrictInput):
    n: int = 100000; seed: int = 2027
class ReqTx(StrictInput):
    plot_id: str = "DEMO-PLOT-01"; route: str; mass_t: float; destination: str = "lahan sumber"
class Ret(StrictInput):
    return_id: str; product_mass_t: float; conc: list[float]
    receipt_reference: str | None = None

@app.get("/api/health")
def health(): return {"status":"ok", "version":__version__}

@app.get("/api/meta")
def meta():
    return dict(version=__version__, numpy=np.__version__, scipy=scipy.__version__, classes=D.CLASSES, provenance=D.PROVENANCE, elements=D.ELEMENTS, routes=D.ROUTES,
                defaults=dict(cap=D.CAP, budget=D.BUDGET.tolist(), recovery=D.RECOVERY.tolist(), conc_box=D.bulungan_box().tolist(), prior=D.PRIOR_CONC.tolist()),
                pinned=(np.__version__ == "2.3.5" and scipy.__version__ == "1.17.0"))

@app.get("/api/datasets")
def datasets():
    lab, c = D.load_bulungan()
    return dict(bulungan=[dict(treatment=l, N=r[0], P=r[1], K=r[2], cls="Empirical data") for l, r in zip(lab, c.tolist())], pati=D.load_pati(),
                biochar_source=D.load_source_biochar(), note="Enam baris Bulungan adalah rata-rata perlakuan, bukan data individu. Dataset nasional per provinsi tidak tersedia dalam paket sehingga tidak dibuat.")

@app.post("/api/validate-csv")
def validate_csv(body: dict):
    raw = body.get("text", "")
    if not isinstance(raw, str) or len(raw) > 256_000: raise E.ValidationError("CSV harus teks maksimal 256 KB")
    try: rows = list(csv.DictReader(io.StringIO(raw), strict=True))
    except csv.Error: raise E.ValidationError("format CSV tidak valid")
    if len(rows) > 1000: raise E.ValidationError("CSV maksimal 1000 baris")
    if not rows: raise E.ValidationError("CSV kosong")
    need = {"N_kg_t_DM", "P_kg_t_DM", "K_kg_t_DM"}
    if not need <= set(rows[0]): raise E.ValidationError(f"kolom wajib: {sorted(need)}")
    try: conc = np.array([[float(r[k]) for k in ("N_kg_t_DM", "P_kg_t_DM", "K_kg_t_DM")] for r in rows])
    except (ValueError, TypeError, KeyError): raise E.ValidationError("CSV mengandung nilai kosong atau nonnumerik")
    for i, cc in enumerate(conc): E.vec(cc, f"baris {i + 1}")
    return dict(rows=len(rows), conc=conc.tolist(), warnings=E.design_range_warnings(conc.max(axis=0)))

@app.post("/api/balance")
def balance(b: Calc):
    conc = [E.to_kg_per_t(v, b.unit) for v in b.conc]
    M_dry = E.dry_mass(b.mass_t, b.moisture) if b.mass_is_wet else E.scalar(b.mass_t, "massa kering")
    r = E.mass_balance(M_dry, conc, b.budget, b.verified_return, b.prior_balance)
    return dict(dry_mass_t=M_dry, conc_kg_per_t=conc, warnings=E.design_range_warnings(conc), **r, classification="Simulation result — neraca massa skenario, bukan penilaian kesuburan tanah")

@app.get("/api/recovery")
def recovery(delivery: float = 0.8):
    return dict(table=E.recovery_table(delivery), source=E.recovery_matrix_from_source(), budget_note="P tidak diberi kredit (rasio >1 = anomali).")

@app.post("/api/inverse")
def inverse(b: Inv):
    r = D.RECOVERY; d = E.scalar(b.delivery, "fraksi kembali", 0, 1)
    return E.min_recovery(b.X, b.conc, b.budget, b.balance, max_effective=d * r.max(axis=0))

@app.post("/api/optimize")
def optimize(o: Opt):
    lab, c6 = D.load_bulungan(); sc = c6 if o.scenarios is None else o.scenarios
    lp = E.solve_allocation(sc, o.delivery, o.budget, o.cap, route_caps=o.route_caps, balance=o.balance, tie_break_export=True)
    sc = np.asarray(sc, float)
    g = LL.gate(o.delivery, B=np.array(o.budget), cap=o.cap, C=sc.max(axis=0), balance=o.balance, route_caps=o.route_caps) if lp["status"] == "optimal" else None
    nr = E.solve_allocation(sc, 0.0, o.budget, o.cap, route_caps=o.route_caps, balance=o.balance)
    out = dict(lp=lp, baseline_no_return=nr["total"], baseline_fixed_design=E.solve_allocation(sc, 0.5, o.budget, o.cap, route_caps=o.route_caps, balance=o.balance)["total"],
               ledger_gate=None if g is None else {k: v for k, v in g.items() if k != "log"},
               note="LP statis = rencana robust sekali jalan. Gate ledger = keputusan per pengiriman dari saldo aktual; throughput dapat sama tetapi algoritmanya berbeda.")
    if o.target is not None:
        E.scalar(o.target, "target")
        out["target"] = dict(requested=o.target, achievable=lp["total"], feasible=bool(o.target <= lp["total"] + 1e-9),
                             inverse=E.min_recovery(o.target, sc.max(axis=0), o.budget, o.balance, max_effective=o.delivery * D.RECOVERY.max(axis=0)))
    return out

@app.get("/api/risk/curve")
def curve(): return dict(by_return=E.allocation_vs_return(), classification="Simulation result")

@app.post("/api/risk/simulate")
def simulate(s: Sim):
    r = LL.simulate(s.horizon, s.delay, s.delivery, s.actual_scale, s.conservative_scale, s.min_batch, s.duplicate, s.skip_small, s.fail_rate, s.seed)
    return dict(result=r, classification="Simulation result (jadwal Red Team; bukan implementasi lapangan)" + ("; EKSTENSI kegagalan acak (bukan dari paket asli)" if s.fail_rate > 0 else ""))

@app.get("/api/risk/delay-grid")
def delay_grid(horizon: int = 30, delivery: float = 0.8):
    return [dict(delay=d, total=LL.simulate(horizon, d, delivery)["total"]) for d in (0, 1, 3, 7, 14, 21, 30, 45, 60)]

@app.post("/api/risk/montecarlo")
def montecarlo(m: MC):
    c = D.load_bulungan()[1]; pol = {"Robust lama (d=0,5, konsentrasi 8/1,2/16,5)": E.solve_allocation(D.PRIOR_CONC, .5)["allocation"],
                                     "Robust lokal (enam skenario, d=0,5)": E.solve_allocation(c, .5)["allocation"], "Tanpa pengembalian (d=0)": E.solve_allocation(c, 0)["allocation"]}
    return E.monte_carlo_policies(pol, c, n=m.n, seed=m.seed)

@app.get("/api/risk/sensitivity")
def sens(): return E.sensitivity()

@app.get("/api/risk/counterexamples")
def cex(): return LL.concurrency_counterexample()

@app.get("/api/reproduction")
def repro():
    out = {}
    for k in ["r14_mechanism", "r14_independent", "r14_synthesis", "r14_redteam"]:
        out[k] = json.loads((ROOT / "fixtures" / "original" / k / "results.json").read_text())
    return out

# ---- ledger ----
@app.get("/api/ledger/summary")
def l_sum(): return dict(summary=led().summary("DEMO-PLOT-01"), label="DEMONSTRASI — sesi terisolasi, bukan verifikasi fisik atau aktivitas petani/industri")
@app.get("/api/ledger/transactions")
def l_tx(): return dict(transactions=led().transactions("DEMO-PLOT-01"), returns=led().returns(), outstanding=len(led().outstanding_obligations("DEMO-PLOT-01")))
@app.get("/api/ledger/audit")
def l_audit(): return dict(audit=led().audit_trail(), chain=led().verify_chain())
@app.post("/api/ledger/request")
def l_req(r: ReqTx): return dict(id=led().request(r.plot_id, r.route, r.mass_t, destination=r.destination))
@app.post("/api/ledger/{tid}/approve")
def l_app(tid: str): return led().approve_reserve(tid)
@app.post("/api/ledger/{tid}/reject")
def l_rej(tid: str): led().reject(tid); return dict(ok=True)
@app.post("/api/ledger/{tid}/dispatch")
def l_dis(tid: str): led().dispatch(tid); return dict(ok=True)
@app.post("/api/ledger/{tid}/processing")
def l_pro(tid: str): led().advance(tid, "Processing"); return dict(ok=True)
@app.post("/api/ledger/{tid}/return-pending")
def l_rp(tid: str): led().advance(tid, "Return pending"); return dict(ok=True)
@app.post("/api/ledger/{tid}/return")
def l_ret(tid: str, r: Ret): led().record_return(tid, r.return_id, r.product_mass_t, r.conc, receipt_reference=r.receipt_reference); return dict(ok=True, verification="simulasi, bukan bukti fisik")
@app.post("/api/ledger/verify/{rid}")
def l_ver(rid: str): return {**led().verify_return(rid), "verification":"simulasi, bukan bukti fisik"}
@app.post("/api/ledger/reset-demo")
def l_reset(): led().reset_demo(); return dict(ok=True)

@app.get("/downloads/{name}")
def dl(name: str):
    allowed = {"bulungan_table3.csv": ROOT / "data" / "bulungan_table3.csv", "source_data.csv": ROOT / "data" / "source_data.csv", "pati_balance.csv": ROOT / "data" / "pati_balance.csv"}
    for k in ["r14_mechanism", "r14_independent", "r14_synthesis", "r14_redteam"]: allowed[f"{k}_results.json"] = ROOT / "fixtures" / "original" / k / "results.json"
    if name not in allowed: raise HTTPException(404)
    return FileResponse(allowed[name], filename=name)

app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
