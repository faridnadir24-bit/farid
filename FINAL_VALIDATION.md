# REVAL-NPK v0.5.0 — Final prototype validation (local)

## Verified results
- Baseline v0.4.0: 101 tests passed (84 backend, 17 offline browser).
- v0.5.0: 104 tests passed (87 backend, 17 offline browser) with Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0, FastAPI 0.128.2; see `competition_docs/pytest_v05.txt`.
- Real Uvicorn TCP/HTTP loopback smoke: 14/14 checks passed; see `competition_docs/http_smoke_v05.txt` and runnable script.
- Four-process SQLite tests: eight requests of 0.3 t/ha produce two reservations and six rejections; K reserved 18.96 kg/ha of 20. Four concurrent verification attempts on the same return allow exactly one credit. Hash chain remains valid. Tests exercise separate OS processes sharing one ledger database, not a multi-worker deployment of the complete web application.
- Fixed inconsistent ledger summary reads: explicit SQLite read transaction ensures all queries see the same committed snapshot; deterministic interleaving regression verifies pre/post-dispatch consistency.
- Scientific data, fixtures and research files unchanged from v0.4.0; manifest in `competition_docs/research_integrity_v05.txt`.
- JavaScript syntax and Python compilation passed. UI source unchanged; screenshots v0.4.0 are historical evidence of that same UI, not a new public-site capture.

## Remaining gates
- 4/4 direct-network Chromium E2E tests blocked by `net::ERR_BLOCKED_BY_ADMINISTRATOR` in sandbox; not counted as passes. Log in `competition_docs/pytest_v05_browser_http.txt`. The 17 offline browser tests intercept API requests; the independent 14 HTTP checks use real sockets without Chromium.
- Dockerfile now uses pinned direct runtime dependencies, non-root runtime, writable named volume, health check, and one worker. Compose configuration supplied. Docker daemon unavailable here: build/run/health check in container unverified. Direct pins are not a full transitive lockfile or security certification.
- Deploy exactly one worker/replica with persistent writable storage for this demo; rate limiting and cleanup are per-process, not distributed. Multi-process ledger tests do not validate distributed API/session cleanup. Edge-level limits and HTTPS are necessary before public access. No public URL, TLS, QR code, or external load-test evidence yet. No production authentication or real user data.
- Test on Windows and hosted instance before capturing appendices M–N. No physical receipt verification or agronomic field validation. Research/essay source unchanged.

## Repeat
```
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m pytest -q --ignore=tests/test_e2e.py
python competition_docs/http_smoke.py
python -m pytest -q tests/test_e2e.py
```
Set `REVAL_CHROMIUM` if using a system Chromium. For deployment follow DEPLOYMENT.md and verify actual HTTP health endpoint. Never label a blocked test a pass.
