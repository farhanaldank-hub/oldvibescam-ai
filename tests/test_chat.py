import os

import pytest
from fastapi.testclient import TestClient

os.environ["LLM_PROVIDER"] = "none"  # tes tanpa API sungguhan

from app.main import STATE, app  # noqa: E402
from app.rag import KnowledgeBase  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def chat(c, pesan, konteks=None, available_ids=None):
    r = c.post("/api/v1/chat", json={"pesan": pesan, "konteks": konteks, "available_ids": available_ids})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_lists_chat_components(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["intent_model_version"] and h["rag_backend"].startswith("faiss")


@pytest.mark.parametrize("text,intent", [
    ("halo kak", "sapaan"), ("syarat sewanya apa aja", "tanya_info"),
    ("rekomendasiin kamera buat wisuda dong", "minta_rekomendasi"), ("m10 kosong tanggal 20?", "cek_jadwal"),
    ("kameranya ga mau nyala", "keluhan"), ("resep nasi goreng dong", "di_luar_konteks"),
])
def test_predict_intent(client, text, intent):
    r = client.post("/api/v1/predict-intent", json={"text": text}).json()
    assert r["intent"] == intent and 0 <= r["confidence"] <= 1 and set(r["semua"]) >= {intent}


def test_shop_word_never_off_topic(client):
    r = client.post("/api/v1/predict-intent", json={"text": "cara order lewat mana ya"}).json()
    assert r["intent"] != "di_luar_konteks"


def test_greeting_and_thanks(client):
    assert "Halo kak" in chat(client, "halo kak")["balasan"]
    assert "Sama-sama" in chat(client, "makasih ya kak")["balasan"]


def test_off_topic_refused(client):
    r = chat(client, "bisa bantu kerjain pr matematika?")
    assert r["di_luar_konteks"] is True and r["rekomendasi"] == []


def test_complaint_forwarded(client):
    r = chat(client, "kameranya mati pas acara, kecewa banget")
    assert r["intent"] == "keluhan" and r["aksi"] == "teruskan_ke_admin"


def test_info_uses_rag(client):
    r = chat(client, "kalau telat balikin dendanya berapa")
    assert r["intent"] == "tanya_info" and "K08" in r["referensi"] and "10.000" in r["balasan"]


def test_multi_turn_recommendation(client):
    r = chat(client, "mau sewa kamera buat wisuda kakakku")
    assert r["aksi"] == "minta_info" and r["konteks"]["menunggu"] == "gaya" and r["saran_balasan"]
    r = chat(client, "Vintage / Y2K", r["konteks"])
    assert r["konteks"]["menunggu"] == "durasi"
    r = chat(client, "1 hari", r["konteks"])
    assert r["konteks"]["menunggu"] == "budget"
    r = chat(client, "Rp75.000", r["konteks"])
    assert r["aksi"] == "tampilkan_rekomendasi" and len(r["rekomendasi"]) == 3
    assert all(x["dalam_budget"] for x in r["rekomendasi"]) and all(x["alasan"] for x in r["rekomendasi"])
    assert r["konteks"]["menunggu"] is None


def test_question_mid_flow_keeps_context(client):
    r = chat(client, "mau sewa kamera buat konser")
    menunggu = r["konteks"]["menunggu"]
    r2 = chat(client, "syarat sewanya apa aja", r["konteks"])
    assert r2["intent"] == "tanya_info" and r2["konteks"]["menunggu"] == menunggu
    assert r2["konteks"]["kebutuhan"]["acara"] == "konser"


def test_one_message_with_everything(client):
    r = chat(client, "kak mau foto wisuda gaya jadul, 1 hari, budget 60rb")
    assert r["aksi"] == "tampilkan_rekomendasi"
    assert r["rekomendasi"][0]["camera_id"] in {"cam-ixus230", "cam-ixus125", "cam-w810", "cam-coolpix"}


def test_change_budget_button(client):
    r = chat(client, "kak mau foto wisuda gaya jadul, 1 hari, budget 60rb")
    r = chat(client, "Ubah budget", r["konteks"])
    assert r["konteks"]["menunggu"] == "budget" and r["konteks"]["kebutuhan"]["budget"] is None


def test_schedule_flow(client):
    r = chat(client, "m10 kosong tanggal 20?")
    assert r["aksi"] == "pilih_tanggal"
    r = chat(client, "cek tanggal 20 dong", available_ids=["cam-m10", "cam-ixus125"])
    assert "Canon EOS M10" in r["balasan"]
    lengkap = {"kebutuhan": {"acara": "wisuda", "gaya": "vintage", "pengalaman": None, "durasi": "1_hari",
                             "budget": 75000}, "menunggu": None}
    r = chat(client, "tanggal 20 masih ada yang kosong?", lengkap, ["cam-ixus125", "cam-m10"])
    assert r["aksi"] == "tampilkan_rekomendasi" and {x["camera_id"] for x in r["rekomendasi"]} <= {"cam-ixus125", "cam-m10"}


def test_no_camera_available(client):
    lengkap = {"kebutuhan": {"acara": "wisuda", "gaya": "vintage", "pengalaman": None, "durasi": "1_hari",
                             "budget": 75000}, "menunggu": None}
    r = chat(client, "Rekomendasi kamera", lengkap, [])
    assert r["aksi"] == "pilih_tanggal" and r["rekomendasi"] == []


def test_chat_unknown_camera(client):
    r = client.post("/api/v1/chat", json={"pesan": "halo", "available_ids": ["cam-xxx"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "UNKNOWN_CAMERA_ID"


def test_chat_validation(client):
    r = client.post("/api/v1/chat", json={"pesan": ""})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_service_key(client, monkeypatch):
    monkeypatch.setenv("SERVICE_API_KEY", "rahasia")
    assert client.post("/api/v1/chat", json={"pesan": "halo"}).json()["error"]["code"] == "UNAUTHORIZED"
    ok = client.post("/api/v1/chat", json={"pesan": "halo"}, headers={"X-API-Key": "rahasia"})
    assert ok.status_code == 200
    assert client.get("/health").status_code == 200  # health tetap terbuka


class FakeLLM:
    provider, configured = "fake", True

    def parse_need(self, text):
        return None

    def explain(self, keb, items):
        return None

    def embed(self, texts, task="RETRIEVAL_QUERY"):
        return None

    def answer_rag(self, q, docs, history=None):
        return {"jawaban": "jawaban dari llm", "dipakai": [docs[0]["id"]], "tidak_ada_info": False}


def test_rag_answer_from_llm(client):
    STATE["llm"] = FakeLLM()
    r = chat(client, "syarat sewanya apa aja")
    assert r["balasan"] == "jawaban dari llm" and r["sumber_jawaban"] == "llm" and r["referensi"]


def test_rag_tfidf_retrieval_quality():
    kb = KnowledgeBase()
    import pandas as pd
    qa = pd.read_csv("data/rag/uji_rag.csv")
    hit3 = sum(r.id_benar in [h["id"] for h in kb.search(r.pertanyaan, 3)] for r in qa.itertuples())
    assert hit3 / len(qa) >= 0.9
