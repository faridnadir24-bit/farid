"""Dataset, parameter, dan provenance. Semua angka berasal dari paket reproduksi asli."""
from __future__ import annotations
import csv
from pathlib import Path
import numpy as np

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ELEMENTS = ("N", "P", "K")
ROUTES = ("export", "biochar", "compost")  # urutan kolom sama dengan skrip asli

CLASSES = ("Official data", "Empirical data", "Literature-derived estimate", "Literature proxy",
           "Hypothetical scenario", "Simulation result", "Proposed target")

# Konversi ke kg/t bahan kering
UNIT_TO_KG_PER_T = {"kg/t": 1.0, "g/kg": 1.0, "%": 10.0, "mg/kg": 0.001, "g/t": 0.001}


def load_bulungan(path: Path | None = None):
    rows = list(csv.DictReader(open(path or DATA_DIR / "bulungan_table3.csv", newline="")))
    labels = [r["treatment"] for r in rows]
    conc = np.array([[float(r["N_kg_t_DM"]), float(r["P_kg_t_DM"]), float(r["K_kg_t_DM"])] for r in rows])
    return labels, conc


def load_source_biochar(path: Path | None = None):
    rows = list(csv.DictReader(open(path or DATA_DIR / "source_data.csv", newline="")))
    out = {r["element"]: {k: float(r[k]) for k in ("raw_kg_per_t", "biochar_kg_per_t", "raw_sd", "biochar_sd", "mass_yield")} for r in rows}
    return out


def load_pati(path: Path | None = None):
    return list(csv.DictReader(open(path or DATA_DIR / "pati_balance.csv", newline="")))


# Skenario baku dari synthesis.py / validate.py / audit.py
CAP = 1.754                                   # t/ha, skenario (≈17,62 juta t / 10,05 juta ha)
BUDGET = np.array([10.0, 2.0, 20.0])          # kg/ha, parameter skenario — BUKAN ambang aman agronomis
PRIOR_CONC = np.array([8.0, 1.2, 16.5])       # konsentrasi desain lama (pembanding)
YIELD = 0.301
RECOVERY = np.array([[0, 0, 0],
                     [YIELD * 5 / 6.4, 0, YIELD * 15.7751 / 5.1902],
                     [0.78, 0, 0.21]], dtype=float)   # baris: export, biochar, compost; kolom: N, P, K


def bulungan_box() -> np.ndarray:
    return load_bulungan()[1].max(axis=0)     # 9; 1,2; 31,6 — maksimum per unsur, bukan batas populasi


PROVENANCE = [
    dict(id="bulungan_conc", name="Konsentrasi N,P,K jerami (6 rata-rata perlakuan)", value="Tabel 3, enam baris", cls="Empirical data",
         source="Sukristiyonubowo, Nugroho & Vadari (2012), J. Trop. Soils 17(2):115-120", doi="10.5400/jts.2012.v17i2.115-120",
         note="Rata-rata perlakuan varietas Ciliwung, Panca Agung, Bulungan; bukan sampel acak nasional."),
    dict(id="conc_box", name="Batas atas konsentrasi desain lokal", value="9; 1,2; 31,6 kg/t BK", cls="Literature-derived estimate",
         source="Maksimum per unsur dari enam rata-rata Bulungan", doi="10.5400/jts.2012.v17i2.115-120", note="Bukan batas populasi."),
    dict(id="conc_prior", name="Konsentrasi desain lama", value="8; 1,2; 16,5 kg/t BK", cls="Hypothetical scenario",
         source="Skenario pembanding dalam esai (Lampiran C)", doi="", note="Dipakai untuk menunjukkan kegagalan parameter umum."),
    dict(id="biochar_rec", name="Pemulihan biochar N/P/K", value="0,2352; 0 (kredit P ditahan); 0,9149", cls="Literature proxy",
         source="Somboon et al. (2025), Sci. Rep. 15:23641, Tabel 1-2 (rendemen 0,301)", doi="10.1038/s41598-025-08772-y",
         note="Rasio P = 1,0671 (>1) ditandai anomali; kredit P = 0. Proksi luar negeri."),
    dict(id="compost_rec", name="Pemulihan kompos N/P/K", value="0,78; 0; 0,21", cls="Literature proxy",
         source="Mishima, Kimura & Eguchi (2012) — kehilangan N 22%, K 79%", doi="10.1080/00380768.2012.658581",
         note="Survei Jepang; P tanpa data."),
    dict(id="budget", name="Anggaran ekspor N, P, K", value="10; 2; 20 kg/ha", cls="Hypothetical scenario",
         source="Asumsi pengujian esai", doi="", note="Parameter skenario, bukan ambang aman agronomis."),
    dict(id="cap", name="Potensi pengumpulan", value="1,754 t/ha", cls="Hypothetical scenario",
         source="Naskah Lampiran C: skenario pendekatan rasio 17,62 juta t BK / 10,05 juta ha panen 2024 (~1,753 t/ha); skrip memakai 1,754", doi="10.3389/fsufs.2026.1914597",
         note="17,62 juta t dari Iskandar dkk. (2026); luas panen 10,05 juta ha tidak ada dalam paket. Estimasi model, bukan volume terkumpul; selisih 1,754 vs 1,7532 adalah pembulatan di skrip."),
    dict(id="route_cap", name="Kapasitas biochar dan kompos", value="0,877 t/ha per jalur", cls="Hypothetical scenario",
         source="50% potensi per jalur (skrip asli)", doi="", note="Asumsi."),
    dict(id="delivery", name="Fraksi produk kembali", value="0; 0,5; 0,8; 1", cls="Hypothetical scenario",
         source="Asumsi simulasi", doi="", note="Bukan observasi."),
    dict(id="timing", name="Horizon, jeda, pengiriman maksimum", value="10-60 hari; 0-60 hari; 0,1 t/ha/hari", cls="Hypothetical scenario",
         source="audit.py", doi="", note="Skenario Red Team."),
    dict(id="bps", name="Produksi padi 2025", value="60,21 juta t GKG; 11,32 juta ha panen", cls="Official data",
         source="BPS (2026), Luas panen dan produksi padi 2025", doi="", note="Dikutip dari naskah esai; berkas BPS asli tidak ada dalam paket."),
]
