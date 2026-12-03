"""Ubah template label yang sudah diisi menjadi data VALIDASI.

Pemakaian:
    python -m ml.import_owner_labels <template terisi.xlsx> --sumber ae        # diisi tim AE
    python -m ml.import_owner_labels <template terisi.xlsx> --sumber pemilik   # diisi pemilik
    python -m ml.train --labels gabungan

Aturan: kamera yang dipilih pemilik (pilihan_1..3) = cocok (1), sisanya = tidak cocok (0).
Baris tanpa pilihan sama sekali tetap dipakai (semua 0 = tidak ada kamera yang cocok).
Harga di sheet 'Kamera' yang dikoreksi pemilik ikut disalin ke data/catalog_kamera.csv.
"""
from __future__ import annotations

import argparse

import pandas as pd

from ml.features import CATALOG_PATH, ROOT

OUT_DIR = ROOT / "data" / "labeling"


def main(path: str, sumber: str) -> None:
    label = pd.read_excel(path, sheet_name="Label")
    kamera = pd.read_excel(path, sheet_name="Kamera")
    nama_ke_id = dict(zip(kamera.iloc[:, 0], kamera.iloc[:, 1]))

    needs = label.rename(columns={"budget (Rp)": "budget"})[
        ["skenario_id", "acara", "gaya", "pengalaman", "durasi", "budget"]]
    rows, salah = [], []
    for r in label.itertuples(index=False):
        dipilih = set()
        for v in (r.pilihan_1, r.pilihan_2, r.pilihan_3):
            if pd.isna(v):
                continue
            if v not in nama_ke_id:
                salah.append((r.skenario_id, v))
                continue
            dipilih.add(nama_ke_id[v])
        for cid in kamera.iloc[:, 1]:
            rows.append({"skenario_id": r.skenario_id, "camera_id": cid, "label": int(cid in dipilih)})
    if salah:
        print("Pilihan tidak dikenali (diabaikan):", salah)

    labels = pd.DataFrame(rows)
    labels["sumber_label"] = sumber
    needs.to_csv(OUT_DIR / "skenario_validasi.csv", index=False)
    labels.to_csv(OUT_DIR / "label_validasi.csv", index=False)

    per = labels.groupby("skenario_id").label.sum()
    print(f"[sumber={sumber}] {len(needs)} skenario, label positif {labels.label.mean():.1%}, "
          f"skenario tanpa pilihan: {(per == 0).sum()}")
    if sumber != "pemilik":
        return

    # Sinkronkan harga yang dikoreksi pemilik ke katalog
    cat = pd.read_csv(CATALOG_PATH)
    harga = kamera.set_index(kamera.columns[1])
    berubah = 0
    for i, r in cat.iterrows():
        if r.camera_id in harga.index:
            h6, h1 = harga.loc[r.camera_id].iloc[1], harga.loc[r.camera_id].iloc[2]
            if (h6, h1) != (r.harga_6jam, r.harga_1hari):
                cat.loc[i, ["harga_6jam", "harga_1hari", "sumber_harga"]] = [h6, h1, "pemilik"]
                berubah += 1
    cat.to_csv(CATALOG_PATH, index=False)
    print(f"Harga dikoreksi: {berubah} kamera")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--sumber", choices=["ae", "pemilik"], required=True)
    a = ap.parse_args()
    main(a.path, a.sumber)
