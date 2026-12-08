"""Layanan REST API rekomendasi kamera + asisten chat Oldvibescam (tim AE).

Jalankan lokal:
    uvicorn app.main:app --reload --port 8000
Dokumentasi interaktif: http://localhost:8000/docs
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app import fallback
from app.chat import ChatEngine
from app.intent import IntentModel
from app.llm import LLMClient
from app.rag import KnowledgeBase
from app.prompts import OFF_TOPIC_MESSAGE, PROMPT_VERSION
from app.recommender import Recommender, UnknownCameraError
from app.schemas import (ChatRequest, ChatResponse, HealthResponse, IntentRequest, IntentResponse,
                         KebutuhanParsial, ParseRequest, ParseResponse, RecommendRequest, RecommendResponse,
                         Rekomendasi)
from ml.features import ACARA, DURASI, GAYA, PENGALAMAN, ROOT

try:  # baca .env saat pengembangan lokal (opsional)
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("api")

STATE: dict = {"recommender": None, "llm": None, "intent": None, "kb": None}


@asynccontextmanager
async def lifespan(_: FastAPI):
    model_path = Path(os.getenv("MODEL_PATH", ROOT / "models" / "recommender.joblib"))
    try:
        STATE["recommender"] = Recommender(model_path)
        log.info("Model dimuat: %s", STATE["recommender"].version)
    except Exception:
        log.exception("Model gagal dimuat dari %s", model_path)
    STATE["llm"] = LLMClient()
    log.info("LLM provider=%s configured=%s", STATE["llm"].provider, STATE["llm"].configured)
    try:
        STATE["intent"] = IntentModel(ROOT / "models" / "intent.joblib")
        log.info("Model intent dimuat: %s", STATE["intent"].version)
    except Exception:
        log.exception("Model intent gagal dimuat")
    try:
        STATE["kb"] = KnowledgeBase(llm=STATE["llm"])
        log.info("RAG siap: %d dokumen, backend %s", len(STATE["kb"].docs), STATE["kb"].backend)
    except Exception:
        log.exception("RAG gagal dimuat")
    yield


app = FastAPI(
    title="Oldvibescam – API Rekomendasi Kamera",
    version="1.0.0",
    description=("Model rekomendasi + model intent buatan tim (AE A26-CS224), RAG pengetahuan toko, "
                 "dan Gemini untuk memahami input serta menulis jawaban."),
    lifespan=lifespan,
)

origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["*"])


# ------------------------------------------------------------------ error
class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, detail=None):
        self.status, self.code, self.message, self.detail = status, code, message, detail


def _err(status: int, code: str, message: str, detail=None) -> JSONResponse:
    body = {"error": {"code": code, "message": message}}
    if detail is not None:
        body["error"]["detail"] = detail
    return JSONResponse(status_code=status, content=body)


@app.exception_handler(ApiError)
async def _api_error(_: Request, exc: ApiError):
    return _err(exc.status, exc.code, exc.message, exc.detail)


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError):
    detail = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return _err(422, "VALIDATION_ERROR", "Input tidak valid.", detail)


@app.exception_handler(Exception)
async def _unhandled(_: Request, exc: Exception):
    log.exception("Error tak terduga")
    return _err(500, "INTERNAL_ERROR", "Terjadi kesalahan di server. Silakan coba lagi.")


def require_key(x_api_key: str | None = Header(default=None)):
    """Kunci antar-server opsional: aktif hanya jika env SERVICE_API_KEY diisi."""
    expected = os.getenv("SERVICE_API_KEY")
    if expected and x_api_key != expected:
        raise ApiError(401, "UNAUTHORIZED", "Header X-API-Key tidak ada atau salah.")


def _recommender() -> Recommender:
    rec = STATE["recommender"]
    if rec is None:
        raise ApiError(503, "MODEL_NOT_READY", "Model rekomendasi belum siap. Coba lagi beberapa saat.")
    return rec


# ------------------------------------------------------------------ routes
@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health", response_model=HealthResponse, tags=["sistem"])
def health():
    rec, llm, it, kb = STATE["recommender"], STATE["llm"], STATE["intent"], STATE["kb"]
    return HealthResponse(
        status="ok" if (rec and it and kb) else "degraded", model_loaded=rec is not None,
        model_version=rec.version if rec else None,
        intent_model_version=it.version if it else None, rag_backend=kb.backend if kb else None,
        llm_provider=llm.provider if llm else "none", llm_configured=bool(llm and llm.configured),
        prompt_version=PROMPT_VERSION)


@app.get("/api/v1/cameras", tags=["rekomendasi"])
def cameras():
    rec = _recommender()
    cols = ["camera_id", "nama", "tipe", "harga_6jam", "harga_1hari"]
    return {"kamera": rec.catalog[cols].to_dict(orient="records"),
            "pilihan": {"acara": ACARA, "gaya": GAYA, "pengalaman": PENGALAMAN, "durasi": DURASI}}


@app.post("/api/v1/parse-need", response_model=ParseResponse, tags=["rekomendasi"], dependencies=[Depends(require_key)])
def parse_need(req: ParseRequest):
    llm: LLMClient = STATE["llm"]
    hasil = llm.parse_need(req.text) if llm else None
    sumber = "llm"
    if hasil is None:
        hasil, sumber = fallback.parse_need(req.text), "fallback"
    luar = bool(hasil.pop("di_luar_konteks", False))
    keb = KebutuhanParsial() if luar else KebutuhanParsial.model_validate(hasil)
    kosong = [k for k, v in keb.model_dump().items() if v is None]
    return ParseResponse(kebutuhan=keb, field_kosong=kosong, sumber=sumber, di_luar_konteks=luar,
                         pesan=OFF_TOPIC_MESSAGE if luar else None)


@app.post("/api/v1/recommend", response_model=RecommendResponse, tags=["rekomendasi"], dependencies=[Depends(require_key)])
def recommend(req: RecommendRequest):
    rec = _recommender()
    keb = req.kebutuhan.model_dump()
    try:
        ranked, pesan = rec.rank(keb, req.available_ids, req.top_k)
    except UnknownCameraError as e:
        raise ApiError(422, "UNKNOWN_CAMERA_ID", str(e), {"camera_id": e.ids})

    rows = ranked.to_dict(orient="records")
    alasan, sumber = {}, "none"
    if req.with_explanation and rows:
        facts = [{"camera_id": r["camera_id"], "nama": r["nama"], "tipe": r["tipe"],
                  "resolusi_mp": r["resolusi_mp"], "harga": int(r["harga_total"]),
                  "harga_teks": fallback.rupiah(r["harga_total"]),
                  "dalam_budget": bool(r["dalam_budget"]), "cocok_gaya": bool(r["cocok_gaya"]),
                  "ramah_pemula": bool(r["ramah_pemula"]), "layar_selfie": bool(r["layar_selfie"]),
                  "lensa_ganti": bool(r["lensa_ganti"]), "cetak_instan": bool(r["cetak_instan"])}
                 for r in rows]
        llm: LLMClient = STATE["llm"]
        alasan = (llm.explain(keb, facts) if llm else None) or {}
        sumber = "llm" if alasan else "template"
        if not alasan:
            alasan = {r["camera_id"]: fallback.template_reason(r, keb) for r in rows}

    return RecommendResponse(
        rekomendasi=[Rekomendasi(camera_id=r["camera_id"], nama=r["nama"], skor=round(float(r["skor"]), 3),
                                 harga=int(r["harga_total"]), dalam_budget=bool(r["dalam_budget"]),
                                 alasan=alasan.get(r["camera_id"])) for r in rows],
        pesan=pesan, sumber_penjelasan=sumber, model_version=rec.version)


@app.post("/api/v1/predict-intent", response_model=IntentResponse, tags=["asisten chat"],
          dependencies=[Depends(require_key)])
def predict_intent(req: IntentRequest):
    it = STATE["intent"]
    if it is None:
        raise ApiError(503, "MODEL_NOT_READY", "Model intent belum siap. Coba lagi beberapa saat.")
    intent, conf, semua = it.predict(req.text)
    return IntentResponse(intent=intent, confidence=conf, semua=semua, model_version=it.version)


@app.post("/api/v1/chat", response_model=ChatResponse, tags=["asisten chat"], dependencies=[Depends(require_key)])
def chat(req: ChatRequest):
    rec, it, kb = _recommender(), STATE["intent"], STATE["kb"]
    if it is None or kb is None:
        raise ApiError(503, "MODEL_NOT_READY", "Asisten chat belum siap. Coba lagi beberapa saat.")
    if req.available_ids is not None:
        unknown = sorted(set(req.available_ids) - set(rec.camera_ids))
        if unknown:
            raise ApiError(422, "UNKNOWN_CAMERA_ID", f"camera_id tidak dikenal: {', '.join(unknown)}", {"camera_id": unknown})
    engine = ChatEngine(it, rec, kb, STATE["llm"])
    out = engine.handle(req.pesan, [g.model_dump() for g in req.riwayat],
                        req.konteks.model_dump() if req.konteks else None, req.available_ids)
    return ChatResponse(**out)
