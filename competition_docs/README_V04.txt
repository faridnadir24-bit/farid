REVAL-NPK v0.4.0 — VISUAL QA & DEPLOYMENT HARDENING

Status:
- 84 backend/unit/API/regression tests passed.
- 17 offline browser tests passed.
- Total: 101 passed.
- 20 screenshot aktual: 10 desktop (1440 px) dan 10 mobile (390 px).
- 0 console/runtime error saat screenshot.
- 0 horizontal overflow pada 10 route mobile.
- Seluruh logo tim teruji dimuat dan memiliki alt text.
- Sesi demo SQLite tidak aktif >48 jam dibersihkan saat siklus cleanup.
- Security headers, Secure cookie HTTPS + HSTS, dan rate limit lunak per sesi telah diuji.

Folder screenshots_v04:
- desktop-01 sampai desktop-10: seluruh halaman desktop.
- mobile-01 sampai mobile-10: seluruh halaman mobile.
- desktop-contact-sheet.jpg dan mobile-contact-sheet.jpg: ringkasan visual.
- visual-audit.json: lebar dokumen, overflow, H1, pemuatan gambar, error console.

Pengujian browser menggunakan Playwright set_content dan FastAPI TestClient melalui route interception; tidak perlu navigasi ke localhost. Empat tes HTTP-E2E lama tetap tersedia untuk dijalankan pada laptop/host yang mengizinkan navigasi browser ke server lokal.

Batas:
- Docker belum dibuild.
- URL publik belum tersedia.
- Belum ada autentikasi produksi atau rate limit edge; rate limit per sesi hanya lapisan lunak. Uji multi-worker belum dilakukan.
- Ledger adalah demonstrasi; belum ada verifikasi fisik.
- Tidak ada klaim validasi agronomis/lapangan.
