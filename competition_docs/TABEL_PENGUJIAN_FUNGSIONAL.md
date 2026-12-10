# Tabel pengujian fungsional (hasil eksekusi aktual)

| ID | Fungsi | Masukan | Hasil yang diharapkan | Hasil | Tes |
|---|---|---|---|---|---|
| F01 | Neraca massa | 1 t BK, c=9/1,2/31,6, B=10/2/20 | Ekspor 9/1,2/31,6; K pembatas | Lulus | test_engine |
| F02 | Validasi masukan | negatif, NaN, Infinity, dimensi salah | Ditolak (422) | Lulus | test_engine, test_api |
| F03 | Inverse recovery | X=0 atau c=0 | r_min = 0 tanpa pembagian nol | Lulus | test_engine |
| F04 | Anomali pemulihan | rasio P 1,0671 | Ditandai; kredit 0 | Lulus | test_mechanism_seed_42 |
| F05 | LP robust | d=0,5; 6 skenario | 1,0525054692 t/ha; K dan jalur biochar mengikat | Lulus | test_regression |
| F06 | Infeasible | saldo K 25 > anggaran 20 | status infeasible, pengambilan ditahan | Lulus | test_engine, test_api |
| F07 | Gate vs LP | d=0 dan 0,5 | throughput hampir sama, algoritma berbeda | Lulus | test_gated_vs_lp_not_identical |
| F08 | Ledger alur penuh | permintaan → verifikasi | status berurutan; audit lengkap | Lulus | test_ledger |
| F09 | Anggaran terlampaui | ekspor 1,5 t | Rejected + alasan | Lulus | test_ledger, test_e2e |
| F10 | Kredit ganda / ID ganda | verifikasi 2× | Ditolak; saldo tidak berubah | Lulus | test_ledger |
| F11 | Kredit melebihi batas | massa produk 10 t | Terpotong ke batas sah | Lulus | test_ledger |
| F12 | Rollback | ID pengembalian ganda | status transaksi tidak berubah | Lulus | test_ledger |
| F13 | Alokasi serentak | 8 permintaan 0,3 t | 2 Reserved, 6 Rejected | Lulus | test_ledger |
| F14 | Persistensi | buka ulang basis data | saldo sama | Lulus | test_ledger |
| F15 | Monte Carlo seed 2027 | n=100.000 | pelanggaran desain lama 95,218% | Lulus | test_api, test_regression |
| F16 | Mobile | 390 px, 10 halaman | tanpa overflow/error | Lulus | test_e2e |
| F17 | Keyboard | Tab, Enter | tautan lewati konten; navigasi | Lulus | test_e2e |

## Tambahan pengujian UI v0.3.0

| No. | Pengujian | Hasil | Bukti |
|---:|---|---|---|
| 1 | Render 10 route desktop tanpa error JavaScript | Lulus | `screenshots_v03/visual-audit.json` |
| 2 | Render 10 route mobile 390 px | Lulus | `screenshots_v03/visual-audit.json` |
| 3 | Tidak ada overflow horizontal pada semua route mobile | Lulus | `test_mobile_routes_have_no_horizontal_page_overflow` |
| 4 | Navigasi mobile horizontal-scroll dan sticky | Lulus | `test_mobile_navigation_is_horizontally_scrollable_and_sticky` |
| 5 | Kalkulator menghitung ulang dan menolak input negatif | Lulus | `test_calculator_recomputes_and_rejects_negative` |
| 6 | Ledger UI menolak permintaan melebihi anggaran | Lulus | `test_ledger_ui_rejects_over_budget_request` |
| 7 | Logo kampus termuat dan memiliki alt text | Lulus | `test_about_logos_load_and_have_alt_text` |
| 8 | Skip link dan navigasi keyboard | Lulus | `test_keyboard_skip_link_and_navigation` |
| 9 | H1, label kontrol, nama tombol/tautan, alt gambar | Lulus | `test_basic_accessibility_semantics_on_all_routes` |
| 10 | Pembersihan sesi SQLite demo kedaluwarsa | Lulus | `test_expired_demo_session_files_are_reclaimed` |

Total v0.3.0: 80 tes backend + 17 tes browser offline = 97 tes lulus. Empat tes HTTP-E2E lama belum dihitung karena browser sandbox memblokir navigasi localhost.


## Tambahan pengujian keamanan v0.4.0

| No. | Pengujian | Hasil | Bukti |
|---:|---|---|---|
| 1 | Header keamanan pada halaman dan API | Lulus | `test_security_headers_and_api_no_store` |
| 2 | Header keamanan pada respons 403 dan 413 | Lulus | `test_security_headers_apply_to_rejections` |
| 3 | Cookie Secure dan HSTS pada HTTPS | Lulus | `test_https_sets_secure_cookie_and_hsts` |
| 4 | Rate limit Monte Carlo per sesi | Lulus | `test_monte_carlo_per_session_rate_limit` |

Total v0.4.0: 84 tes backend + 17 tes browser offline = 101 tes lulus.
