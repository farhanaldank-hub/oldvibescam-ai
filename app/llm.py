"""Lapisan LLM (fitur Gen AI berbasis API proprietary).

Peran LLM dibatasi pada:
1. parse_need  : memahami kalimat bebas customer -> kebutuhan terstruktur
2. explain     : menulis alasan rekomendasi dalam bahasa yang ramah
3. embed       : model embedding untuk RAG (Gemini)
4. answer_rag  : menjawab pertanyaan info toko HANYA dari dokumen yang ditemukan RAG

Ranking kamera TIDAK dilakukan oleh LLM, melainkan oleh model yang dilatih sendiri
(sesuai larangan Main Quest: API tidak boleh menggantikan model buatan tim).

Provider dipilih lewat env LLM_PROVIDER = gemini (default) | anthropic | none.
Semua kegagalan (timeout, kuota habis, jawaban tidak valid) mengembalikan None
sehingga pemanggil memakai fallback.
"""
from __future__ import annotations

import json
import logging
import os
import re

import numpy as np
from pydantic import ValidationError

from app.prompts import EXPLAIN_SYSTEM, PARSE_SYSTEM, RAG_SYSTEM
from app.schemas import KebutuhanParsial

log = logging.getLogger("llm")

def _extract_json(text: str) -> dict | None:
    text = text.strip()
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


class LLMClient:
    def __init__(self) -> None:
        self.provider = os.getenv("LLM_PROVIDER", "gemini").lower()
        self.timeout_s = float(os.getenv("LLM_TIMEOUT_S", "15"))
        self._client = None
        try:
            if self.provider == "gemini" and os.getenv("GEMINI_API_KEY"):
                from google import genai
                from google.genai import types
                self._types = types
                self.model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
                self.embed_model = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
                self.embed_dim = int(os.getenv("GEMINI_EMBED_DIM", "768"))
                self._client = genai.Client(
                    api_key=os.environ["GEMINI_API_KEY"],
                    # Gemini API menolak batas waktu < 10 detik
                    http_options=types.HttpOptions(timeout=int(max(self.timeout_s, 10) * 1000)))
            elif self.provider == "anthropic" and os.getenv("ANTHROPIC_API_KEY"):
                import anthropic
                self.model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
                self._client = anthropic.Anthropic(timeout=self.timeout_s, max_retries=0)
        except Exception:  # SDK belum terpasang / konfigurasi salah -> mode fallback
            log.exception("Gagal menyiapkan klien LLM; memakai fallback")
            self._client = None

    @property
    def configured(self) -> bool:
        return self._client is not None

    def _generate(self, system: str, user: str, max_tokens: int) -> str | None:
        if not self._client:
            return None
        try:
            if self.provider == "gemini":
                resp = self._client.models.generate_content(
                    model=self.model, contents=user,
                    config=self._types.GenerateContentConfig(
                        # model Gemini "thinking" ikut memakai jatah token output -> beri ruang lebih
                        system_instruction=system, temperature=0.2, max_output_tokens=max(max_tokens, 2048),
                        response_mime_type="application/json"))
                return resp.text
            resp = self._client.messages.create(
                model=self.model, max_tokens=max_tokens, system=system,
                messages=[{"role": "user", "content": user}])
            return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        except Exception as exc:  # timeout, 429 kuota habis, 5xx, dll.
            log.warning("Panggilan LLM gagal (%s): %s", type(exc).__name__, exc)
            return None

    def parse_need(self, text: str) -> dict | None:
        """Kembalikan dict kebutuhan + kunci `di_luar_konteks`, atau None jika LLM gagal."""
        raw = self._generate(PARSE_SYSTEM, f"Pesan: {json.dumps(text, ensure_ascii=False)}\nJSON:", max_tokens=300)
        data = _extract_json(raw) if raw else None
        if data is None:
            return None
        try:
            keb = KebutuhanParsial.model_validate(data).model_dump()
        except ValidationError:
            log.warning("Output parse LLM tidak valid: %s", data)
            return None
        keb["di_luar_konteks"] = bool(data.get("di_luar_konteks", False))
        return keb

    def explain(self, kebutuhan: dict, items: list[dict]) -> dict[str, str] | None:
        payload = {"kebutuhan_customer": kebutuhan, "kamera": items}
        raw = self._generate(EXPLAIN_SYSTEM, f"Data: {json.dumps(payload, ensure_ascii=False)}\nJSON:", max_tokens=600)
        data = _extract_json(raw) if raw else None
        if not data or not isinstance(data.get("alasan"), list):
            return None
        out = {a.get("camera_id"): str(a.get("teks", "")).strip()
               for a in data["alasan"] if isinstance(a, dict)}
        expected = {i["camera_id"] for i in items}
        if set(out) != expected or not all(out.values()):
            log.warning("Output explain LLM tidak lengkap")
            return None
        return {k: v[:300] for k, v in out.items()}

    def embed(self, texts: list[str], task: str = "RETRIEVAL_QUERY") -> np.ndarray | None:
        """Vektor embedding Gemini (task: RETRIEVAL_DOCUMENT / RETRIEVAL_QUERY), atau None jika gagal."""
        if not self._client or self.provider != "gemini":
            return None
        try:
            resp = self._client.models.embed_content(
                model=self.embed_model, contents=texts,
                config=self._types.EmbedContentConfig(task_type=task, output_dimensionality=self.embed_dim))
            return np.array([e.values for e in resp.embeddings], dtype="float32")
        except Exception as exc:
            log.warning("Embedding gagal (%s): %s", type(exc).__name__, exc)
            return None

    def answer_rag(self, question: str, docs: list[dict], history: list[dict] | None = None) -> dict | None:
        """Jawab pertanyaan customer hanya dari dokumen RAG. Kembalikan {"jawaban", "dipakai"} atau None."""
        payload = {"riwayat_singkat": (history or [])[-4:], "pertanyaan": question,
                   "dokumen": [{"id": d["id"], "isi": d["isi"]} for d in docs]}
        raw = self._generate(RAG_SYSTEM, f"Data: {json.dumps(payload, ensure_ascii=False)}\nJSON:", max_tokens=400)
        data = _extract_json(raw) if raw else None
        if not data or not str(data.get("jawaban", "")).strip():
            return None
        valid_ids = {d["id"] for d in docs}
        dipakai = [i for i in data.get("dipakai", []) if i in valid_ids]
        return {"jawaban": str(data["jawaban"]).strip()[:600], "dipakai": dipakai,
                "tidak_ada_info": bool(data.get("tidak_ada_info", False))}
