# REVAL-NPK — Return-Verified Allocation under NPK Constraints

Prototipe sistem pendukung keputusan ilmiah untuk esai **GOLDEN QUILL 2027** (Subtema Lingkungan, Energi Terbarukan dan Ekonomi Sirkular).

Tim: Farid Nadir Amrulloh (STT Wastukancana) dan Muhamad Daffa Amrulloh (Politeknik Bhakti Asih).

> **Status v0.5.0:** 104 tes lulus (87 backend + 17 browser offline), 14 pemeriksaan HTTP lokal lulus; empat tes browser HTTP langsung terblokir sandbox. Docker disiapkan tetapi belum dijalankan; belum ada URL publik. Lihat FINAL_VALIDATION.md untuk bukti dan keterbatasan. Semua hasil adalah skenario komputasi, bukan hasil lapangan.

## Menjalankan
```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn reval_npk.api:app --host 127.0.0.1 --port 8000
pytest
```
Buka `http://127.0.0.1:8000`. Basis data ledger: file SQLite terpisah per cookie sesi di `data/ledger_sessions/` (lokasi dasar dapat diubah dengan `REVAL_DB`). Sesi demo yang tidak aktif lebih dari 48 jam dibersihkan saat siklus cleanup berikutnya. Rate limit lunak per sesi: Monte Carlo 3/menit, validasi CSV 20/menit, POST API lainnya 120/menit; ini bukan pengganti rate limit edge/proxy. Reset hanya memengaruhi sesi sendiri. Plot `DEMO-PLOT-01` adalah demonstrasi, bukan aktivitas petani/industri.

## Windows (PowerShell)

Gunakan Python 3.13 64-bit:
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn reval_npk.api:app --host 127.0.0.1 --port 8000
```
Atau jalankan `JALANKAN_WINDOWS.bat` dari folder proyek. Buka `http://127.0.0.1:8000`. Tidak perlu Node.js.

## Browser tests & screenshot

Jika Chromium tersedia:
```powershell
$env:REVAL_CHROMIUM="C:\path\to\chrome.exe"
python -m pytest -q tests/test_e2e_offline.py
python competition_docs/make_offline_screenshots.py
```
`test_e2e_offline.py` dan `make_offline_screenshots.py` menggunakan Playwright `set_content` + FastAPI TestClient dengan API yang diintersepsi; tidak perlu browser menavigasi ke localhost. Empat tes HTTP-E2E lama di `tests/test_e2e.py` tetap tersedia untuk lingkungan yang mengizinkan navigasi browser ke server lokal.

## Isi
| Jalur | Isi |
|---|---|
| `reval_npk/engine.py` | Engine 01–05, 07 (neraca, pemulihan, inverse recovery, LP robust HiGHS, Monte Carlo, sensitivitas) |
| `reval_npk/ledger_logic.py` | Persamaan (7), gate bertahap, simulasi Red Team |
| `reval_npk/ledger.py` | Verified Nutrient Ledger (SQLite, reservasi, kredit terverifikasi, audit berantai-hash) |
| `reval_npk/api.py` | FastAPI, validasi request, isolasi sesi, cleanup sesi demo |
| `web/` | Antarmuka 10 halaman (HTML/JS/SVG tanpa dependensi eksternal) |
| `reference/` | Empat skrip asli dan README asli, tidak diubah |
| `fixtures/original/` | `results.json` asli — fixture regresi presisi penuh |
| `competition_docs/screenshots_v04/` | 20 screenshot aktual v0.4.0 dan `visual-audit.json` |

## Dokumen
`SCIENTIFIC_VALIDATION.md` · `DATA_PROVENANCE.md` · `ARCHITECTURE.md` · `TEST_REPORT.md` · `AUDIT_REPORT.md` · `SECURITY.md` · `DEPLOYMENT.md` · `CHANGELOG.md`.

## Batas klaim
Neraca massa unsur ≠ penilaian kesuburan tanah. Pemulihan unsur ≠ ketersediaan hara bagi tanaman. Potensi pengumpulan ≠ kapasitas ekologis. Simulasi ≠ implementasi lapangan. Tidak ada jaminan keuntungan ekonomi maupun klaim pengurangan emisi. Anggaran NPK 10/2/20 kg/ha adalah parameter skenario, bukan ambang aman agronomis. Ledger adalah demonstrasi, bukan verifikasi fisik atau autentikasi pengguna produksi.
