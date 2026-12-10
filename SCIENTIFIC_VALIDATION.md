# SCIENTIFIC_VALIDATION — Phase 0 Research Audit REVAL-NPK

Tanggal audit: 10 Desember 2026. Sumber kebenaran: naskah `REVAL-NPK_Naskah_Sampul_Lengkap.docx` dan `REVAL-NPK_Paket_Reproduksi.zip`. Tidak ada hasil penelitian yang diubah.

## 1. Inventaris paket
`experiment.py` (mekanisme, seed 42), `validate.py` (validasi independen, seed 2027), `synthesis.py` (LP vs gate), `audit.py` (Red Team), CSV (`source_data.csv`, `bulungan_table3.csv`, `pati_balance.csv`), empat `results.json`, `run.log`/`rerun.log` per tahap, `README.txt`, 4 gambar. Salinan skrip tidak dimodifikasi ada di `reference/`; hasil asli di `fixtures/original/`.

## 2. Reproduksi
| Lingkungan | Hasil |
|---|---|
| Python 3.12.3, **NumPy 2.3.5, SciPy 1.17.0** (versi terpin README) | Keempat `results.json` identik **byte-per-byte** dengan berkas asli. `run.log` = `rerun.log` = `results.json` pada semua tahap. |
| Python 3.12.3, NumPy 2.5.4, SciPy 1.18.1 (terbaru) | `experiment.py` dan `audit.py` identik. `validate.py` dan `synthesis.py` berbeda **hanya** pada solusi LP tanpa pengembalian (lihat T3). |
Catatan: README mencatat Python 3.13.5; audit ini memakai 3.12.3 dengan NumPy/SciPy yang sama dan hasilnya identik.

## 3. Matriks implementasi (persamaan → fungsi → bukti)
| Persamaan esai | Fungsi | Dibuktikan oleh |
|---|---|---|
| G = M·c | `engine.nutrient_export`, `mass_balance` | `test_engine` (konsistensi massa) |
| r = m·c/(m0·c0) | `engine.recovery_fraction`, `recovery_matrix_from_source` | `test_mechanism_seed_42` (rasio P = 1,0671 → anomali, kredit 0) |
| r_min = maks(0, 1 − B/(Xc)) | `engine.min_recovery` | `full_recovery_requirements` pada fixture; X=0, c=0 diuji |
| LP robust (4)–(5) | `engine.solve_allocation` (HiGHS) | `local_fixed_robust`, `prior_nominal`, 4 baris tabel |
| D_{t+1} = D + G − V; x_maks | `ledger_logic.x_max`, `ledger.Ledger` | `gated` (4 nilai d), semua tabel `audit.py`, uji ledger |
| Monte Carlo seed 2027 / 42 | `engine.monte_carlo_policies`, `mechanism.run` | kuantil dan laju pelanggaran sama pada presisi 1e-9 |

## 4. Hasil regresi (presisi penuh, toleransi 1e-9)
Alokasi tetap 1,0525054692052338 t/ha (alokasi `[0; 0,877; 0,17550546920523377]`). Gate bertahap: 0,6329113924050632 (d=0); 1,0525053680206837 (0,5); 1,3550973019554156 (0,8); 1,5836371272904501 (1). Validasi independen (seed 2027, n=100.000): pelanggaran K desain lama 100%, robust-logistik lama 95,218%, robust lokal 0%. Tabel esai (1,053/0,633/1,355/1,584) adalah pembulatan dari angka ini; **uji memakai angka penuh**.

## 5. Kendala pengikat (dikoreksi)
Pada pengembalian 50%, kendala nutrien yang mengikat adalah **K** (sisa 0), bukan P: pemakaian terburuk N 7,928/10, P 1,263/2, K 20,0/20 kg/ha (diuji `test_binding_constraint_at_50_percent_is_K_not_P`). Kendala kapasitas jalur biochar (0,877) juga mengikat. P hanya dapat mengikat bila total > B_P/c_P = 1,667 t/ha (kasus desain lama). **Koreksi:** pada ringkasan awal percakapan ini saya sempat menyebut P mengikat pada 50%; itu tidak saya verifikasi dan salah.

## 6. LP statis ≠ ledger bertahap
LP memutuskan satu rencana robust; gate memutuskan per pengiriman dari saldo aktual dengan prioritas tetap biochar→kompos→ekspor dan batch 0,1. Pada d=0 total sama (0,6329) tetapi alokasi berbeda (LP: ekspor; gate: biochar). Pada d=0,5 total berbeda 1,0×10⁻⁷ (gate berhenti saat sisa < 10⁻⁷ t). Kesamaan throughput bukan identitas algoritma; ini diuji (`test_gated_vs_lp_not_identical`) dan ditampilkan di Optimization Lab.

## 7. Temuan dan ketidaksesuaian
| # | Temuan | Dampak / penanganan |
|---|---|---|
| T1 | DOI Sukristiyonubowo berbeda: CSV memakai `10.5400/jts.2012.17.2.115`, naskah `10.5400/jts.2012.v17i2.115-120`. Tidak dapat diverifikasi (tanpa akses internet ke doi.org). | Website memakai DOI naskah; perlu dicek manual sebelum pengumpulan. |
| T2 | README: "identik secara struktural". Pada versi terpin sebenarnya identik byte-per-byte. | Hanya redaksi. |
| T3 | **LP degeneratif pada d=0**: tiga jalur identik (r·d=0) sehingga solusi simpul tidak unik. Versi terpin memilih ekspor; SciPy 1.18.1 memilih kompos. Total tetap 0,6329, tetapi **kuantil K dan laju pelanggaran kebijakan `no_return_robust` bergantung pada simpul** (14,87–20,00 pada simpul ekspor, jalur kompos memberi kredit sehingga K lebih rendah). | Klaim esai "tanpa pengembalian 14,87–20,00" valid untuk simpul ekspor. Uji membandingkan vertex hanya di lingkungan terpin; di lingkungan lain hanya total. Rekomendasi: tetapkan tie-break eksplisit (prefer ekspor) pada rilis berikutnya. |
| T4 | Nilai 1,754 t/ha di skrip; naskah menyebut ~1,753 (17,62/10,05). Luas panen 10,05 juta ha tidak ada dalam paket; naskah juga memakai 11,32 juta ha (2025). | Diklasifikasikan *Hypothetical scenario*; selisih 0,0008 t/ha tidak memengaruhi kesimpulan. |
| T5 | Rentang ekspor K Bulungan 95,77–171,16 kg/ha (naskah) tidak dapat direproduksi: paket tidak memuat data hasil gabah. | Dikutip sebagai klaim naskah, bukan hasil perhitungan. |
| T6 | `experiment.py` memuat tabel metana dan rute `ash_scenario` dengan koefisien yang dinyatakan asumsi penuh. | **Tidak ditampilkan** di website; tidak ada klaim emisi. |
| T7 | Seed berbeda per skrip (42 mekanisme; 2027 validasi). | Dipertahankan; seed dapat dikonfigurasi di API. |
| T8 | `audit.py` membatasi kredit secara konstruksi (q·min(Ca,Cbound)·r·d ≤ debit); tidak ada tautan transaksi eksplisit. | Ledger SQLite baru memberlakukan batas ini secara eksplisit per transaksi (lihat `ledger.verify_return`); perilakunya diuji, namun **bukan hasil dari paket asli**. |
| T9 | Fraksi kembali d diperlakukan sebagai tunggal untuk semua jalur; N pada biochar 23,5%. Rasio P 1,0671 > 1 → kredit P nol. | Sesuai naskah; anomali ditandai di UI. |
| T10 | Inverse recovery per unsur memakai pemulihan terbaik per unsur (optimistis, mengabaikan kapasitas jalur dan kebutuhan satu jalur untuk beberapa unsur). Contoh: target 1,5 t/ha, d=0,5 → batas optimistis K 1,167, tetapi LP hanya mencapai 1,053. | UI menampilkan keduanya dan menyatakan LP sebagai angka yang dapat dicapai. |

## 8. Ekstensi yang bukan bagian paket asli (diberi label)
Sensitivitas OAT, kegagalan pengolahan/logistik acak (`fail_rate`, seed tetap), dan ledger SQLite berstatus. Tidak ada hasil asli yang bergantung padanya.

## 9. Batasan ilmiah
Anggaran 10/2/20 kg/ha, kapasitas, fraksi kembali, jeda, dan batch adalah skenario. Enam baris Bulungan adalah rata-rata perlakuan. Koefisien pemulihan adalah proksi luar negeri. Neraca massa ≠ kesuburan tanah; pemulihan ≠ ketersediaan hara; simulasi ≠ implementasi lapangan; tidak ada klaim ekonomi atau emisi.

## Audit tambahan v0.2.0
Saldo awal K 19 kg/ha, d=0,8: LP 0.11803107089152261 t/ha, gate 0.11803074413725755 t/ha, puncak K 20 kg/ha. Kapasitas jalur [1.754,0,0]: kedua algoritma 0.6329113924050632 t/ha. Gate mempertahankan prioritas heuristik (bukan optimum global); perbedaan hasil terhadap LP dapat valid karena kendala waktu. Tie-break LP API d=0 memilih ekspor terlebih dahulu; solver/fixture historis tetap menggunakan kebijakan lama untuk reproduksi.
