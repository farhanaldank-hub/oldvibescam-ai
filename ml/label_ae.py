"""Isi template label secara otomatis dengan PENILAIAN TIM AE (pengganti sementara label pemilik).

Arahan tim (2 Des 2026): template diisi sendiri oleh AE.
Agar pengujian tetap bermakna, aturan di sini SENGAJA DIBUAT BERBEDA dari
`simulasi_penilaian_pemilik` (dipakai untuk data latih):
- budget adalah batas keras (pemilik tidak menyarankan kamera di atas budget);
- memakai pengetahuan zoom optik yang TIDAK ada di fitur model (relevan untuk konser);
- mempertimbangkan stok (Canon M10 punya 2 unit, jadi didahulukan);
- pemula tetap boleh diberi mirrorless kalau ingin hasil jernih (mode otomatis);
- urutan pilihan_1..3 dari yang paling cocok.

Hasil: data/labeling/template_label_terisi_AE.xlsx (kolom catatan berisi alasan tiap baris).

Pemakaian:
    python -m ml.label_ae
    python -m ml.import_owner_labels data/labeling/template_label_terisi_AE.xlsx --sumber ae
"""
from __future__ import annotations

import pandas as pd
from openpyxl import load_workbook

from ml.features import ROOT, harga_total, load_catalog

TEMPLATE = ROOT / "data" / "labeling" / "template_label_pemilik.xlsx"
OUTPUT = ROOT / "data" / "labeling" / "template_label_terisi_AE.xlsx"

# Pengetahuan tambahan (spesifikasi publik), tidak dipakai sebagai fitur model
ZOOM_OPTIK = {"cam-coolpix": 12, "cam-ixus230": 8, "cam-w810": 6, "cam-ixus125": 5,
              "cam-m10": 3, "cam-xa3": 3, "cam-instaxevo": 1}


def pilih(keb: dict, cat: pd.DataFrame) -> tuple[list[str], str]:
    cat = cat.copy()
    cat["harga"] = harga_total(cat, [keb["durasi"]] * len(cat), [keb["gaya"]] * len(cat))
    ok = cat[cat["harga"] <= keb["budget"]].set_index("camera_id")
    if ok.empty:
        return [], "tidak ada kamera yang masuk budget"

    mirror = [c for c in ["cam-m10", "cam-xa3"] if c in ok.index]
    if keb["pengalaman"] == "mahir":
        mirror = [c for c in ["cam-xa3", "cam-m10"] if c in ok.index]  # X-A3 24MP untuk yang mahir
    digi = [c for c in ok.index if cat.set_index("camera_id").loc[c, "tipe"] == "digicam"]

    if keb["gaya"] == "instan":
        if "cam-instaxevo" in ok.index:
            return ["cam-instaxevo"], "ingin langsung cetak: hanya Instax (+paper)"
        return [], "ingin cetak instan tapi budget tidak cukup untuk paket Instax + paper"

    if keb["gaya"] == "jernih":
        if mirror:
            alasan = "ingin hasil jernih: mirrorless masuk budget"
            if keb["acara"] == "konser":
                cad = max(digi, key=lambda c: ZOOM_OPTIK[c], default=None)
                return mirror + ([cad] if cad else []), alasan + "; konser: tambah digicam zoom terjauh"
            return mirror, alasan
        # Mirrorless tidak masuk budget -> digicam resolusi tertinggi sebagai kompromi
        res = ok.loc[digi, "resolusi_mp"].sort_values(ascending=False)
        return list(res.index[:2]), "mirrorless di atas budget: digicam resolusi tertinggi"

    # gaya vintage -> digicam
    if not digi:
        return [], "vintage tapi tidak ada digicam yang masuk budget"
    if keb["acara"] == "konser":
        urut = sorted(digi, key=lambda c: -ZOOM_OPTIK[c])
        return urut[:3], "konser: digicam dengan zoom terjauh"
    if keb["acara"] in ("wisuda", "acara_sekolah"):
        pref = ["cam-ixus230", "cam-ixus125", "cam-coolpix", "cam-w810"]  # warna Canon paling diminati
        return [c for c in pref if c in digi][:3], "acara resmi: digicam Canon yang paling diminati dulu"
    if keb["acara"] == "konten":
        pref = ["cam-ixus125", "cam-w810", "cam-coolpix", "cam-ixus230"]  # resolusi lebih tinggi untuk konten
        return [c for c in pref if c in digi][:3], "konten: digicam resolusi lebih tinggi"
    # liburan / sehari-hari: yang paling hemat dulu
    urut = ok.loc[digi].sort_values(["harga", "resolusi_mp"], ascending=[True, False]).index
    return list(urut[:3]), "santai: digicam paling hemat dulu"


def main() -> None:
    cat = load_catalog()
    id_ke_nama = dict(zip(cat.camera_id, cat.nama))
    wb = load_workbook(TEMPLATE)
    ws = wb["Label"]
    hdr = [c.value for c in ws[1]]
    col = {h: i + 1 for i, h in enumerate(hdr)}
    for r in range(2, ws.max_row + 1):
        keb = {"acara": ws.cell(r, col["acara"]).value, "gaya": ws.cell(r, col["gaya"]).value,
               "pengalaman": ws.cell(r, col["pengalaman"]).value, "durasi": ws.cell(r, col["durasi"]).value,
               "budget": int(ws.cell(r, col["budget (Rp)"]).value)}
        picks, alasan = pilih(keb, cat)
        for j in range(3):
            ws.cell(r, col[f"pilihan_{j + 1}"]).value = id_ke_nama[picks[j]] if j < len(picks) else None
        ws.cell(r, col["catatan pemilik"]).value = f"[label AE] {alasan}"
    ws.cell(1, col["catatan pemilik"]).value = "catatan (diisi tim AE)"
    wb["Petunjuk"]["A1"].value = "TERISI OLEH TIM AE (bukan pemilik) - penilaian tim sebagai label validasi"
    wb.save(OUTPUT)
    print(f"Tersimpan: {OUTPUT}")


if __name__ == "__main__":
    main()
