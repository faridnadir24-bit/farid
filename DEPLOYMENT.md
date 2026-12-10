# DEPLOYMENT

**Status: BELUM dideploy.** URL publik dan QR code belum ada dan tidak dibuat.

## Lokal
```bash
python -m venv .venv
# aktifkan venv sesuai OS
pip install -r requirements.txt
uvicorn reval_npk.api:app --host 127.0.0.1 --port 8000
```
Buka `http://127.0.0.1:8000`.

## Docker
```bash
docker build -t reval-npk .
docker run -p 8000:8000 -v reval-data:/data -e REVAL_SECURE_COOKIE=1 reval-npk
```
Dockerfile disiapkan, tetapi image belum dibuild atau dijalankan karena Docker daemon tidak tersedia pada lingkungan audit.

## Layanan PaaS (mis. Render/Fly.io/Railway)
Service web Python: build `pip install -r requirements.txt`; start `uvicorn reval_npk.api:app --host 0.0.0.0 --port $PORT`; pasang disk persisten dan set `REVAL_DB` ke path disk tersebut. Frontend dilayani oleh proses yang sama.

## Prasyarat sebelum publik
- Middleware v0.4.0 menambahkan CSP, frame deny, nosniff, referrer/permissions policy, COOP/CORP, dan `Cache-Control: no-store` pada API.
- Rate limit lunak per cookie sesi: Monte Carlo 3/menit, CSV 20/menit, POST API lain 120/menit. Ini bukan proteksi distributed; tetap pasang rate limit edge/proxy.
- Gunakan HTTPS dan set `REVAL_SECURE_COOKIE=1` (cookie juga otomatis Secure bila aplikasi melihat skema HTTPS).
- Pastikan reverse proxy mengatur host/skema dengan benar; uji pemeriksaan Origin.
- Tambahkan rate limit/kuota di edge atau reverse proxy, terutama `/api/risk/montecarlo`, `/api/validate-csv`, dan endpoint POST ledger.
- Pertimbangkan autentikasi dan peran jika data tidak lagi sekadar demonstrasi publik.
- Gunakan persistent disk untuk SQLite. Sesi demo tidak aktif lebih dari 48 jam dibersihkan saat siklus cleanup; tetap pantau kapasitas disk.
- Jangan menganggap cookie sesi sebagai login atau bukti identitas.
- Jangan memasukkan data petani/lahan nyata sebelum kebijakan privasi, akses, backup, dan keamanan data ditetapkan.
- Uji multi-worker atau gunakan database server yang sesuai jika concurrency lintas proses diperlukan.
- Build Docker, uji health check, backup/restore, dan uji beban sebelum produksi.

## Verifikasi setelah deploy
1. Buka `/api/health` dan `/api/meta` (pastikan versi dan pinned dependency sesuai).
2. Jalankan regresi lokal serta `pytest tests/test_api.py`.
3. Jalankan screenshot aktual: `REVAL_URL=<url> python competition_docs/make_screenshots.py` setelah skrip tersebut disesuaikan untuk lingkungan host target.
4. Jalankan `competition_docs/make_offline_screenshots.py` untuk visual QA offline.
5. Hanya setelah URL publik benar-benar dapat dibuka, buat QR code.

## Batas klaim
Ledger adalah demonstrasi sesi terisolasi, bukan autentikasi produksi atau verifikasi fisik. Semua angka adalah data sumber atau skenario komputasi; belum ada validasi agronomis/lapangan.

## v0.5.0 deployment gate (supersedes earlier Docker example)
Local Docker demo: `docker compose up --build` then `http://127.0.0.1:8000/api/health`. The compose port is intentionally bound to loopback and cookie Secure is disabled for HTTP local. For a public HTTPS reverse proxy set `REVAL_SECURE_COOKIE=1`, ensure trusted proxy reports HTTPS and correct Host, and configure external rate limiting. Keep a single worker and replica; do not use multiple processes for API serving merely because the database concurrency tests passed. Use writable named volume `/data` owned by runtime user `reval`; for bind mounts configure owner permissions explicitly. PaaS install command `pip install -r requirements-runtime.txt`; start `uvicorn reval_npk.api:app --host 0.0.0.0 --port $PORT --workers 1`. Check persistent volume and env var `REVAL_DB` before launch. No public deployment was performed. Docker build/run still requires local execution.
