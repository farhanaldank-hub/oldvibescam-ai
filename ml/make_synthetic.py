"""Buat data SINTETIS kebutuhan customer + label SEMENTARA + template label untuk pemilik.

PENTING (wajib dicantumkan di README):
- Semua skenario di sini adalah data sintetis buatan tim, BUKAN data operasional UMKM.
- Distribusi durasi diambil dari proporsi data form booking asli (agregat).
  Distribusi lain (acara, gaya, pengalaman, budget) adalah ASUMSI tim.
- Label sementara dihasilkan oleh fungsi `simulasi_penilaian_pemilik` (asumsi tim)
  supaya pipeline bisa jalan. Label ini akan DIGANTI dengan label dari pemilik
  (data/labeling/template_label_pemilik.xlsx) sebelum hasil final dilaporkan.

Pemakaian:
    python -m ml.make_synthetic
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from ml.features import ACARA, DURASI, DURASI_HARI, ROOT, build_pairs, load_catalog

SYN_DIR = ROOT / "data" / "synthetic"
LABEL_DIR = ROOT / "data" / "labeling"

P_ACARA = [0.25, 0.20, 0.10, 0.15, 0.15, 0.15]
P_GAYA = {  # urutan: vintage, jernih, instan
    # Disesuaikan dengan mix permintaan riil di form booking (6 bulan terakhir):
    # mirrorless (M10 + X-A3) ~61%, digicam ~38%, Instax ~1%.
    "default": [0.37, 0.55, 0.08],
    "wisuda": [0.25, 0.70, 0.05],
    "konten": [0.30, 0.65, 0.05],
    "konser": [0.40, 0.57, 0.03],
}
P_PENGALAMAN = [0.60, 0.30, 0.10]          # pemula, menengah, mahir
P_DURASI = [0.17, 0.67, 0.11, 0.05]         # dari proporsi data form booking


def generate_needs(n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    acara = rng.choice(ACARA, size=n, p=P_ACARA)
    gaya = [rng.choice(["vintage", "jernih", "instan"], p=P_GAYA.get(a, P_GAYA["default"])) for a in acara]
    pengalaman = rng.choice(["pemula", "menengah", "mahir"], size=n, p=P_PENGALAMAN)
    durasi = rng.choice(DURASI, size=n, p=P_DURASI)
    # ASUMSI: budget harian median mengikuti kelas kamera yang diincar (digicam 40-45K, mirrorless 90K);
    # customer yang ingin foto instan sudah memperhitungkan paket paper (bundling 175K).
    median = pd.Series(gaya).map({"vintage": 60_000, "jernih": 90_000, "instan": 170_000}).to_numpy()
    per_hari = rng.lognormal(mean=np.log(median), sigma=0.40, size=n)
    faktor = np.array([0.65 if d == "6_jam" else DURASI_HARI[d] for d in durasi])
    budget = (np.round(per_hari * faktor / 5_000) * 5_000).clip(min=20_000).astype(int)
    return pd.DataFrame({
        "skenario_id": [f"S{seed}-{i:04d}" for i in range(n)],
        "acara": acara, "gaya": gaya, "pengalaman": pengalaman,
        "durasi": durasi, "budget": budget,
    })


def simulasi_penilaian_pemilik(pairs: pd.DataFrame, seed: int) -> pd.Series:
    """ASUMSI tim tentang cara pemilik menilai kecocokan kamera. Bukan data nyata."""
    rng = np.random.default_rng(seed)
    p = pairs
    u = np.zeros(len(p))
    rasio = p.harga_total / p.budget
    u += np.where(rasio > 1, -2.5 - 2 * (rasio - 1), 0.5)
    u += np.select(
        [p.gaya == "vintage", p.gaya == "jernih", p.gaya == "instan"],
        [np.where(p.tampilan_vintage == 1, 2.0, -0.5),
         np.where(p.sensor_besar == 1, 2.0, np.where(p.resolusi_mp >= 16, 0.5, -0.5)),
         np.where(p.cetak_instan == 1, 3.0, -1.5)],
    )
    u += np.select(
        [p.pengalaman == "pemula", p.pengalaman == "mahir"],
        [np.where(p.ramah_pemula == 1, 0.8, -0.8), np.where(p.lensa_ganti == 1, 1.0, 0.0)],
        default=0.0,
    )
    u += np.where((p.acara == "konten") & (p.layar_selfie == 1), 1.0, 0.0)
    u += np.where((p.acara == "wisuda") & (p.sensor_besar == 1), 0.6, 0.0)
    u += np.where((p.acara == "konser") & (p.resolusi_mp >= 16), 0.4, 0.0)
    u += np.where((p.acara == "sehari_hari") & (p.ramah_pemula == 1), 0.3, 0.0)
    u += rng.normal(0, 0.7, size=len(p))
    return (u >= 1.5).astype(int)


def write_owner_template(catalog: pd.DataFrame, n: int = 80, seed: int = 99) -> None:
    needs = generate_needs(n, seed)
    wb = Workbook()
    ws = wb.active
    ws.title = "Label"
    headers = ["skenario_id", "acara", "gaya", "pengalaman", "durasi", "budget (Rp)",
               "pilihan_1", "pilihan_2", "pilihan_3", "catatan pemilik"]
    ws.append(headers)
    for r in needs.itertuples(index=False):
        ws.append([r.skenario_id, r.acara, r.gaya, r.pengalaman, r.durasi, int(r.budget)])
    fill = PatternFill("solid", fgColor="FFF2CC")
    for c in ws[1]:
        c.font = Font(bold=True)
    for row in ws.iter_rows(min_row=2, min_col=7, max_col=10):
        for c in row:
            c.fill = fill
    widths = [13, 15, 10, 12, 9, 12, 30, 30, 30, 30]
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    ws.freeze_panes = "A2"

    ref = wb.create_sheet("Kamera")
    ref.append(["nama (pilih dari dropdown)", "camera_id", "harga 6 jam", "harga 1 hari"])
    for r in catalog.itertuples(index=False):
        ref.append([r.nama, r.camera_id, int(r.harga_6jam), int(r.harga_1hari)])
    dv = DataValidation(type="list", formula1=f"=Kamera!$A$2:$A${len(catalog) + 1}", allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"G2:I{n + 1}")

    info = wb.create_sheet("Petunjuk", 0)
    lines = [
        "Petunjuk untuk pemilik Oldvibescam",
        "",
        "Setiap baris di sheet 'Label' adalah contoh kebutuhan customer (data karangan, bukan customer asli).",
        "Untuk tiap baris, pilih sampai 3 kamera yang menurut Bli PALING COCOK di kolom kuning (pilihan_1 = paling cocok).",
        "Boleh isi 1 atau 2 saja kalau memang hanya itu yang cocok. Kosongkan kalau tidak ada yang cocok.",
        "Pertimbangkan budget. Harga di sheet 'Kamera' diambil dari pricelist (digicam/Instax per 24 jam). Kalau ada yang salah, tolong koreksi di sheet itu.",
        "Untuk gaya 'instan', budget sudah termasuk paper (bundling Instax + paper isi 10 = 175K).",
        "Arti 'gaya': vintage = hasil khas digicam/Y2K, jernih = tajam & detail, instan = langsung cetak.",
        "Estimasi waktu: 30-45 menit. Terima kasih!",
    ]
    for ln in lines:
        info.append([ln])
    info["A1"].font = Font(bold=True, size=13)
    info.column_dimensions["A"].width = 120
    for row in info.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True)

    LABEL_DIR.mkdir(parents=True, exist_ok=True)
    wb.save(LABEL_DIR / "template_label_pemilik.xlsx")


def main() -> None:
    catalog = load_catalog()
    needs = generate_needs(400, seed=7)
    pairs = build_pairs(needs, catalog)
    pairs["label"] = simulasi_penilaian_pemilik(pairs, seed=7)

    SYN_DIR.mkdir(parents=True, exist_ok=True)
    needs.to_csv(SYN_DIR / "skenario_sintetis.csv", index=False)
    pairs[["skenario_id", "camera_id", "label"]].to_csv(SYN_DIR / "label_sementara.csv", index=False)
    write_owner_template(catalog)

    pos = pairs.groupby("skenario_id")["label"].sum()
    print(f"Skenario: {len(needs)} | pasangan: {len(pairs)} | label positif: {pairs.label.mean():.1%}")
    print("Jumlah kamera cocok per skenario:", pos.value_counts().sort_index().to_dict())


if __name__ == "__main__":
    main()
