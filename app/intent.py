"""Memuat model intent (models/intent.joblib) hasil ml/train_intent.py."""
from __future__ import annotations

import re
from pathlib import Path

import joblib

# Kata yang pasti terkait toko: mencegah pertanyaan toko salah dibuang sebagai "di luar konteks"
SHOP_WORDS = re.compile(r"(kamera|sewa|nyewa|order|pesan|pesen|booking|harga|denda|instax|digicam|mirrorless|"
                        r"m10|xa3|ixus|coolpix|w810|paper|cetak|ktp|jaminan|oldvibes|admin)", re.I)


class IntentModel:
    def __init__(self, path: Path):
        bundle = joblib.load(path)
        self.pipeline = bundle["pipeline"]
        self.version = bundle["version"]
        self.labels = list(self.pipeline.classes_)

    def predict(self, text: str) -> tuple[str, float, dict[str, float]]:
        proba = self.pipeline.predict_proba([text])[0]
        scores = {lab: round(float(p), 3) for lab, p in zip(self.labels, proba)}
        intent = max(scores, key=scores.get)
        # Pengaman: pertanyaan yang jelas menyebut hal toko tidak boleh ditolak sebagai di luar konteks
        if intent == "di_luar_konteks" and SHOP_WORDS.search(text):
            rest = {k: v for k, v in scores.items() if k != "di_luar_konteks"}
            intent = max(rest, key=rest.get)
        return intent, scores[intent], scores
