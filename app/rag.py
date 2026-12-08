"""RAG: mencari potongan pengetahuan toko yang paling relevan dengan pertanyaan customer.

Komponen (Side Quest Gen AI "sistem RAG"):
- Model embedding : Gemini embedding (utama). Cadangan otomatis: vektor TF-IDF karakter.
- Vector database : FAISS (IndexFlatIP, vektor dinormalisasi = cosine similarity).
- Model generation: Gemini (app/llm.py → answer_rag), dengan cadangan potongan dokumen apa adanya.

Indeks Gemini dibangun sekali di laptop (butuh API key):
    python scripts/build_rag_index.py
lalu file data/rag/gemini.faiss + gemini_meta.json ikut di-upload.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import faiss
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from ml.features import ROOT

log = logging.getLogger("rag")
RAG_DIR = ROOT / "data" / "rag"
KB_PATH = RAG_DIR / "pengetahuan_toko.csv"
GEMINI_INDEX = RAG_DIR / "gemini.faiss"
GEMINI_META = RAG_DIR / "gemini_meta.json"


import re

STOP = set("""kak kakak min admin ya yah dong sih deh nih aja saja apa apakah berapa brp gimana bagaimana gmn yang yg ada
bisa ga gak nggak enggak tidak mau aku aq saya kalau kalo kl itu ini dan di ke untuk buat dengan sama sm juga nya
mana kah tuh lah kok jadi atau oleh pas lagi udah sudah belum blm masih""".split())


def _clean(text: str) -> str:
    """Buang kata pengisi agar pencarian TF-IDF fokus pada kata bermakna (khusus cadangan TF-IDF)."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return " ".join(w for w in words if w not in STOP)


def doc_text(row) -> str:
    return f"{row['topik']}. {row['isi']}"


def _normalize(m: np.ndarray) -> np.ndarray:
    m = np.ascontiguousarray(m, dtype="float32")
    faiss.normalize_L2(m)
    return m


class KnowledgeBase:
    def __init__(self, llm=None, kb_path: Path = KB_PATH):
        self.llm = llm
        self.docs = pd.read_csv(kb_path)
        self.texts = [doc_text(r) for _, r in self.docs.iterrows()]
        # --- cadangan: TF-IDF karakter di FAISS (selalu tersedia, tanpa jaringan)
        self.tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, lowercase=True)
        mat = _normalize(self.tfidf.fit_transform([_clean(t) for t in self.texts]).toarray())
        self.tfidf_index = faiss.IndexFlatIP(mat.shape[1])
        self.tfidf_index.add(mat)
        self.tfidf_min = float(os.getenv("RAG_MIN_SCORE_TFIDF", "0.18"))
        # --- utama: indeks embedding Gemini yang dibangun sebelumnya
        self.gemini_index, self.gemini_meta = None, None
        self.gemini_min = float(os.getenv("RAG_MIN_SCORE", "0.55"))
        if GEMINI_INDEX.exists() and GEMINI_META.exists():
            meta = json.loads(GEMINI_META.read_text(encoding="utf-8"))
            if meta.get("ids") == self.docs["id"].tolist():
                self.gemini_index, self.gemini_meta = faiss.read_index(str(GEMINI_INDEX)), meta
            else:
                log.warning("Indeks Gemini tidak cocok dengan pengetahuan_toko.csv; jalankan ulang build_rag_index.py")

    @property
    def backend(self) -> str:
        if self.gemini_index is not None and self.llm is not None and self.llm.configured:
            return f"faiss+gemini-embedding ({self.gemini_meta.get('model')})"
        return "faiss+tfidf"

    def _hits(self, index, qvec, k, backend, min_score):
        scores, idx = index.search(qvec, k)
        out = []
        for s, i in zip(scores[0], idx[0]):
            if i < 0:
                continue
            r = self.docs.iloc[int(i)]
            out.append({"id": r["id"], "topik": r["topik"], "isi": r["isi"], "sumber": r["sumber"],
                        "skor": round(float(s), 3), "relevan": bool(s >= min_score), "backend": backend})
        return out

    def search(self, query: str, k: int = 3, backend: str | None = None) -> list[dict]:
        """Kembalikan k dokumen teratas (dengan tanda `relevan` berdasarkan ambang skor)."""
        use_gemini = backend in (None, "gemini") and self.gemini_index is not None and self.llm is not None
        if use_gemini:
            vec = self.llm.embed([query], task="RETRIEVAL_QUERY")
            if vec is not None and vec.shape[1] == self.gemini_index.d:
                return self._hits(self.gemini_index, _normalize(vec), k, "gemini", self.gemini_min)
            if backend == "gemini":
                return []
            log.warning("Embedding Gemini gagal, memakai cadangan TF-IDF")
        qvec = _normalize(self.tfidf.transform([_clean(query)]).toarray())
        return self._hits(self.tfidf_index, qvec, k, "tfidf", self.tfidf_min)
