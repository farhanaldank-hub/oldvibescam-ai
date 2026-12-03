"""Hitung fitur popularitas kamera dari ekspor Google Form booking.

PRIVASI: script ini hanya membaca kolom waktu submit dan unit kamera.
Nama, nomor HP, dan Instagram penyewa TIDAK dibaca dan TIDAK disimpan.
Output hanya berupa angka agregat per kamera.

Pemakaian:
    python -m ml.make_popularity data/raw/OldVibesCam_Booking_Form_Jawaban.xlsx
"""
from __future__ import annotations

import sys

import pandas as pd

from ml.features import POPULARITY_PATH

# Pemetaan nama unit di form -> camera_id di katalog
UNIT_MAP = {
    "CANON M10": "cam-m10",
    "FUJIFILM XA-3": "cam-xa3",
    "DIGICAM (IXUS 230HS)": "cam-ixus230",
    "DIGICAM (IXUS 125HS)": "cam-ixus125",
    "DIGICAM (SONY CYBERSHOOT DSC W810)": "cam-w810",
    "DIGICAM NIKON COOLPIX": "cam-coolpix",
    "NIKON": "cam-coolpix",
    "INSTAX MINI EVO": "cam-instaxevo",
}
WINDOW_MONTHS = 6


def main(xlsx_path: str) -> None:
    raw = pd.read_excel(xlsx_path, usecols=[0, 2])  # kolom 0 = waktu submit, 2 = unit
    raw.columns = ["ts", "unit"]
    raw = raw.dropna()
    # Satu isian bisa memilih beberapa unit -> pecah jadi beberapa baris
    df = raw.assign(unit=raw["unit"].str.split(", ")).explode("unit")
    df["unit"] = df["unit"].str.strip().str.upper()
    df["camera_id"] = df["unit"].map(UNIT_MAP)
    unknown = sorted(df.loc[df.camera_id.isna(), "unit"].unique())
    if unknown:
        print("Unit tidak dikenal (diabaikan):", unknown)
    df = df.dropna(subset=["camera_id"])

    end = df["ts"].max()
    start = end - pd.DateOffset(months=WINDOW_MONTHS)
    first_seen = df.groupby("camera_id")["ts"].min()
    recent = df[df["ts"] > start].groupby("camera_id").size()

    out = pd.DataFrame({
        "jumlah_permintaan_total": df.groupby("camera_id").size(),
        "bulan_pertama_muncul": first_seen.dt.strftime("%Y-%m"),
        "permintaan_6_bulan": recent,
    }).fillna({"permintaan_6_bulan": 0})
    # Normalisasi per bulan aktif supaya unit baru (mis. X-A3) tidak dirugikan
    aktif_mulai = first_seen.where(first_seen > start, start)
    bulan_aktif = ((end - aktif_mulai).dt.days / 30.44).clip(lower=1.0)
    out["permintaan_per_bulan_aktif"] = (out["permintaan_6_bulan"] / bulan_aktif).round(2)
    out["popularitas"] = (out["permintaan_per_bulan_aktif"] / out["permintaan_per_bulan_aktif"].max()).round(3)
    out = out.reset_index().rename(columns={"index": "camera_id"})
    out["periode_data"] = f"{df['ts'].min():%Y-%m-%d} s.d. {end:%Y-%m-%d}"

    POPULARITY_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(POPULARITY_PATH, index=False)
    print(out.to_string(index=False))
    print(f"\nTersimpan: {POPULARITY_PATH}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
