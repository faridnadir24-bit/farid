# Audit report v0.4.0 — visual QA, session hygiene & security hardening

## Perbaikan v0.2 → v0.4
| Temuan | Status | Bukti |
|---|---|---|
| Judul panjang menyebabkan overflow mobile | Diperbaiki dengan wrapping aman dan ukuran judul mobile | 10 route mobile, scrollWidth = clientWidth |
| Navigasi mobile terlalu tinggi karena link membungkus banyak baris | Diubah menjadi sticky horizontal-scroll navigation | 17 browser tests |
| Mekanisme 4 tahap terlalu sempit pada mobile | Grid mobile 2 × 2 | Screenshot mobile v0.3 |
| Logo tim tidak teruji pemuatannya | Dua logo asli dimuat dan alt text diperiksa | `test_about_logos_load_and_have_alt_text` |
| Tidak ada browser test yang dapat berjalan di sandbox dengan localhost diblokir | Ditambahkan offline browser harness memakai `page.set_content` + FastAPI TestClient | `tests/test_e2e_offline.py` |
| File SQLite sesi demo dapat tertinggal tanpa batas | Cleanup DB sesi tidak aktif >48 jam, sidecar WAL/SHM ikut dihapus; DB disentuh saat sesi aktif | `test_expired_demo_session_files_are_reclaimed` |
| Endpoint komputasi dapat dipanggil berulang tanpa jeda | Rate limit lunak per sesi: Monte Carlo 3/menit; CSV 20/menit; POST lain 120/menit | `test_monte_carlo_per_session_rate_limit` |
| Respons belum memiliki header keamanan konsisten | CSP, frame deny, nosniff, referrer, permissions, COOP/CORP, no-store API, secure cookie HTTPS + HSTS | `test_security_headers_and_api_no_store`, `test_security_headers_apply_to_rejections`, `test_https_sets_secure_cookie_and_hsts` |

## Hasil QA visual
- 10 route desktop pada viewport 1440 px.
- 10 route mobile pada viewport 390 px.
- 20 screenshot berhasil dibuat.
- 0 runtime/console error pada render screenshot.
- 0 horizontal overflow pada seluruh route mobile.
- Satu H1 per halaman; seluruh kontrol yang diperiksa memiliki label/nama; logo mempunyai alt text.

Bukti: `competition_docs/screenshots_v04/` dan `visual-audit.json`.

## Status pengujian
101 tes lulus: 84 backend/unit/API/regression + 17 browser offline. Empat tes HTTP-E2E lama tidak dijalankan dalam sandbox karena Chromium memblokir navigasi ke localhost; tes tersebut tetap ada untuk verifikasi pada laptop/host lokal.

## Risiko yang masih terbuka
1. **Belum siap sebagai layanan produksi multi-pengguna.** Tidak ada autentikasi/otorisasi akun, rate limit edge, atau manajemen peran. Rate limit saat ini bersifat lunak per cookie sesi dan dapat dilewati dengan membuat sesi baru. Cookie sesi demo bukan identitas pengguna.
2. **Ledger masih demonstrasi.** Referensi penerimaan hanya metadata input; bukan bukti fisik bahwa produk benar-benar diaplikasikan di lahan.
3. **Docker belum dibuild** karena Docker daemon tidak tersedia.
4. **Belum dideploy publik.** TLS, secure cookie, persistent volume, proxy, dan health check penyimpanan belum diuji pada host target.
5. Ledger diuji untuk konkurensi multi-thread satu proses; multi-proses/multi-worker belum divalidasi.
6. Belum ada audit axe/screen reader, visual regression pixel, atau browser lintas vendor.
7. Koefisien pemulihan masih proksi literatur luar negeri; anggaran nutrien skenario; belum ada validasi agronomis/lapangan.
8. Kredit P konservatif tetap nol karena anomali basis massa pada data proksi.
9. Tie-break LP degeneratif bergantung solver/versi; fixture asli dipertahankan.

## Keputusan
**Layak untuk demonstrasi lokal dan dokumentasi kompetisi sebagai prototipe komputasional. Belum layak dipakai untuk keputusan agronomi nyata atau dijadikan layanan produksi publik tanpa hardening tambahan.**
