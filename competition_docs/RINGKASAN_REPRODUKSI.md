# Ringkasan reproduksi eksperimen (untuk Lampiran K/L)

| Skrip | Seed | Hasil pada NumPy 2.3.5 / SciPy 1.17.0 | Pada NumPy 2.5.4 / SciPy 1.18.1 |
|---|---|---|---|
| `r14_mechanism/experiment.py` | 42 | identik byte-per-byte | identik |
| `r14_independent/validate.py` | 2027 (n=100.000) | identik byte-per-byte | berbeda hanya pada simpul LP d=0 (`no_return_robust`) |
| `r14_synthesis/synthesis.py` | — | identik byte-per-byte | berbeda hanya pada simpul LP d=0 (`linear`) |
| `r14_redteam/audit.py` | — | identik byte-per-byte | identik |

Mesin REVAL-NPK (`reval_npk`) mereproduksi seluruh angka tersebut pada toleransi 1e-9 (lihat `tests/test_regression.py`). Alokasi tetap 1,0525054692 t/ha; alokasi bertahap 0,6329113924 / 1,0525053680 / 1,3550973020 / 1,5836371273 t/ha pada pengembalian 0 / 50 / 80 / 100%.
