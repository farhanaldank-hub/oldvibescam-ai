"""Memuat model yang dilatih (models/recommender.joblib) dan menghasilkan ranking."""
from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd

from ml.features import build_pairs, feature_columns, load_catalog


class UnknownCameraError(ValueError):
    def __init__(self, ids: list[str]):
        super().__init__(f"camera_id tidak dikenal: {', '.join(ids)}")
        self.ids = ids


class Recommender:
    def __init__(self, model_path: Path):
        bundle = joblib.load(model_path)
        self.pipeline = bundle["pipeline"]
        self.feature_set = bundle["feature_set"]
        self.version = bundle["version"]
        self.catalog = load_catalog()

    @property
    def camera_ids(self) -> list[str]:
        return self.catalog["camera_id"].tolist()

    def rank(self, kebutuhan: dict, available_ids: list[str] | None, top_k: int) -> tuple[pd.DataFrame, str | None]:
        catalog = self.catalog
        if available_ids is not None:
            unknown = sorted(set(available_ids) - set(self.camera_ids))
            if unknown:
                raise UnknownCameraError(unknown)
            catalog = catalog[catalog["camera_id"].isin(available_ids)]
            if catalog.empty:
                return catalog.iloc[0:0], "Tidak ada kamera yang tersedia di tanggal ini."

        pairs = build_pairs(pd.DataFrame([kebutuhan]), catalog)
        pairs["skor"] = self.pipeline.predict_proba(pairs[feature_columns(self.feature_set)])[:, 1]
        # Aturan bisnis: kamera yang masuk budget selalu didahulukan, lalu urut skor model.
        ranked = pairs.sort_values(["dalam_budget", "skor"], ascending=[False, False]).head(top_k)
        pesan = None
        if not ranked["dalam_budget"].any():
            pesan = ("Belum ada kamera tersedia yang sesuai budget. "
                     "Berikut pilihan terdekat; coba naikkan budget atau pilih durasi lebih singkat.")
        return ranked, pesan
