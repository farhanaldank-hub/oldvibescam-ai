"""Tes pemetaan data DS (customer_needs) ke skema API AE."""
import typing

import pandas as pd

from app.schemas import Acara, Durasi, Gaya, Pengalaman
from ml.features import ROOT, load_catalog
from ml.import_ds_needs import CAM_MAP, convert


def _convert():
    raw = pd.read_csv(ROOT / "data" / "ds" / "customer_needs.csv")
    return raw, *convert(raw, load_catalog())


def test_nilai_hasil_pemetaan_sesuai_enum_api():
    raw, needs, labels, info = _convert()
    assert len(needs) == len(raw) - raw["skenario_uji"].notna().sum()
    assert set(needs.acara) <= set(typing.get_args(Acara))
    assert set(needs.gaya) <= set(typing.get_args(Gaya))
    assert set(needs.pengalaman) <= set(typing.get_args(Pengalaman))
    assert set(needs.durasi) <= set(typing.get_args(Durasi))
    assert set(labels.camera_id) == set(CAM_MAP.values())
    assert len(labels) == len(needs) * 7


def test_label_ds_terbawa_dan_tidak_melanggar_budget():
    raw, needs, labels, _ = _convert()
    contoh = raw[raw.skenario_uji.isna() & raw.label_kamera_relevan.notna()].iloc[0]
    sid = "DS-" + contoh.need_id.replace("ND-", "")
    pos = set(labels[(labels.skenario_id == sid) & (labels.label == 1)].camera_id)
    assert pos == {CAM_MAP[c] for c in contoh.label_kamera_relevan.split("|")}
    # Semua kamera berlabel cocok harus masuk budget hasil konversi
    from ml.features import build_pairs
    pairs = build_pairs(needs[["skenario_id", "acara", "gaya", "pengalaman", "durasi", "budget"]], load_catalog())
    pairs = pairs.merge(labels, on=["skenario_id", "camera_id"])
    assert ((pairs.label == 1) & (pairs.dalam_budget == 0)).sum() == 0
