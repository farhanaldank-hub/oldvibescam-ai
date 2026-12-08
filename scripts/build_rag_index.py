"""Bangun indeks vektor FAISS dari pengetahuan toko memakai model embedding Gemini.

Jalankan SETIAP KALI data/rag/pengetahuan_toko.csv berubah (butuh GEMINI_API_KEY di .env):
    python scripts/build_rag_index.py
Hasil: data/rag/gemini.faiss + data/rag/gemini_meta.json → ikut di-upload ke GitHub.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

import faiss  # noqa: E402

from app.llm import LLMClient  # noqa: E402
from app.rag import GEMINI_INDEX, GEMINI_META, KnowledgeBase, _normalize  # noqa: E402


def main() -> None:
    llm = LLMClient()
    if not llm.configured or llm.provider != "gemini":
        sys.exit("GEMINI_API_KEY belum diisi atau LLM_PROVIDER bukan gemini. Indeks tidak dibangun.")
    kb = KnowledgeBase(llm=None)
    print(f"Membuat embedding {len(kb.texts)} dokumen dengan {llm.embed_model} (dimensi {llm.embed_dim})...")
    vecs = llm.embed(kb.texts, task="RETRIEVAL_DOCUMENT")
    if vecs is None:
        sys.exit("Embedding gagal. Cek log di atas (nama model embedding? kuota?). "
                 "Tips: isi GEMINI_EMBED_MODEL di .env sesuai model embedding yang tersedia di Google AI Studio.")
    vecs = _normalize(vecs)
    index = faiss.IndexFlatIP(vecs.shape[1])
    index.add(vecs)
    faiss.write_index(index, str(GEMINI_INDEX))
    GEMINI_META.write_text(json.dumps({"model": llm.embed_model, "dim": int(vecs.shape[1]),
                                       "ids": kb.docs["id"].tolist(), "dibuat": f"{datetime.now():%Y-%m-%d %H:%M}"},
                                      indent=2), encoding="utf-8")
    print(f"✅ Indeks tersimpan: {GEMINI_INDEX.name} ({index.ntotal} vektor) + {GEMINI_META.name}")
    print("Langkah berikutnya: python scripts/uji_rag.py")


if __name__ == "__main__":
    main()
