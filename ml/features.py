"""Definisi fitur bersama untuk training (ml/train.py) dan serving (app/).

Satu sumber kebenaran: kalau fitur diubah di sini, latih ulang model.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog_kamera.csv"
POPULARITY_PATH = ROOT / "data" / "processed" / "popularitas.csv"

ACARA = ["wisuda", "acara_sekolah", "konser", "liburan", "konten", "sehari_hari"]
GAYA = ["vintage", "jernih", "instan"]
PENGALAMAN = ["pemula", "menengah", "mahir"]
DURASI = ["6_jam", "1_hari", "2_hari", "3_hari"]
DURASI_HARI = {"6_jam": 0, "1_hari": 1, "2_hari": 2, "3_hari": 3}

NEED_CAT = ["acara", "gaya", "pengalaman", "durasi"]
CAM_CAT = ["tipe"]
BASE_NUM = [
    "budget", "harga_total", "resolusi_mp", "sensor_besar", "lensa_ganti",
    "cetak_instan", "layar_selfie", "ramah_pemula", "tampilan_vintage", "popularitas", "zoom_optik",
]
ENGINEERED_NUM = [
    "rasio_harga_budget", "dalam_budget", "cocok_gaya", "cocok_pemula",
    "mahir_lensa_ganti", "konten_selfie", "konser_zoom",
]

FEATURE_SETS = {
    "dasar": {"cat": NEED_CAT + CAM_CAT, "num": BASE_NUM},
    "rekayasa": {"cat": NEED_CAT + CAM_CAT, "num": BASE_NUM + ENGINEERED_NUM},
}


def load_catalog(path: Path = CATALOG_PATH, popularity_path: Path = POPULARITY_PATH) -> pd.DataFrame:
    cat = pd.read_csv(path)
    if "biaya_paket_cetak" not in cat:
        cat["biaya_paket_cetak"] = 0
    # Resolusi yang belum diketahui (mis. Nikon Coolpix) diisi median digicam; tandai di README.
    med = cat.loc[cat.tipe == "digicam", "resolusi_mp"].median()
    cat["resolusi_mp"] = cat["resolusi_mp"].fillna(med)
    if "zoom_optik" not in cat:
        cat["zoom_optik"] = 1.0
    if popularity_path.exists():
        pop = pd.read_csv(popularity_path)[["camera_id", "popularitas"]]
        cat = cat.merge(pop, on="camera_id", how="left")
    else:
        cat["popularitas"] = np.nan
    cat["popularitas"] = cat["popularitas"].fillna(0.0)
    return cat


def harga_total(cam: pd.DataFrame | pd.Series, durasi, gaya=None) -> np.ndarray:
    """Harga sewa sesuai durasi (sesuai pricelist pemilik).

    - Digicam & Instax tidak punya paket 6 jam -> `harga_6jam` = harga 24 jam.
    - Sewa beberapa hari = harga harian x jumlah hari, tanpa diskon (keputusan pemilik).
    - Kalau customer ingin gaya `instan` (langsung cetak), ditambah biaya paket paper
      (bundling Instax + paper isi 10 = 175K -> tambahan 125K).
    """
    hari = pd.Series(durasi).map(DURASI_HARI).to_numpy()
    h6 = np.asarray(cam["harga_6jam"], dtype=float)
    h1 = np.asarray(cam["harga_1hari"], dtype=float)
    total = np.where(hari == 0, h6, h1 * np.maximum(hari, 1))
    if gaya is not None and "biaya_paket_cetak" in cam:
        cetak = np.asarray(cam["biaya_paket_cetak"], dtype=float)
        total = total + np.where(pd.Series(gaya).to_numpy() == "instan", cetak, 0.0)
    return total


def build_pairs(needs: pd.DataFrame, catalog: pd.DataFrame) -> pd.DataFrame:
    """Gabungkan setiap kebutuhan dengan setiap kamera -> satu baris per pasangan.

    `needs` minimal berisi kolom: acara, gaya, pengalaman, durasi, budget
    (dan opsional `skenario_id`).
    """
    needs = needs.copy()
    if "skenario_id" not in needs:
        needs["skenario_id"] = np.arange(len(needs))
    pairs = needs.merge(catalog, how="cross")
    pairs["harga_total"] = harga_total(pairs, pairs["durasi"], pairs["gaya"])
    b = pairs["budget"].astype(float)
    pairs["rasio_harga_budget"] = pairs["harga_total"] / b
    pairs["dalam_budget"] = (pairs["harga_total"] <= b).astype(int)
    pairs["cocok_gaya"] = (
        ((pairs.gaya == "vintage") & (pairs.tampilan_vintage == 1))
        | ((pairs.gaya == "jernih") & (pairs.sensor_besar == 1))
        | ((pairs.gaya == "instan") & (pairs.cetak_instan == 1))
    ).astype(int)
    pairs["cocok_pemula"] = ((pairs.pengalaman == "pemula") & (pairs.ramah_pemula == 1)).astype(int)
    pairs["mahir_lensa_ganti"] = ((pairs.pengalaman == "mahir") & (pairs.lensa_ganti == 1)).astype(int)
    pairs["konten_selfie"] = ((pairs.acara == "konten") & (pairs.layar_selfie == 1)).astype(int)
    # Konser: panggung jauh -> zoom optik penting (usulan kolom zoom dari DS, cameras.csv)
    pairs["konser_zoom"] = np.where(pairs.acara == "konser", pairs["zoom_optik"].astype(float), 0.0)
    return pairs


def feature_columns(feature_set: str) -> list[str]:
    fs = FEATURE_SETS[feature_set]
    return fs["cat"] + fs["num"]
