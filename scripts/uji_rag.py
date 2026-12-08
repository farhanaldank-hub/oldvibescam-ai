"""Uji sistem RAG: ketepatan pencarian dokumen (hit@1, hit@3) dan ketepatan jawaban.

- 20 pertanyaan berjawaban pasti (data/rag/uji_rag.csv) + 10 pertanyaan di luar konteks (kontrol ambang skor).
- Backend yang diuji: TF-IDF (selalu) dan Gemini embedding (jika indeks + API key tersedia).
- Jika Gemini aktif, jawaban akhir juga dicek: apakah memuat kata kunci yang benar.
Hasil ditulis ke docs/hasil_uji_rag.md.

Pemakaian (dari folder proyek):
    python scripts/uji_rag.py
"""
from __future__ import annotations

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

import logging  # noqa: E402

import pandas as pd  # noqa: E402

logging.basicConfig(level=logging.WARNING)
from app.llm import LLMClient  # noqa: E402
from app.rag import KnowledgeBase  # noqa: E402

LUAR = ["siapa presiden indonesia", "resep nasi goreng", "rekomendasi hp 2 juta", "cuaca besok",
        "buatin kode python", "harga bitcoin", "cara diet", "film bagus apa", "lirik lagu terbaru", "cara bikin cv"]


def evaluate(kb: KnowledgeBase, backend: str, qa: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    rows = []
    for r in qa.itertuples(index=False):
        hits = kb.search(r.pertanyaan, k=3, backend=backend)
        ids = [h["id"] for h in hits]
        rows.append({"pertanyaan": r.pertanyaan, "benar": r.id_benar, "top3": ", ".join(ids),
                     "skor_top1": hits[0]["skor"] if hits else 0, "hit1": ids[:1] == [r.id_benar],
                     "hit3": r.id_benar in ids, "lolos_ambang": bool(hits and hits[0]["relevan"])})
    luar = [kb.search(q, k=1, backend=backend) for q in LUAR]
    ditolak = sum(1 for h in luar if not h or not h[0]["relevan"])
    df = pd.DataFrame(rows)
    return ({"backend": backend, "hit@1": df.hit1.mean(), "hit@3": df.hit3.mean(),
             "relevan_lolos_ambang": df.lolos_ambang.mean(), "luar_konteks_ditolak": ditolak / len(LUAR),
             "skor_benar_min": df.loc[df.hit1, "skor_top1"].min() if df.hit1.any() else 0,
             "skor_luar_max": max((h[0]["skor"] for h in luar if h), default=0)}, df)


def main() -> None:
    qa = pd.read_csv(ROOT / "data" / "rag" / "uji_rag.csv")
    llm = LLMClient()
    kb = KnowledgeBase(llm=llm)
    backends = ["tfidf"] + (["gemini"] if kb.gemini_index is not None and llm.configured else [])
    summaries, details = [], {}
    for b in backends:
        s, d = evaluate(kb, b, qa)
        summaries.append(s)
        details[b] = d
    lines = [f"# Hasil uji RAG", "", f"- Waktu uji: {datetime.now():%Y-%m-%d %H:%M}",
             f"- Dokumen pengetahuan: {len(kb.docs)} | Pertanyaan uji: {len(qa)} + {len(LUAR)} di luar konteks",
             f"- Backend utama saat ini: `{kb.backend}`", "",
             "## Ketepatan pencarian (retrieval)", "",
             pd.DataFrame(summaries).round(3).to_markdown(index=False), "",
             "`hit@1` = dokumen benar di urutan pertama · `hit@3` = dokumen benar ada di 3 teratas · "
             "`luar_konteks_ditolak` = pertanyaan di luar konteks yang skornya di bawah ambang (tidak dijawab dari dokumen).", ""]
    if "gemini" in details and llm.configured:
        ok = 0
        rows = []
        for r in qa.itertuples(index=False):
            hits = kb.search(r.pertanyaan, k=3)
            ans = llm.answer_rag(r.pertanyaan, [h for h in hits if h["relevan"]] or hits[:1])
            txt = ans["jawaban"] if ans else "(gagal)"
            benar = str(r.kata_kunci).lower() in txt.lower()
            ok += benar
            rows.append({"pertanyaan": r.pertanyaan, "jawaban": txt.replace("|", "/"), "memuat_kunci": "✅" if benar else "❌"})
        lines += ["## Ketepatan jawaban akhir (Gemini)", "",
                  f"**{ok}/{len(qa)} jawaban memuat informasi kunci yang benar.**", "",
                  pd.DataFrame(rows).to_markdown(index=False), ""]
    for b, d in details.items():
        lines += [f"## Rincian per pertanyaan ({b})", "",
                  d.assign(hit1=d.hit1.map({True: "✅", False: "❌"}), hit3=d.hit3.map({True: "✅", False: "❌"}))
                  .drop(columns=["lolos_ambang"]).to_markdown(index=False), ""]
    out = ROOT / "docs" / "hasil_uji_rag.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:14]))
    print(f"\nTersimpan: {out}")


if __name__ == "__main__":
    main()
