# DATA_PROVENANCE

Klasifikasi: Official data · Empirical data · Literature-derived estimate · Literature proxy · Hypothetical scenario · Simulation result · Proposed target. Daftar yang sama tersedia di aplikasi (Dataset Explorer, `/api/meta`).

| Data / parameter | Nilai | Klasifikasi | Sumber | Catatan |
|---|---|---|---|---|
| Konsentrasi N,P,K jerami, 6 perlakuan | `data/bulungan_table3.csv` | Empirical data | Sukristiyonubowo, Nugroho & Vadari (2012), J. Trop. Soils 17(2):115–120 | Rata-rata perlakuan, bukan sampel individu. DOI di CSV dan naskah berbeda (T1). |
| Batas atas konsentrasi desain | 9; 1,2; 31,6 kg/t BK | Literature-derived estimate | maksimum per unsur dari 6 baris | Bukan batas populasi. |
| Konsentrasi desain lama | 8; 1,2; 16,5 | Hypothetical scenario | Lampiran C naskah | Pembanding. |
| Rendemen & konsentrasi biochar | `data/source_data.csv` (rendemen 0,301) | Literature proxy | Somboon dkk. (2025), Sci. Rep. 15:23641 | Rasio P = 1,0671 > 1 → anomali, kredit 0. |
| Pemulihan kompos | 0,78; 0; 0,21 | Literature proxy | Mishima, Kimura & Eguchi (2012) | Survei Jepang. |
| Saldo K Pati | `data/pati_balance.csv` | Empirical data | Wihardjaka dkk. (2022) | Tersedia untuk eksplorasi; tidak dipakai LP. |
| Anggaran N,P,K | 10; 2; 20 kg/ha | Hypothetical scenario | asumsi esai | Bukan ambang agronomis. |
| Potensi pengumpulan | 1,754 t/ha | Hypothetical scenario | 17,62 juta t / 10,05 juta ha (naskah, ~1,753) | Luas 10,05 juta ha tidak ada di paket. |
| Kapasitas biochar, kompos | 0,877 t/ha | Hypothetical scenario | skrip asli | |
| Fraksi kembali, jeda, batch, horizon | 0–1; 0–60 hari; 0,1 t/ha/hari; 10–60 hari | Hypothetical scenario | skrip asli | |
| Produksi padi 2025 | 60,21 juta t GKG; 11,32 juta ha | Official data | BPS (2026) | Hanya dikutip naskah; berkas BPS tidak ada, tidak diimpor. |
| Hasil LP, gate, Monte Carlo, Red Team | `fixtures/original/*/results.json` | Simulation result | skrip asli | Identik byte-per-byte pada NumPy 2.3.5/SciPy 1.17.0. |
| Rentang ekspor K Bulungan 95,77–171,16 kg/ha | — | Literature-derived estimate | naskah | Tidak dapat direproduksi dari paket (T5). |

**Tidak dibuat:** dataset provinsi nasional, data stakeholder, transaksi lapangan, logo/identitas baru. Dua logo kampus di halaman *Tentang* diambil dari sampul naskah.
