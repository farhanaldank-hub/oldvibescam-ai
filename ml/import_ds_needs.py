"""Ubah data kebutuhan customer dari tim DS (customer_needs.csv) ke skema model AE.

Sumber: notebook DS1 `02_synthetic_data_generation` (Aryoda), diserahkan 8 Des 2026.
Hasil:
    data/ds/skenario_ds.csv      skenario_id, acara, gaya, pengalaman, durasi, budget, + kolom asal DS
    data/ds/label_ds.csv         skenario_id, camera_id, label, peringkat, sumber_label
    data/ds/laporan_impor_ds.md  ringkasan pemetaan dan baris yang dibuang

Pemetaan (keputusan AE, dicatat di docs/keputusan_desain.md):
    camera_id    CAM-01..07 -> cam-m10, cam-xa3, cam-ixus125, cam-ixus230, cam-w810, cam-instaxevo, cam-coolpix
    acara        tujuan_foto panggung_jarak_jauh -> konser; travel -> liburan; lainnya -> sehari_hari; lainnya tetap
    gaya         estetik_vintage -> vintage; cetak_langsung -> instan; tujuan lain -> jernih
    pengalaman   SMA -> pemula; mahasiswa -> menengah; kreator -> mahir
    durasi       paket 6jam -> 6_jam; 1-3 hari -> n_hari; > 3 hari -> 3_hari (kontrak API membatasi 3 hari)
    budget       anggaran_per_hari x jumlah hari setelah dibatasi 3 (6 jam: anggaran apa adanya). Untuk gaya instan ditambah
                 biaya paket paper (125.000), karena anggaran DS hanya untuk sewa kamera.
Baris `skenario_uji` tidak dipakai untuk latih/uji (sesuai kamus data DS).

Pemakaian:  python -m ml.import_ds_needs
"""
from __future__ import annotations

import pandas as pd

from ml.features import ROOT, load_catalog

DS_DIR = ROOT / "data" / "ds"
CAM_MAP = {
    "CAM-01": "cam-m10", "CAM-02": "cam-xa3", "CAM-03": "cam-ixus125", "CAM-04": "cam-ixus230",
    "CAM-05": "cam-w810", "CAM-06": "cam-instaxevo", "CAM-07": "cam-coolpix",
}
ACARA_MAP = {"wisuda": "wisuda", "acara_sekolah": "acara_sekolah", "konten": "konten",
             "travel": "liburan", "lainnya": "sehari_hari"}
GAYA_MAP = {"estetik_vintage": "vintage", "cetak_langsung": "instan"}
PENGALAMAN_MAP = {"SMA": "pemula", "mahasiswa": "menengah", "kreator": "mahir"}


def convert(raw: pd.DataFrame, catalog: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    info = {"baris_awal": len(raw)}
    uji = raw["skenario_uji"].notna()
    info["dibuang_skenario_uji"] = int(uji.sum())
    df = raw[~uji].copy()

    acara = df["jenis_acara"].map(ACARA_MAP)
    acara[df["tujuan_foto"] == "panggung_jarak_jauh"] = "konser"
    gaya = df["tujuan_foto"].map(GAYA_MAP).fillna("jernih")
    hari = df["durasi_hari"].astype(int)
    info["durasi_lebih_3_hari_jadi_3"] = int((hari > 3).sum())
    hari_api = hari.clip(upper=3)
    durasi = pd.Series("6_jam", index=df.index).where(df["paket"] == "6jam", hari_api.astype(str) + "_hari")
    budget = df["anggaran_per_hari"] * hari_api.where(df["paket"] != "6jam", 1).clip(lower=1)
    cetak = float(catalog.set_index("camera_id").loc["cam-instaxevo", "biaya_paket_cetak"])
    budget = budget + (gaya == "instan") * cetak

    needs = pd.DataFrame({
        "skenario_id": "DS-" + df["need_id"].str.replace("ND-", "", regex=False),
        "acara": acara, "gaya": gaya, "pengalaman": df["segmen"].map(PENGALAMAN_MAP),
        "durasi": durasi, "budget": budget.astype(int),
        "ds_need_id": df["need_id"], "ds_jenis_acara": df["jenis_acara"], "ds_tujuan_foto": df["tujuan_foto"],
        "ds_prioritas_kualitas": df["prioritas_kualitas"], "ds_butuh_video": df["butuh_video"],
        "ds_anggaran_per_hari": df["anggaran_per_hari"], "ds_durasi_hari": hari,
    })
    assert needs[["acara", "gaya", "pengalaman"]].notna().all().all(), "ada nilai DS yang belum dipetakan"

    rows = []
    for (_, n), (_, r) in zip(needs.iterrows(), df.iterrows()):
        relevan = [] if pd.isna(r["label_kamera_relevan"]) else str(r["label_kamera_relevan"]).split("|")
        relevan = [CAM_MAP[c] for c in relevan]
        for cid in catalog["camera_id"]:
            rows.append({"skenario_id": n.skenario_id, "camera_id": cid, "label": int(cid in relevan),
                         "peringkat": relevan.index(cid) + 1 if cid in relevan else 0,
                         "sumber_label": "ds_" + r["sumber_label"]})
    labels = pd.DataFrame(rows)
    info.update({
        "skenario_dipakai": len(needs),
        "skenario_tanpa_kamera_cocok": int((labels.groupby("skenario_id").label.sum() == 0).sum()),
        "label_positif": float(labels.label.mean()),
        "acara": needs.acara.value_counts().to_dict(), "gaya": needs.gaya.value_counts().to_dict(),
        "pengalaman": needs.pengalaman.value_counts().to_dict(), "durasi": needs.durasi.value_counts().to_dict(),
    })
    return needs, labels, info


def main() -> None:
    catalog = load_catalog()
    raw = pd.read_csv(DS_DIR / "customer_needs.csv")
    needs, labels, info = convert(raw, catalog)
    needs.to_csv(DS_DIR / "skenario_ds.csv", index=False)
    labels.to_csv(DS_DIR / "label_ds.csv", index=False)

    def fmt(d):
        return ", ".join(f"{k} {v}" for k, v in d.items())

    (DS_DIR / "laporan_impor_ds.md").write_text(
        "# Laporan impor data DS (customer_needs)\n\n"
        "Sumber: `data/ds/customer_needs.csv` dari DS1 (Aryoda), notebook `02_synthetic_data_generation`, "
        "label dari aturan + noise. Kamus data: `data/ds/kamus_data.md`.\n\n"
        f"- Baris awal: {info['baris_awal']}\n"
        f"- Dibuang (`skenario_uji`, sesuai kamus data DS): {info['dibuang_skenario_uji']}\n"
        f"- Skenario dipakai: **{info['skenario_dipakai']}** ({info['skenario_tanpa_kamera_cocok']} tanpa kamera cocok)\n"
        f"- Durasi > 3 hari dijadikan `3_hari`: {info['durasi_lebih_3_hari_jadi_3']}\n"
        f"- Proporsi label positif: {info['label_positif']:.1%}\n\n"
        "## Sebaran setelah dipetakan\n\n"
        f"- acara: {fmt(info['acara'])}\n- gaya: {fmt(info['gaya'])}\n"
        f"- pengalaman: {fmt(info['pengalaman'])}\n- durasi: {fmt(info['durasi'])}\n\n"
        "## Pemetaan kolom DS → AE\n\n"
        "| DS | AE | Aturan |\n|---|---|---|\n"
        "| camera_id `CAM-01`…`CAM-07` | `cam-m10`… | M10, X-A3, IXUS 125, IXUS 230, W810, Instax Evo, Coolpix |\n"
        "| jenis_acara + tujuan_foto | acara | `panggung_jarak_jauh` → konser; travel → liburan; lainnya → sehari_hari |\n"
        "| tujuan_foto | gaya | estetik_vintage → vintage; cetak_langsung → instan; lainnya → jernih |\n"
        "| segmen | pengalaman | SMA → pemula; mahasiswa → menengah; kreator → mahir |\n"
        "| paket + durasi_hari | durasi | 6jam → 6_jam; >3 hari → 3_hari |\n"
        "| anggaran_per_hari | budget | × jumlah hari; gaya instan + 125.000 paket paper |\n"
        "| prioritas_kualitas, butuh_video | – | disimpan (kolom `ds_*`), belum dipakai model karena belum ada di kontrak API |\n",
        encoding="utf-8")
    print(f"OK: {info['skenario_dipakai']} skenario DS -> data/ds/skenario_ds.csv, label_ds.csv")


if __name__ == "__main__":
    main()
