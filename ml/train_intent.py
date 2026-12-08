"""Latih & bandingkan model klasifikasi intent pesan customer (6 intent).

Data latih : data/intent/latih_sintetis.csv (+ data/intent/latih_tambahan.csv jika ada, mis. dari DS/pemilik)
Data uji   : data/intent/uji_manual.csv (90 pesan ditulis terpisah, tidak dipakai saat latih)
Metrik     : macro-F1 (semua intent sama penting), akurasi, F1 per intent, confusion matrix

Pemakaian:
    python -m ml.train_intent
"""
from __future__ import annotations

import json
from datetime import date

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV

from ml.features import ROOT

DATA = ROOT / "data" / "intent"
MODEL_DIR = ROOT / "models"
LABELS = ["sapaan", "tanya_info", "minta_rekomendasi", "cek_jadwal", "keluhan", "di_luar_konteks"]
SEED = 42


def load_train() -> pd.DataFrame:
    df = pd.read_csv(DATA / "latih_sintetis.csv")
    extra = DATA / "latih_tambahan.csv"
    if extra.exists():
        df = pd.concat([df, pd.read_csv(extra)], ignore_index=True)
    return df.dropna(subset=["text", "intent"])


def candidates() -> dict:
    word = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, lowercase=True)
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, lowercase=True)
    both = FeatureUnion([("w", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True)),
                         ("c", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True))])
    return {
        "A: TF-IDF kata + LogReg": (Pipeline([("vec", word), ("clf", LogisticRegression(max_iter=3000))]),
                                    {"clf__C": [1, 5, 20]}),
        "B: TF-IDF karakter + LogReg": (Pipeline([("vec", char), ("clf", LogisticRegression(max_iter=3000))]),
                                        {"clf__C": [1, 5, 20]}),
        "C: kata+karakter + LinearSVC": (Pipeline([("vec", both),
                                                   ("clf", CalibratedClassifierCV(LinearSVC(), cv=3))]),
                                         {"clf__estimator__C": [0.1, 0.5, 1]}),
    }


def main() -> None:
    train = load_train()
    test = pd.read_csv(DATA / "uji_manual.csv")
    print(f"Latih: {len(train)} kalimat ({train.intent.value_counts().min()}–{train.intent.value_counts().max()} per intent) | "
          f"Uji manual: {len(test)} kalimat")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    results, fitted = [], {}
    for name, (pipe, grid) in candidates().items():
        search = GridSearchCV(pipe, grid, scoring="f1_macro", cv=cv, n_jobs=-1)
        search.fit(train.text, train.intent)
        pred = search.best_estimator_.predict(test.text)
        row = {"model": name, "cv_macro_f1_sintetis": search.best_score_,
               "macro_f1_uji_manual": f1_score(test.intent, pred, average="macro"),
               "akurasi_uji_manual": accuracy_score(test.intent, pred),
               "param_terbaik": {k.split("__")[-1]: v for k, v in search.best_params_.items()}}
        results.append(row)
        fitted[name] = (search.best_estimator_, pred)
        print(f"{name:32s} CV={row['cv_macro_f1_sintetis']:.3f}  uji manual F1={row['macro_f1_uji_manual']:.3f}")

    res = pd.DataFrame(results).sort_values(["macro_f1_uji_manual", "akurasi_uji_manual"], ascending=False)
    best = res.iloc[0].model
    best_pipe, best_pred = fitted[best]
    final = best_pipe.fit(pd.concat([train.text]), pd.concat([train.intent]))  # latih ulang di seluruh data latih
    version = f"intent-{best[0].lower()}-{date.today():%Y%m%d}"
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump({"pipeline": final, "labels": LABELS, "version": version, "model_name": best}, MODEL_DIR / "intent.joblib")

    report = classification_report(test.intent, best_pred, labels=LABELS, output_dict=True, zero_division=0)
    cm = confusion_matrix(test.intent, best_pred, labels=LABELS)
    wrong = test.assign(prediksi=best_pred).query("intent != prediksi")
    table = res.assign(**{c: res[c].map(lambda v: f"{v:.3f}") for c in
                          ["cv_macro_f1_sintetis", "macro_f1_uji_manual", "akurasi_uji_manual"]})[
        ["model", "cv_macro_f1_sintetis", "macro_f1_uji_manual", "akurasi_uji_manual"]].to_markdown(index=False)
    per = pd.DataFrame({k: report[k] for k in LABELS}).T[["precision", "recall", "f1-score"]].round(3).to_markdown()
    cm_md = pd.DataFrame(cm, index=[f"asli: {l}" for l in LABELS], columns=LABELS).to_markdown()
    md = (f"# Perbandingan model intent\n\nData latih: {len(train)} kalimat sintetis (6 intent, seimbang). "
          f"Data uji: {len(test)} kalimat ditulis manual terpisah.\n\n{table}\n\n"
          f"**Model terpilih:** {best} (macro-F1 uji manual tertinggi). Versi `{version}`.\n\n"
          f"## F1 per intent (model terpilih)\n\n{per}\n\n## Confusion matrix\n\n{cm_md}\n\n"
          f"## Contoh salah tebak\n\n" + (wrong[["text", "intent", "prediksi"]].to_markdown(index=False) if len(wrong) else "Tidak ada.") + "\n")
    (MODEL_DIR / "perbandingan_intent.md").write_text(md, encoding="utf-8")
    (MODEL_DIR / "metrics_intent.json").write_text(json.dumps(
        {"version": version, "terpilih": best, "hasil": results}, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print("\n" + table + f"\n\nTerpilih: {best} → models/intent.joblib ({version})")
    print(f"Salah tebak di uji manual: {len(wrong)} dari {len(test)}")


if __name__ == "__main__":
    main()
