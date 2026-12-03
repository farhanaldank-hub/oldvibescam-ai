"""Cek cepat apakah API key LLM (Gemini/Claude) berfungsi, tanpa menjalankan server.

Pemakaian (dari folder proyek, setelah mengisi .env):
    python scripts/cek_llm.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import logging  # noqa: E402

logging.basicConfig(level=logging.WARNING)

from app.llm import LLMClient  # noqa: E402


def main() -> None:
    llm = LLMClient()
    print(f"Provider: {llm.provider} | terkonfigurasi: {llm.configured}")
    if not llm.configured:
        sys.exit("API key belum diisi di .env (GEMINI_API_KEY atau ANTHROPIC_API_KEY). Mode fallback aktif.")
    print(f"Model: {llm.model} | timeout: {llm.timeout_s}s\n")

    t0 = time.perf_counter()
    hasil = llm.parse_need("kak mau sewa buat wisuda, pengen hasil kayak foto jadul, budget 60rb sehari, aku pemula")
    print(f"[1] parse_need ({time.perf_counter() - t0:.1f}s): {hasil}")

    t0 = time.perf_counter()
    luar = llm.parse_need("bisa bantu kerjain PR matematika?")
    print(f"[2] di luar konteks ({time.perf_counter() - t0:.1f}s): {luar}")

    t0 = time.perf_counter()
    alasan = llm.explain(
        {"acara": "wisuda", "gaya": "vintage", "pengalaman": "pemula", "durasi": "1_hari", "budget": 60000},
        [{"camera_id": "cam-ixus230", "nama": "Canon IXUS 230 HS", "tipe": "digicam", "resolusi_mp": 12.1,
          "harga": 45000, "dalam_budget": True, "cocok_gaya": True, "ramah_pemula": True,
          "layar_selfie": False, "lensa_ganti": False, "cetak_instan": False}])
    print(f"[3] explain ({time.perf_counter() - t0:.1f}s): {alasan}")

    gagal = [n for n, v in (("parse_need", hasil), ("luar konteks", luar), ("explain", alasan)) if v is None]
    if gagal:
        print(f"\n❌ Gagal: {', '.join(gagal)}. Cek log di atas (kuota habis? nama model salah? key salah?).")
        print("   Tips: cek nama model di Google AI Studio lalu isi GEMINI_MODEL di .env.")
        sys.exit(1)
    ok = hasil.get("acara") == "wisuda" and luar.get("di_luar_konteks") is True
    print("\n✅ LLM berfungsi." + ("" if ok else " (Catatan: isi jawaban perlu dicek manual.)"))


if __name__ == "__main__":
    main()
