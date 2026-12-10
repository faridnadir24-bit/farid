# Security notes — REVAL-NPK v0.4.0

## Proteksi yang diimplementasikan
- Cookie sesi demonstrasi acak 192-bit, HttpOnly, SameSite=Strict, masa berlaku browser 24 jam; Secure otomatis jika skema HTTPS terlihat atau `REVAL_SECURE_COOKIE=1`.
- Pemeriksaan Origin untuk request POST yang menyertakan header Origin.
- Batas ukuran request POST 512 KB; CSV maksimal 256 KB dan 1.000 baris.
- Rate limit lunak per cookie sesi: `/api/risk/montecarlo` 3 request/menit, `/api/validate-csv` 20 request/menit, POST API lain 120 request/menit.
- Header CSP, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy, COOP/CORP, dan `Cache-Control: no-store` pada API.
- SQLite terpisah per sesi demo; file sesi tidak aktif lebih dari 48 jam dibersihkan pada siklus cleanup berikutnya.

## Batas keamanan
- Cookie sesi bukan autentikasi. Siapa pun dapat membuat sesi demonstrasi baru.
- Rate limit berada di memori per proses dan per cookie; dapat dilewati dengan sesi baru, tidak tersinkron antar-worker, dan bukan pengganti rate limit edge.
- Tidak ada akun, peran, atau kontrol akses data nyata.
- Ledger adalah simulasi; bukti penerimaan tidak diverifikasi secara fisik.
- SQLite multi-proses/multi-worker belum divalidasi.

## Rekomendasi deployment
- Gunakan HTTPS; set `REVAL_SECURE_COOKIE=1` pada layanan HTTPS di belakang reverse proxy.
- Tambahkan rate limit edge untuk seluruh API, khususnya Monte Carlo dan CSV.
- Jangan masukkan data pribadi atau data lahan nyata sebelum autentikasi, kebijakan akses, backup, dan retensi data dirancang.
- Gunakan persistent volume untuk `REVAL_DB`; monitor kapasitas disk.
- Uji konfigurasi proxy, HSTS, Origin, Docker, backup/restore, dan beban sebelum layanan publik.
