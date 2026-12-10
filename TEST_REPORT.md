# Test report v0.4.0

## Lingkungan audit
- Python 3.13.5
- NumPy 2.3.5; SciPy 1.17.0
- FastAPI 0.128.2; Pydantic 2.13.5
- Playwright + Chromium system binary (`/usr/bin/chromium`)

## Hasil eksekusi
- `REVAL_CHROMIUM=/usr/bin/chromium python -m pytest -q --disable-warnings --ignore=tests/test_e2e.py`: **101 passed**.
  - **84 backend/unit/API/regression tests**.
  - **17 offline browser tests**.
- `node --check web/app.js`: lulus.
- `python -m compileall -q reval_npk`: lulus.
- Security middleware: header CSP/frame/referrer/permissions, `Cache-Control: no-store`, secure cookie HTTPS + HSTS, 429 per-session rate limit, serta header pada respons 403/413 diuji.
- `python competition_docs/make_offline_screenshots.py`: **20 screenshot berhasil dibuat** (10 desktop 1440 px + 10 mobile 390 px).
- `competition_docs/screenshots_v04/visual-audit.json`: 20 halaman, 0 horizontal overflow, 0 runtime/console error, satu H1 per halaman, seluruh logo pada halaman About berhasil dimuat.

## Cakupan offline browser tests
- Render seluruh 10 route.
- Responsif mobile 390 px tanpa overflow horizontal.
- Kalkulator menghitung ulang dan menolak input negatif.
- Ledger UI menolak permintaan di luar anggaran.
- Logo institusi termuat dan memiliki alt text.
- Skip link dan navigasi keyboard.
- Dasar aksesibilitas: lang dokumen, H1, label kontrol, nama tombol/tautan, alt gambar.
- Navigasi mobile horizontal-scroll dan sticky.

Offline browser harness memakai `page.set_content` dan Playwright route interception menuju FastAPI TestClient. Ini memverifikasi DOM, JavaScript, API, dan interaksi browser tanpa navigasi jaringan ke localhost.

## Tes HTTP-E2E lama
`tests/test_e2e.py` tetap tersedia untuk pengujian melalui server lokal sungguhan. Dalam sandbox audit, Chromium mengembalikan `net::ERR_BLOCKED_BY_ADMINISTRATOR` saat navigasi localhost; karena itu empat tes tersebut tidak dijalankan pada perhitungan 101 lulus. Jalankan di laptop Windows setelah server lokal hidup untuk menguji jalur jaringan browser sesungguhnya.

## Belum dilakukan
- Docker image build/run (Docker daemon tidak tersedia di lingkungan audit).
- Deployment publik, TLS, dan pengujian di domain publik.
- Rate limiting pada edge/proxy dan autentikasi produksi.
- Uji ledger multi-proses/multi-worker dan beban.
- Audit axe/screen reader penuh dan regresi visual berbasis piksel.
- Verifikasi fisik pengembalian material serta validasi agronomis lapangan.

## Update v0.5.0 — local final validation
104 passed (87 backend + 17 offline browser); 14/14 separate real HTTP smoke checks passed. Four direct browser HTTP tests failed at navigation due to sandbox policy, not counted as passes. Multi-process reservation/duplicate-credit and read-snapshot regressions passed. See FINAL_VALIDATION.md and raw logs. Docker not executed.
