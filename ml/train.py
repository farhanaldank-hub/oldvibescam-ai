"""Latih dan bandingkan model rekomendasi kamera, lalu simpan model terbaik.

Rumusan: untuk setiap pasangan (kebutuhan customer x kamera), prediksi apakah kamera
"cocok" (1) atau tidak (0). Rekomendasi = kamera diurutkan berdasarkan probabilitas cocok.

Pemakaian:
    python -m ml.train                     # pakai label sementara (sintetis)
    python -m ml.train --labels validasi   # latih & uji hanya dengan label validasi (80 skenario)
    python -m ml.train --labels gabungan   # latih sintetis AE, uji dengan label validasi
    python -m ml.train --labels ds         # DIREKOMENDASIKAN: pakai data DS (customer_needs), bandingkan
                                           # sumber data latih (AE / DS / DS+AE), uji di 2 data uji terpisah
                                           # (30% skenario DS yang disisihkan + 80 validasi AE)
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
    if labels == "ds":  # hasil python -m ml.import_ds_needs
        needs = pd.read_csv(ROOT / "data" / "ds" / "skenario_ds.csv")
        lab = pd.read_csv(ROOT / "data" / "ds" / "label_ds.csv")[["skenario_id", "camera_id", "label"]]
        needs = needs[["skenario_id", "acara", "gaya", "pengalaman", "durasi", "budget"]]
    elif labels == "validasi":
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


# ---------------------------------------------------------------- mode DS
def _candidates(balanced):
    return {
        "Logistic Regression": (LogisticRegression(max_iter=2000, class_weight=balanced),
                                {"clf__C": [0.1, 1.0, 10.0]}),
        "Random Forest": (RandomForestClassifier(random_state=SEED, class_weight=balanced, n_jobs=-1),
                          {"clf__n_estimators": [200, 400], "clf__max_depth": [None, 6, 10],
                           "clf__min_samples_leaf": [1, 5]}),
    }


def main_ds() -> None:
    """Bandingkan sumber data latih dan model, uji di dua data uji yang tidak pernah dilatih."""
    ds, ae, val = load_dataset("ds"), load_dataset("sementara"), load_dataset("validasi")
    split = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=SEED)
    tr_idx, te_idx = next(split.split(ds, ds["label"], groups=ds["skenario_id"]))
    ds_train, ds_test = ds.iloc[tr_idx].copy(), ds.iloc[te_idx].copy()
    tests = {"uji_DS": ds_test, "uji_AE": val.copy()}
    sources = {"AE": ae, "DS": ds_train, "DS+AE": pd.concat([ds_train, ae], ignore_index=True)}
    for name, t in tests.items():
        for sname, tr in sources.items():
            assert not set(tr.skenario_id) & set(t.skenario_id), f"kebocoran {sname}->{name}"
    print({k: v.skenario_id.nunique() for k, v in {**sources, **tests}.items()})

    rng = np.random.default_rng(SEED)
    rows, fitted = [], {}
    for tname, t in tests.items():
        t["s_acak"] = rng.random(len(t))
        t["s_populer"] = t["popularitas"]
        for bname, col in [("Baseline: acak", "s_acak"), ("Baseline: paling populer", "s_populer")]:
            rows.append({"data_latih": "-", "model": bname, "fitur": "-", "uji": tname,
                         **ranking_metrics(t, col), **classif_metrics(t.label, t[col].rank(pct=True))})

    for sname, tr in sources.items():
        pos = tr.label.mean()
        balanced = None if 0.3 <= pos <= 0.7 else "balanced"
        print(f"[{sname}] {tr.skenario_id.nunique()} skenario, label positif {pos:.1%}")
        for model_name, (est, grid) in _candidates(balanced).items():
            for fs in FEATURE_SETS:
                pipe = Pipeline([("prep", preprocessor(fs)), ("clf", est)])
                search = GridSearchCV(pipe, grid, scoring="roc_auc", cv=GroupKFold(n_splits=5), n_jobs=-1)
                search.fit(tr[feature_columns(fs)], tr["label"], groups=tr["skenario_id"])
                fitted[(sname, model_name, fs)] = (search.best_estimator_, search.best_params_)
                for tname, t in tests.items():
                    col = f"s_{sname}_{model_name}_{fs}"
                    t[col] = search.best_estimator_.predict_proba(t[feature_columns(fs)])[:, 1]
                    rows.append({"data_latih": sname, "model": model_name, "fitur": fs, "uji": tname,
                                 **ranking_metrics(t, col), **classif_metrics(t.label, t[col].to_numpy()),
                                 "param_terbaik": {k.replace("clf__", ""): v
                                                   for k, v in search.best_params_.items()}})

    res = pd.DataFrame(rows)
    p3, nd = f"precision@{K}", f"ndcg@{K}"
    wide = res.pivot_table(index=["data_latih", "model", "fitur"], columns="uji",
                           values=[p3, "hit@1", nd, f"top{K}_di_atas_budget", "roc_auc"], aggfunc="first")
    wide.columns = [f"{m}_{u}" for m, u in wide.columns]
    wide = wide.reset_index()
    wide["rata_p3"] = (wide[f"{p3}_uji_DS"] + wide[f"{p3}_uji_AE"]) / 2
    wide["rata_ndcg"] = (wide[f"{nd}_uji_DS"] + wide[f"{nd}_uji_AE"]) / 2
    # Skor pemilihan: precision@3 (isi top-3) dan ndcg@3 (urutan, kartu pertama paling dilihat) di kedua data uji
    wide["skor"] = (wide["rata_p3"] + wide["rata_ndcg"]) / 2
    ai = wide[wide.data_latih != "-"]
    best = ai.sort_values(["skor", "rata_p3"], ascending=False).iloc[0]
    best_pipe, best_params = fitted[(best.data_latih, best.model, best.fitur)]

    # Latih ulang model terpilih: seluruh data dari sumber terpilih + kedua data uji
    parts = [val]
    if "DS" in best.data_latih:
        parts.append(ds)
    if "AE" in best.data_latih:
        parts.append(ae)
    final_data = pd.concat(parts, ignore_index=True)
    final = best_pipe.fit(final_data[feature_columns(best.fitur)], final_data["label"])
    tag = best.data_latih.lower().replace("+", "")
    version = f"{'rf' if best.model.startswith('Random') else 'lr'}-{best.fitur}-{tag}-{date.today():%Y%m%d}"
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump({"pipeline": final, "feature_set": best.fitur, "model_name": best.model, "version": version,
                 "labels": f"ds ({best.data_latih})", "skenario_latih_final": int(final_data.skenario_id.nunique())},
                MODEL_DIR / "recommender.joblib")

    show = wide[["data_latih", "model", "fitur", f"{p3}_uji_DS", f"hit@1_uji_DS", f"{nd}_uji_DS",
                 f"{p3}_uji_AE", f"hit@1_uji_AE", f"{nd}_uji_AE", f"top{K}_di_atas_budget_uji_AE", "skor"]].copy()
    show = show.sort_values(["data_latih", "skor"], ascending=[True, False])
    show.columns = ["data latih", "model", "fitur", "p@3 DS", "hit@1 DS", "ndcg@3 DS",
                    "p@3 AE", "hit@1 AE", "ndcg@3 AE", "di atas budget AE", "skor"]
    for c in show.columns[3:]:
        show[c] = show[c].map(lambda v: f"{v:.3f}")
    md = show.to_markdown(index=False)
    n_ds_te, n_val = ds_test.skenario_id.nunique(), val.skenario_id.nunique()
    (MODEL_DIR / "perbandingan_model.md").write_text(
        "# Perbandingan model (data DS + AE)\n\n"
        f"- **Data latih yang dibandingkan:** `AE` = 400 skenario sintetis AE; `DS` = 70% skenario `customer_needs` "
        f"dari DS ({ds_train.skenario_id.nunique()} skenario); `DS+AE` = keduanya.\n"
        f"- **Uji DS:** {n_ds_te} skenario DS yang disisihkan (dibagi per skenario, tidak pernah dilatih).\n"
        f"- **Uji AE:** {n_val} skenario validasi berlabel AE dengan aturan berbeda (budget keras, zoom konser, stok M10).\n"
        "- Metrik ranking dihitung pada skenario yang punya >=1 kamera cocok. `skor` = rata-rata precision@3 dan ndcg@3 di kedua data uji (isi top-3 dan urutannya sama penting).\n\n"
        f"{md}\n\n**Model terpilih:** {best.model}, fitur `{best.fitur}`, data latih `{best.data_latih}` "
        f"(skor {best.skor:.3f}). Parameter: `{best_params}`. "
        f"Dilatih ulang dengan {final_data.skenario_id.nunique()} skenario. Versi: `{version}`.\n",
        encoding="utf-8")
    (MODEL_DIR / "metrics.json").write_text(json.dumps(
        {"labels": "ds", "version": version,
         "terpilih": {"model": best.model, "fitur": best.fitur, "data_latih": best.data_latih},
         "hasil": rows}, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print("\n" + md)
    print(f"\nModel terpilih: {best.data_latih} / {best.model} / {best.fitur} -> {version}")


# ---------------------------------------------------------------- utama
def main(labels: str) -> None:
    if labels == "ds":
        return main_ds()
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
    ap.add_argument("--labels", choices=["sementara", "validasi", "gabungan", "ds"], default="sementara")
    main(ap.parse_args().labels)
