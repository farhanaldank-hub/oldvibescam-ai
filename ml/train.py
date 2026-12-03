"""Latih dan bandingkan model rekomendasi kamera, lalu simpan model terbaik.

Rumusan: untuk setiap pasangan (kebutuhan customer x kamera), prediksi apakah kamera
"cocok" (1) atau tidak (0). Rekomendasi = kamera diurutkan berdasarkan probabilitas cocok.

Pemakaian:
    python -m ml.train                     # pakai label sementara (sintetis)
    python -m ml.train --labels validasi   # latih & uji hanya dengan label validasi (80 skenario)
    python -m ml.train --labels gabungan   # latih sintetis, uji dengan label validasi (DIREKOMENDASIKAN)
"""
from __future__ import annotations

import argparse
import json
from datetime import date

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.features import FEATURE_SETS, ROOT, build_pairs, feature_columns, load_catalog

MODEL_DIR = ROOT / "models"
K = 3
SEED = 42


# ---------------------------------------------------------------- data
def load_dataset(labels: str) -> pd.DataFrame:
    catalog = load_catalog()
    if labels == "validasi":
        needs = pd.read_csv(ROOT / "data" / "labeling" / "skenario_validasi.csv")
        lab = pd.read_csv(ROOT / "data" / "labeling" / "label_validasi.csv")[["skenario_id", "camera_id", "label"]]
    else:
        needs = pd.read_csv(ROOT / "data" / "synthetic" / "skenario_sintetis.csv")
        lab = pd.read_csv(ROOT / "data" / "synthetic" / "label_sementara.csv")
    pairs = build_pairs(needs, catalog)
    return pairs.merge(lab, on=["skenario_id", "camera_id"], how="inner")


def preprocessor(feature_set: str) -> ColumnTransformer:
    fs = FEATURE_SETS[feature_set]
    return ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), fs["cat"]),
        ("num", StandardScaler(), fs["num"]),
    ])


# ---------------------------------------------------------------- metrik
def ranking_metrics(df: pd.DataFrame, score_col: str, k: int = K) -> dict:
    p_at_k, hit1, ndcg, over_budget = [], [], [], []
    for _, g in df.groupby("skenario_id"):
        g = g.sort_values(score_col, ascending=False)
        top = g.head(k)
        over_budget.append(1 - top["dalam_budget"].mean())
        n_rel = int(g["label"].sum())
        if n_rel == 0:  # skenario tanpa kamera cocok tidak dihitung untuk metrik ranking
            continue
        rel = top["label"].to_numpy()
        p_at_k.append(rel.sum() / min(k, n_rel))
        hit1.append(rel[0])
        disc = 1 / np.log2(np.arange(2, len(rel) + 2))
        ideal = (1 / np.log2(np.arange(2, min(k, n_rel) + 2))).sum()
        ndcg.append((rel * disc).sum() / ideal)
    return {
        f"precision@{k}": float(np.mean(p_at_k)),
        "hit@1": float(np.mean(hit1)),
        f"ndcg@{k}": float(np.mean(ndcg)),
        f"top{k}_di_atas_budget": float(np.mean(over_budget)),
    }


def classif_metrics(y, proba) -> dict:
    return {"roc_auc": float(roc_auc_score(y, proba)), "f1": float(f1_score(y, proba >= 0.5))}


# ---------------------------------------------------------------- utama
def main(labels: str) -> None:
    if labels == "gabungan":
        # Latih dengan skenario sintetis, uji dengan label validasi yang dibuat dengan aturan berbeda (AE/pemilik)
        train, test = load_dataset("sementara"), load_dataset("validasi")
        data = pd.concat([train, test], ignore_index=True)
    else:
        data = load_dataset(labels)
        split = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=SEED)
        tr_idx, te_idx = next(split.split(data, data["label"], groups=data["skenario_id"]))
        train, test = data.iloc[tr_idx].copy(), data.iloc[te_idx].copy()
    train, test = train.copy(), test.copy()
    assert not set(train.skenario_id) & set(test.skenario_id), "kebocoran skenario"

    print(f"Label: {labels} | train {train.skenario_id.nunique()} skenario, test {test.skenario_id.nunique()} skenario")
    print(f"Proporsi label positif (train): {train.label.mean():.1%}  -> "
          f"{'seimbang, tidak perlu penanganan' if 0.3 <= train.label.mean() <= 0.7 else 'TIDAK seimbang, pakai class_weight'}")

    rng = np.random.default_rng(SEED)
    results, fitted = [], {}

    # Baseline (bukan model AI, hanya pembanding)
    test["s_acak"] = rng.random(len(test))
    test["s_populer"] = test["popularitas"]
    for name, col in [("Baseline: acak", "s_acak"), ("Baseline: paling populer", "s_populer")]:
        results.append({"model": name, "fitur": "-", **ranking_metrics(test, col),
                        **classif_metrics(test.label, test[col].rank(pct=True))})

    balanced = None if 0.3 <= train.label.mean() <= 0.7 else "balanced"
    candidates = {
        "Logistic Regression": (LogisticRegression(max_iter=2000, class_weight=balanced),
                                {"clf__C": [0.1, 1.0, 10.0]}),
        "Random Forest": (RandomForestClassifier(random_state=SEED, class_weight=balanced, n_jobs=-1),
                          {"clf__n_estimators": [200, 400], "clf__max_depth": [None, 6, 10],
                           "clf__min_samples_leaf": [1, 5]}),
    }
    for model_name, (est, grid) in candidates.items():
        for fs in FEATURE_SETS:
            pipe = Pipeline([("prep", preprocessor(fs)), ("clf", est)])
            search = GridSearchCV(pipe, grid, scoring="roc_auc", cv=GroupKFold(n_splits=5), n_jobs=-1)
            search.fit(train[feature_columns(fs)], train["label"], groups=train["skenario_id"])
            col = f"s_{model_name}_{fs}"
            test[col] = search.best_estimator_.predict_proba(test[feature_columns(fs)])[:, 1]
            row = {"model": model_name, "fitur": fs, **ranking_metrics(test, col),
                   **classif_metrics(test.label, test[col].to_numpy()),
                   "cv_roc_auc": float(search.best_score_),
                   "param_terbaik": {k.replace("clf__", ""): v for k, v in search.best_params_.items()}}
            results.append(row)
            fitted[(model_name, fs)] = search.best_estimator_

    res = pd.DataFrame(results)
    ai = res[res.model.isin(candidates.keys())]
    best = ai.sort_values([f"precision@{K}", f"ndcg@{K}", "roc_auc"], ascending=False).iloc[0]
    best_pipe = fitted[(best.model, best.fitur)]

    # Latih ulang model terpilih di seluruh data dengan parameter terbaik
    final = best_pipe.fit(data[feature_columns(best.fitur)], data["label"])
    version = f"{'rf' if best.model.startswith('Random') else 'lr'}-{best.fitur}-{labels}-{date.today():%Y%m%d}"
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump({"pipeline": final, "feature_set": best.fitur, "model_name": best.model,
                 "version": version, "labels": labels}, MODEL_DIR / "recommender.joblib")

    cols = ["model", "fitur", f"precision@{K}", "hit@1", f"ndcg@{K}", f"top{K}_di_atas_budget", "roc_auc", "f1"]
    table = res[cols].copy()
    for c in cols[2:]:
        table[c] = table[c].map(lambda v: f"{v:.3f}")
    md = table.to_markdown(index=False)
    (MODEL_DIR / "perbandingan_model.md").write_text(
        f"# Perbandingan model ({labels})\n\nData uji: {test.skenario_id.nunique()} skenario yang disisihkan "
        f"(tidak dipakai saat training). Metrik ranking dihitung pada skenario yang punya >=1 kamera cocok.\n\n"
        f"{md}\n\n**Model terpilih:** {best.model} dengan fitur `{best.fitur}` "
        f"(precision@{K} tertinggi). Versi: `{version}`.\n", encoding="utf-8")
    (MODEL_DIR / "metrics.json").write_text(json.dumps(
        {"labels": labels, "version": version, "terpilih": {"model": best.model, "fitur": best.fitur},
         "hasil": results}, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print("\n" + md)
    print(f"\nModel terpilih: {best.model} / {best.fitur} -> models/recommender.joblib ({version})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", choices=["sementara", "validasi", "gabungan"], default="sementara")
    main(ap.parse_args().labels)
