REVAL-NPK — paket reproduksi tahap 14
9 Desember 2026

Empat program disalin dan dijalankan ulang tanpa perubahan kode. Hasil JSON identik secara struktural dengan berkas sebelumnya. Lingkungan: Python 3.13.5; NumPy 2.3.5; SciPy 1.17.0.

Jalankan dari direktori ekstraksi:
python -m pip install numpy==2.3.5 scipy==1.17.0
python r14_mechanism/experiment.py
python r14_independent/validate.py
python r14_synthesis/synthesis.py
python r14_redteam/audit.py

Masing-masing program menulis results.json. Periksa rerun.log untuk keluaran reproduksi tahap ini.

Batasan: anggaran NPK, kapasitas, fraksi kembali dan keterlambatan adalah skenario. Enam baris Bulungan adalah rata-rata perlakuan, bukan data individu. Koefisien pemulihan adalah proksi luar negeri; P tidak diberi kredit. Simulasi tidak membuktikan kesuburan atau keuntungan lapangan.

Referensi data: https://journal.unila.ac.id/index.php/tropicalsoil/article/view/141 ; https://doi.org/10.1038/s41598-025-08772-y ; https://doi.org/10.1080/00380768.2012.658581 .
