"""Verified Nutrient Ledger — SQLite, transaksi atomik (BEGIN IMMEDIATE), audit trail berantai-hash.
Semua data di sini adalah data operasi; skenario bawaan diberi label DEMONSTRASI, bukan aktivitas nyata.
"""
from __future__ import annotations
import hashlib, json, os, sqlite3, time, uuid
from pathlib import Path
import numpy as np
from . import data as D
from .engine import ValidationError, scalar, vec
from .ledger_logic import x_max

STATUSES = ["Requested", "Approved", "Reserved", "Dispatched", "Processing", "Return pending", "Returned", "Verified", "Rejected"]
FLOW = {"Requested": ["Reserved", "Rejected"], "Reserved": ["Dispatched", "Rejected"], "Dispatched": ["Processing"],
        "Processing": ["Return pending"], "Return pending": ["Returned"], "Returned": ["Verified"], "Verified": [], "Rejected": []}
SCHEMA = """
CREATE TABLE IF NOT EXISTS plots(id TEXT PRIMARY KEY, name TEXT, demo INTEGER NOT NULL, cap_t REAL NOT NULL,
  b_n REAL,b_p REAL,b_k REAL, c_n REAL,c_p REAL,c_k REAL, created REAL);
CREATE TABLE IF NOT EXISTS tx(id TEXT PRIMARY KEY, plot_id TEXT NOT NULL REFERENCES plots(id), batch_id TEXT NOT NULL, route TEXT NOT NULL,
  mass_t REAL NOT NULL CHECK(mass_t>0), status TEXT NOT NULL, res_n REAL DEFAULT 0,res_p REAL DEFAULT 0,res_k REAL DEFAULT 0,
  deb_n REAL DEFAULT 0,deb_p REAL DEFAULT 0,deb_k REAL DEFAULT 0, destination TEXT, reason TEXT, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS returns(id TEXT PRIMARY KEY, tx_id TEXT NOT NULL REFERENCES tx(id), product_mass_t REAL NOT NULL, c_n REAL,c_p REAL,c_k REAL,
  cred_n REAL DEFAULT 0,cred_p REAL DEFAULT 0,cred_k REAL DEFAULT 0, verified INTEGER DEFAULT 0, ts REAL);
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, tx_id TEXT, event TEXT, detail TEXT, prev TEXT, hash TEXT);
"""


import re as _re
_ID = _re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _ident(v, name):
    if not isinstance(v, str) or not _ID.match(v): raise ValidationError(f"{name}: hanya huruf, angka, titik, garis (1-64 karakter)")
    return v


class LedgerError(Exception):
    """Operasi ditolak (fail-closed). Tidak ada perubahan keadaan yang tersimpan."""


class Ledger:
    def __init__(self, path=None):
        self.path = str(path or os.environ.get("REVAL_DB") or Path(__file__).resolve().parent.parent / "data" / "ledger.db")
        c = self._conn(); c.executescript(SCHEMA); c.close()

    def _conn(self):
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None); c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA journal_mode=WAL"); return c

    class _Tx:
        def __init__(s, led): s.led = led
        def __enter__(s):
            s.c = s.led._conn(); s.c.execute("BEGIN IMMEDIATE"); return s.c
        def __exit__(s, et, ev, tb):
            try:
                s.c.execute("COMMIT" if et is None else "ROLLBACK")
            finally:
                s.c.close()
            return False

    def tx(self): return Ledger._Tx(self)

    # ---- util ----
    @staticmethod
    def _audit(c, tx_id, event, detail):
        prev = c.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone(); prev = prev["hash"] if prev else "GENESIS"
        ts = time.time(); body = json.dumps(detail, sort_keys=True)
        h = hashlib.sha256(f"{prev}|{ts}|{tx_id}|{event}|{body}".encode()).hexdigest()
        c.execute("INSERT INTO audit(ts,tx_id,event,detail,prev,hash) VALUES(?,?,?,?,?,?)", (ts, tx_id, event, body, prev, h))

    @staticmethod
    def _plot(c, pid):
        p = c.execute("SELECT * FROM plots WHERE id=?", (pid,)).fetchone()
        if not p: raise LedgerError(f"plot {pid} tidak ada")
        return p

    @staticmethod
    def balances(c, pid):
        p = Ledger._plot(c, pid); z = lambda q: np.array([r or 0.0 for r in c.execute(q, (pid,)).fetchone()], float)
        debit = z("SELECT SUM(deb_n),SUM(deb_p),SUM(deb_k) FROM tx WHERE plot_id=? AND status NOT IN ('Requested','Reserved','Rejected')")
        credit = z("SELECT SUM(cred_n),SUM(cred_p),SUM(cred_k) FROM returns WHERE verified=1 AND tx_id IN (SELECT id FROM tx WHERE plot_id=?)")
        reserved = z("SELECT SUM(res_n),SUM(res_p),SUM(res_k) FROM tx WHERE plot_id=? AND status='Reserved'")
        used_t = c.execute("SELECT COALESCE(SUM(mass_t),0) FROM tx WHERE plot_id=? AND status NOT IN ('Requested','Rejected')", (pid,)).fetchone()[0]
        B = np.array([p["b_n"], p["b_p"], p["b_k"]]); cp = np.array([p["c_n"], p["c_p"], p["c_k"]])
        D_ = debit - credit
        return dict(B=B, cplus=cp, gross_export=debit, verified_return=credit, D=D_, reserved=reserved, remaining=B - D_ - reserved,
                    available_t=float(p["cap_t"] - used_t), cap_t=float(p["cap_t"]))

    # ---- plot ----
    def create_plot(self, pid, name, budget=None, cplus=None, cap_t=None, demo=False):
        _ident(pid, "plot_id")
        B = vec(D.BUDGET if budget is None else budget, "anggaran"); cp = vec(D.bulungan_box() if cplus is None else cplus, "c+", allow_zero=False)
        cap = scalar(D.CAP if cap_t is None else cap_t, "potensi")
        with self.tx() as c:
            if c.execute("SELECT 1 FROM plots WHERE id=?", (pid,)).fetchone(): raise LedgerError("ID plot sudah ada")
            c.execute("INSERT INTO plots VALUES(?,?,?,?,?,?,?,?,?,?,?)", (pid, name, int(demo), cap, *B, *cp, time.time()))
            self._audit(c, None, "plot_created", dict(plot=pid, demo=bool(demo)))
        return pid

    # ---- alur transaksi ----
    def request(self, plot_id, route, mass_t, batch_id=None, destination="lahan sumber"):
        if route not in D.ROUTES: raise ValidationError(f"jalur tidak dikenal: {route}")
        if batch_id is not None: _ident(batch_id, "batch_id")
        if destination is not None and (len(destination) > 120 or any(ch in destination for ch in '<>"')): raise ValidationError("tujuan pengembalian tidak valid")
        m = scalar(mass_t, "massa", 0, allow_lo=False); tid = "TX-" + uuid.uuid4().hex[:10].upper()
        with self.tx() as c:
            self._plot(c, plot_id); now = time.time()
            c.execute("INSERT INTO tx(id,plot_id,batch_id,route,mass_t,status,destination,created,updated) VALUES(?,?,?,?,?,?,?,?,?)",
                      (tid, plot_id, batch_id or "BATCH-" + tid[3:], route, m, "Requested", destination, now, now))
            self._audit(c, tid, "requested", dict(plot=plot_id, route=route, mass_t=m))
        return tid

    def _get(self, c, tid):
        t = c.execute("SELECT * FROM tx WHERE id=?", (tid,)).fetchone()
        if not t: raise LedgerError(f"transaksi {tid} tidak ada")
        return t

    def _move(self, c, t, new, **cols):
        if new not in FLOW[t["status"]]: raise LedgerError(f"transisi {t['status']} → {new} tidak diizinkan")
        sets = ",".join(f"{k}=?" for k in cols); vals = list(cols.values())
        c.execute(f"UPDATE tx SET status=?,updated=?{',' + sets if sets else ''} WHERE id=?", [new, time.time(), *vals, t["id"]])

    def approve_reserve(self, tid):
        """Cek (7) terhadap saldo + reservasi lalu cadangkan anggaran, atomik. Gagal -> Rejected dengan alasan; pengambilan ditahan."""
        with self.tx() as c:
            t = self._get(c, tid)
            if t["status"] != "Requested": raise LedgerError(f"status {t['status']}: bukan Requested")
            b = self.balances(c, t["plot_id"])
            try:
                xm = x_max(b["B"], b["D"] + b["reserved"], b["cplus"], b["available_t"])
            except ValidationError as e:
                xm, why = 0.0, str(e)
            else:
                why = None
            if why or t["mass_t"] > xm + 1e-12:
                reason = why or f"massa {t['mass_t']:.4f} t > kapasitas {xm:.4f} t (saldo+reservasi); pengambilan tambahan ditahan"
                self._move(c, t, "Rejected", reason=reason); self._audit(c, tid, "rejected", dict(reason=reason, x_max=xm, before=b["remaining"].tolist()))
                return dict(status="Rejected", reason=reason, x_max=xm)
            # Use the same per-route limits as the default optimization scenario.
            j = D.ROUTES.index(t["route"]); route_limit = b["cap_t"] if j == 0 else b["cap_t"] / 2
            allocated = c.execute("SELECT COALESCE(SUM(mass_t),0) FROM tx WHERE plot_id=? AND route=? AND status NOT IN ('Requested','Rejected')", (t["plot_id"], t["route"])).fetchone()[0]
            if allocated + t["mass_t"] > route_limit + 1e-12:
                reason = "Kapasitas jalur pengolahan terlampaui; pengambilan ditahan"
                self._move(c, t, "Rejected", reason=reason); self._audit(c, tid, "rejected", dict(reason=reason))
                return dict(status="Rejected", reason=reason, x_max=min(xm, max(0.0, route_limit - allocated)))
            res = t["mass_t"] * b["cplus"]
            self._audit(c, tid, "approved", dict(x_max=xm, mass_t=t["mass_t"], before=b["remaining"].tolist()))
            self._move(c, t, "Reserved", res_n=res[0], res_p=res[1], res_k=res[2])
            self._audit(c, tid, "reserved", dict(reserved=res.tolist(), after=(b["remaining"] - res).tolist()))
            return dict(status="Reserved", x_max=xm, reserved=res.tolist())

    def reject(self, tid, reason="ditolak operator"):
        with self.tx() as c:
            t = self._get(c, tid); self._move(c, t, "Rejected", reason=reason, res_n=0, res_p=0, res_k=0); self._audit(c, tid, "rejected", dict(reason=reason))

    def dispatch(self, tid):
        """Reservasi -> beban (debit) resmi pada saldo ekspor D."""
        with self.tx() as c:
            t = self._get(c, tid)
            self._move(c, t, "Dispatched", deb_n=t["res_n"], deb_p=t["res_p"], deb_k=t["res_k"], res_n=0, res_p=0, res_k=0)
            self._audit(c, tid, "dispatched", dict(debit=[t["res_n"], t["res_p"], t["res_k"]]))

    def advance(self, tid, new):
        if new not in ("Processing", "Return pending"): raise LedgerError("gunakan metode khusus")
        with self.tx() as c:
            t = self._get(c, tid); self._move(c, t, new); self._audit(c, tid, new.lower().replace(" ", "_"), {})

    def record_return(self, tid, return_id, product_mass_t, conc, receipt_reference=None):
        if receipt_reference is not None: _ident(receipt_reference, "referensi penerimaan demo")
        _ident(return_id, "return_id"); m = scalar(product_mass_t, "massa produk", 0, allow_lo=False); cc = vec(conc, "konsentrasi produk")
        with self.tx() as c:
            t = self._get(c, tid)
            if c.execute("SELECT 1 FROM returns WHERE id=?", (return_id,)).fetchone(): raise LedgerError("ID pengembalian sudah dipakai (duplikat ditolak)")
            self._move(c, t, "Returned")
            c.execute("INSERT INTO returns(id,tx_id,product_mass_t,c_n,c_p,c_k,ts) VALUES(?,?,?,?,?,?,?)", (return_id, tid, m, *cc, time.time()))
            self._audit(c, tid, "return_recorded", dict(return_id=return_id, product_mass_t=m, conc=cc.tolist(), receipt_reference=receipt_reference, verification_mode="demo_only"))

    def verify_return(self, return_id):
        """Kredit = massa unsur terukur, dibatasi (i) debit transaksi asal dan (ii) hanya unsur berpemulihan terbukti (P/ekspor = 0)."""
        with self.tx() as c:
            r = c.execute("SELECT * FROM returns WHERE id=?", (return_id,)).fetchone()
            if not r: raise LedgerError("pengembalian tidak ada")
            if r["verified"]: raise LedgerError("kredit sudah diberikan; duplikat ditolak")
            t = self._get(c, r["tx_id"]); j = D.ROUTES.index(t["route"])
            measured = r["product_mass_t"] * np.array([r["c_n"], r["c_p"], r["c_k"]])
            origin = np.array([t["deb_n"], t["deb_p"], t["deb_k"]])
            allowed = np.where(D.RECOVERY[j] > 0, origin * D.RECOVERY[j], 0.0)       # batas fisik: pemulihan tercatat per jalur
            credit = np.minimum(measured, allowed)
            self._move(c, t, "Verified")
            c.execute("UPDATE returns SET verified=1,cred_n=?,cred_p=?,cred_k=? WHERE id=?", (*credit, return_id))
            self._audit(c, t["id"], "verified", dict(return_id=return_id, measured=measured.tolist(), credited=credit.tolist(), clipped=bool(np.any(measured > credit + 1e-12))))
            return dict(measured=measured.tolist(), credited=credit.tolist(), clipped=bool(np.any(measured > credit + 1e-12)))

    # ---- baca ----
    def summary(self, plot_id):
        c = self._conn()
        try:
            # All SELECTs must observe the same committed SQLite snapshot.
            c.execute("BEGIN")
            b = self.balances(c, plot_id); cnt = {s: n for s, n in c.execute("SELECT status,COUNT(*) FROM tx WHERE plot_id=? GROUP BY status", (plot_id,))}
            with np.errstate(divide="ignore", invalid="ignore"):
                cap_i = (b["B"] - b["D"] - b["reserved"]) / b["cplus"]
            pending = c.execute("SELECT COALESCE(SUM(deb_n),0),COALESCE(SUM(deb_p),0),COALESCE(SUM(deb_k),0) FROM tx WHERE plot_id=? AND status IN ('Dispatched','Processing','Return pending','Returned')", (plot_id,)).fetchone()
            p = self._plot(c, plot_id)
            return dict(plot=dict(id=p["id"], name=p["name"], demo=bool(p["demo"])), budget=b["B"].tolist(), gross_export=b["gross_export"].tolist(),
                        verified_return=b["verified_return"].tolist(), net_export=b["D"].tolist(), reserved=b["reserved"].tolist(), remaining=b["remaining"].tolist(),
                        pending_return_exposure=list(map(float, pending)), available_t=b["available_t"], x_max=float(max(0, min(b["available_t"], cap_i.min()))),
                        binding=D.ELEMENTS[int(np.argmin(cap_i))], status_counts=cnt, cplus=b["cplus"].tolist())
        finally: c.close()

    def transactions(self, plot_id=None):
        c = self._conn()
        try:
            q = "SELECT * FROM tx" + (" WHERE plot_id=?" if plot_id else "") + " ORDER BY created"
            return [dict(r) for r in c.execute(q, (plot_id,) if plot_id else ())]
        finally: c.close()

    def returns(self):
        c = self._conn()
        try: return [dict(r) for r in c.execute("SELECT * FROM returns ORDER BY ts")]
        finally: c.close()

    def audit_trail(self, tx_id=None):
        c = self._conn()
        try:
            q = "SELECT * FROM audit" + (" WHERE tx_id=?" if tx_id else "") + " ORDER BY seq"
            return [dict(r) for r in c.execute(q, (tx_id,) if tx_id else ())]
        finally: c.close()

    def verify_chain(self):
        c = self._conn()
        try:
            prev = "GENESIS"
            for r in c.execute("SELECT * FROM audit ORDER BY seq"):
                h = hashlib.sha256(f"{prev}|{r['ts']}|{r['tx_id']}|{r['event']}|{r['detail']}".encode()).hexdigest()
                if r["prev"] != prev or r["hash"] != h: return dict(ok=False, broken_at=r["seq"])
                prev = r["hash"]
            return dict(ok=True)
        finally: c.close()

    def outstanding_obligations(self, plot_id):
        return [t for t in self.transactions(plot_id) if t["status"] in ("Dispatched", "Processing", "Return pending", "Returned")]

    def ensure_demo(self):
        c = self._conn()
        try: ex = c.execute("SELECT 1 FROM plots WHERE id='DEMO-PLOT-01'").fetchone()
        finally: c.close()
        if not ex:
            try: self.create_plot("DEMO-PLOT-01", "DEMONSTRASI — plot fiktif (bukan aktivitas petani/industri)", demo=True)
            except LedgerError:
                # Another worker initialized the same session first.
                pass
        return "DEMO-PLOT-01"

    def reset_demo(self):
        with self.tx() as c:
            c.execute("DELETE FROM returns WHERE tx_id IN (SELECT id FROM tx WHERE plot_id='DEMO-PLOT-01')"); c.execute("DELETE FROM tx WHERE plot_id='DEMO-PLOT-01'")
            self._audit(c, None, "demo_reset", {})
