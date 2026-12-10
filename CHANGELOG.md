# CHANGELOG

## v0.4.0 — Session hygiene & security hardening
- Security headers konsisten: CSP, frame deny, nosniff, referrer/permissions policy, COOP/CORP, API no-store.
- Cookie demo HttpOnly + SameSite Strict; Secure otomatis pada HTTPS dan HSTS saat konfigurasi HTTPS aktif.
- Rate limit lunak per sesi: Monte Carlo 3/menit, CSV 20/menit, POST API lainnya 120/menit; edge rate limiting tetap wajib untuk produksi.
- 101 tes lulus: 84 backend + 17 browser offline.
- Belum dideploy; bukan layanan produksi multi-pengguna.

## v0.3.0 — Visual QA & deployment hardening
- Perbaikan judul panjang pada mobile dan navigasi mobile sticky horizontal-scroll.
- Grid mekanisme mobile 2 × 2; layout logo lebih adaptif.
- Offline browser harness dan 17 browser tests: seluruh 10 route, mobile overflow, kalkulator, ledger, logo, keyboard, dan pemeriksaan semantik dasar.
- 20 screenshot aktual (10 desktop + 10 mobile), visual audit JSON, tanpa console error dan tanpa overflow horizontal.
- Cleanup SQLite session demo tidak aktif lebih dari 48 jam; file WAL/SHM ikut dibersihkan; sesi aktif disentuh saat aktivitas ledger.
- 97 tes lulus pada lingkungan audit (80 backend + 17 offline browser).
- Docker dan deployment publik tetap belum diuji/dilakukan.

## v0.2.0 — Independent remediation
- Gate menerima saldo awal dan kapasitas jalur; baseline fixed memakai input yang sebanding.
- Validasi CSV, dimensi, skala, seed, jumlah iterasi dan ukuran request; status 422 untuk input invalid.
- Isolasi sesi demonstrasi menggunakan cookie acak dan database per sesi; reset terisolasi.
- Tie-break ekspor dahulu untuk LP API tanpa pengembalian (fixture asli dipertahankan).
- UI terang, visual anggaran, timeline dan input optimasi kustom; label verifikasi demonstrasi.
- 79 tes backend lulus, browser belum dapat diverifikasi; belum siap deployment publik.

## v0.1.0 — 10 Desember 2026
- Audit paket reproduksi; reproduksi byte-identik pada NumPy 2.3.5/SciPy 1.17.0.
- Engine 01–05, 07, port skrip asli, regresi presisi penuh terhadap `results.json`.
- Verified Nutrient Ledger SQLite (reservasi, kredit terverifikasi, audit berantai-hash).
- Antarmuka 10 halaman; diagram arsitektur dan alir.

## v0.5.0
- Consistent SQLite snapshot for ledger summaries, regression with an interleaved dispatch.
- Four-process reservation and duplicate-credit tests; 104 tests pass.
- Real HTTP smoke test (14 checks), separate from offline browser tests.
- Runtime dependency pins, non-root Dockerfile with health check, Compose local deployment. Docker build/run not verified.
