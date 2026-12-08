from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Acara = Literal["wisuda", "acara_sekolah", "konser", "liburan", "konten", "sehari_hari"]
Gaya = Literal["vintage", "jernih", "instan"]
Pengalaman = Literal["pemula", "menengah", "mahir"]
Durasi = Literal["6_jam", "1_hari", "2_hari", "3_hari"]


class Kebutuhan(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "acara": "wisuda", "gaya": "vintage", "pengalaman": "pemula", "durasi": "1_hari", "budget": 75000}})
    acara: Acara
    gaya: Gaya
    pengalaman: Pengalaman
    durasi: Durasi
    budget: int = Field(ge=10_000, le=5_000_000, description="Total anggaran (Rp) untuk durasi tersebut")


class KebutuhanParsial(BaseModel):
    """Hasil parsing teks bebas: field yang tidak bisa disimpulkan bernilai null."""
    acara: Optional[Acara] = None
    gaya: Optional[Gaya] = None
    pengalaman: Optional[Pengalaman] = None
    durasi: Optional[Durasi] = None
    budget: Optional[int] = Field(default=None, ge=10_000, le=5_000_000)


class RecommendRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "kebutuhan": Kebutuhan.model_config["json_schema_extra"]["example"],
        "available_ids": ["cam-ixus230", "cam-ixus125", "cam-w810", "cam-xa3"],
        "top_k": 3, "with_explanation": True}})
    kebutuhan: Kebutuhan
    available_ids: Optional[list[str]] = Field(
        default=None, max_length=50,
        description="camera_id yang tersedia di tanggal pilihan (diisi FS). null = semua dianggap tersedia.")
    top_k: int = Field(default=3, ge=1, le=3)
    with_explanation: bool = True


class Rekomendasi(BaseModel):
    camera_id: str
    nama: str
    skor: float
    harga: int
    dalam_budget: bool
    alasan: Optional[str] = None


class RecommendResponse(BaseModel):
    rekomendasi: list[Rekomendasi]
    pesan: Optional[str] = None
    sumber_penjelasan: Literal["llm", "template", "none"]
    model_version: str


class ParseRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "text": "buat wisuda, aku pemula, budget 100rb sehari, mau hasil kayak foto jadul"}})
    text: str = Field(min_length=3, max_length=500)


class ParseResponse(BaseModel):
    kebutuhan: KebutuhanParsial
    field_kosong: list[str]
    sumber: Literal["llm", "fallback"]
    di_luar_konteks: bool = Field(default=False, description="true jika pesan tidak terkait sewa/pilih kamera")
    pesan: Optional[str] = Field(default=None, description="Pesan sopan untuk ditampilkan ke customer jika di luar konteks")


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    model_loaded: bool
    model_version: Optional[str]
    intent_model_version: Optional[str] = None
    rag_backend: Optional[str] = None
    llm_provider: str
    llm_configured: bool
    prompt_version: str


# ------------------------------------------------------------------ intent & chat
Intent = Literal["sapaan", "tanya_info", "minta_rekomendasi", "cek_jadwal", "keluhan", "di_luar_konteks"]
FieldKebutuhan = Literal["acara", "gaya", "pengalaman", "durasi", "budget"]


class IntentRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"text": "ada paket instax sama paper?"}})
    text: str = Field(min_length=1, max_length=500)


class IntentResponse(BaseModel):
    intent: Intent
    confidence: float
    semua: dict[str, float]
    model_version: str


class Giliran(BaseModel):
    peran: Literal["customer", "asisten"]
    teks: str = Field(max_length=1000)


class KonteksChat(BaseModel):
    """Status percakapan. Website menyimpan objek ini dari respons dan mengirimkannya lagi di pesan berikutnya."""
    kebutuhan: KebutuhanParsial = Field(default_factory=KebutuhanParsial)
    menunggu: Optional[FieldKebutuhan] = Field(default=None, description="Field yang sedang ditanyakan asisten")


class ChatRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "pesan": "kak mau sewa kamera buat wisuda, budget 100rb",
        "riwayat": [],
        "konteks": None,
        "available_ids": None}})
    pesan: str = Field(min_length=1, max_length=500)
    riwayat: list[Giliran] = Field(default_factory=list, max_length=10,
                                   description="Maks. 10 giliran terakhir, untuk konteks jawaban")
    konteks: Optional[KonteksChat] = None
    available_ids: Optional[list[str]] = Field(default=None, max_length=50,
                                               description="camera_id yang kosong di tanggal pilihan (diisi FS bila ada)")


class ChatResponse(BaseModel):
    balasan: str
    intent: Intent
    confidence: float
    aksi: Literal["none", "minta_info", "tampilkan_rekomendasi", "pilih_tanggal", "teruskan_ke_admin"]
    saran_balasan: list[str] = Field(default_factory=list, description="Tombol balasan cepat yang bisa ditampilkan")
    rekomendasi: list[Rekomendasi] = Field(default_factory=list)
    referensi: list[str] = Field(default_factory=list, description="ID dokumen pengetahuan yang dipakai (RAG)")
    konteks: KonteksChat
    di_luar_konteks: bool = False
    sumber_jawaban: Literal["llm", "template"]
    model_version: str
