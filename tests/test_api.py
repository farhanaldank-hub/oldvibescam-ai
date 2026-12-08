import os

import pytest
from fastapi.testclient import TestClient

os.environ["LLM_PROVIDER"] = "none"  # tes tidak memanggil API sungguhan

from app import fallback  # noqa: E402
from app.main import STATE, app  # noqa: E402

KEB = {"acara": "wisuda", "gaya": "vintage", "pengalaman": "pemula", "durasi": "1_hari", "budget": 75000}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


class FakeLLM:
    provider, configured = "fake", True

    def __init__(self, parse=None, explain=None):
        self._parse, self._explain = parse, explain

    def parse_need(self, text):
        return self._parse

    def explain(self, keb, items):
        return self._explain(items) if self._explain else None


def test_health(client):
    r = client.get("/health").json()
    assert r["status"] == "ok" and r["model_loaded"]


def test_recommend_basic(client):
    r = client.post("/api/v1/recommend", json={"kebutuhan": KEB})
    assert r.status_code == 200
    body = r.json()
    assert 1 <= len(body["rekomendasi"]) <= 3
    assert body["sumber_penjelasan"] == "template"
    assert all(x["alasan"] for x in body["rekomendasi"])
    skor_dalam = [x["dalam_budget"] for x in body["rekomendasi"]]
    assert skor_dalam == sorted(skor_dalam, reverse=True)  # yang masuk budget didahulukan


def test_vintage_pemula_prefers_digicam(client):
    body = client.post("/api/v1/recommend", json={"kebutuhan": KEB, "with_explanation": False}).json()
    assert body["rekomendasi"][0]["camera_id"] in {"cam-ixus230", "cam-ixus125", "cam-w810", "cam-coolpix"}
    assert body["sumber_penjelasan"] == "none"


def test_instan_prefers_instax(client):
    keb = {**KEB, "gaya": "instan", "budget": 200000}  # bundling Instax + paper = 175K
    body = client.post("/api/v1/recommend", json={"kebutuhan": keb}).json()
    assert body["rekomendasi"][0]["camera_id"] == "cam-instaxevo"


def test_available_ids_respected(client):
    ids = ["cam-m10", "cam-xa3"]
    body = client.post("/api/v1/recommend", json={"kebutuhan": KEB, "available_ids": ids}).json()
    assert {x["camera_id"] for x in body["rekomendasi"]} <= set(ids)
    assert body["pesan"]  # keduanya di atas budget 75rb


def test_empty_available(client):
    body = client.post("/api/v1/recommend", json={"kebutuhan": KEB, "available_ids": []}).json()
    assert body["rekomendasi"] == [] and "Tidak ada kamera" in body["pesan"]


def test_unknown_camera_id(client):
    r = client.post("/api/v1/recommend", json={"kebutuhan": KEB, "available_ids": ["cam-xxx"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "UNKNOWN_CAMERA_ID"


@pytest.mark.parametrize("bad", [
    {"kebutuhan": {**KEB, "acara": "pernikahan"}},
    {"kebutuhan": {**KEB, "budget": 500}},
    {"kebutuhan": {k: v for k, v in KEB.items() if k != "gaya"}},
    {"kebutuhan": KEB, "top_k": 5},
])
def test_validation_errors(client, bad):
    r = client.post("/api/v1/recommend", json=bad)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_llm_explanation_used(client):
    STATE["llm"] = FakeLLM(explain=lambda items: {i["camera_id"]: "alasan llm" for i in items})
    body = client.post("/api/v1/recommend", json={"kebutuhan": KEB}).json()
    assert body["sumber_penjelasan"] == "llm"
    assert all(x["alasan"] == "alasan llm" for x in body["rekomendasi"])


def test_llm_failure_falls_back(client):
    STATE["llm"] = FakeLLM(explain=None)  # mensimulasikan timeout / kuota habis
    body = client.post("/api/v1/recommend", json={"kebutuhan": KEB}).json()
    assert body["sumber_penjelasan"] == "template"


def test_parse_need_fallback(client):
    r = client.post("/api/v1/parse-need",
                    json={"text": "buat wisuda, aku pemula, budget 100rb sehari, mau hasil kayak foto jadul"}).json()
    assert r["sumber"] == "fallback"
    assert r["kebutuhan"] == {"acara": "wisuda", "gaya": "vintage", "pengalaman": "pemula",
                              "durasi": "1_hari", "budget": 100000}
    assert r["field_kosong"] == [] and r["di_luar_konteks"] is False


@pytest.mark.parametrize("text", ["siapa presiden pertama indonesia?", "resep nasi goreng dong",
                                  "rekomendasi hp budget 2 juta"])
def test_parse_need_off_topic_fallback(client, text):
    r = client.post("/api/v1/parse-need", json={"text": text}).json()
    assert r["di_luar_konteks"] is True and r["pesan"] and r["kebutuhan"]["budget"] is None


def test_parse_need_off_topic_llm(client):
    STATE["llm"] = FakeLLM(parse={"acara": None, "gaya": None, "pengalaman": None, "durasi": None,
                                  "budget": None, "di_luar_konteks": True})
    r = client.post("/api/v1/parse-need", json={"text": "bantu PR matematika"}).json()
    assert r["di_luar_konteks"] is True and r["sumber"] == "llm"


def test_parse_need_llm(client):
    STATE["llm"] = FakeLLM(parse={"acara": "konser", "gaya": None, "pengalaman": None,
                                  "durasi": "6_jam", "budget": 50000, "di_luar_konteks": False})
    r = client.post("/api/v1/parse-need", json={"text": "nonton konser 6 jam budget 50rb"}).json()
    assert r["sumber"] == "llm" and set(r["field_kosong"]) == {"gaya", "pengalaman"}


@pytest.mark.parametrize("text,expected", [
    ("budget 150rb", 150000), ("150 ribu", 150000), ("1,5jt", 1500000),
    ("Rp 75.000", 75000), ("200k", 200000), ("tanpa angka", None),
])
def test_parse_budget(text, expected):
    assert fallback.parse_budget(text.lower()) == expected


@pytest.mark.parametrize("text,expected", [
    ("sewa 6 jam", "6_jam"), ("2 hari", "2_hari"), ("5 hari", "3_hari"),
    ("24 jam", "1_hari"), ("seharian", "1_hari"),
])
def test_parse_durasi(text, expected):
    assert fallback.parse_durasi(text) == expected


# ---- uji lapisan LLM tanpa jaringan: _generate diganti jawaban buatan ----
from app.llm import LLMClient  # noqa: E402


def _client_with(answer):
    c = LLMClient()
    c._client = object()  # anggap terkonfigurasi
    c._generate = lambda *a, **k: answer
    return c


def test_llm_parse_valid_json_with_noise():
    c = _client_with('Berikut JSON:\n{"di_luar_konteks": false, "acara": "wisuda", "gaya": "vintage", '
                     '"pengalaman": "pemula", "durasi": "1_hari", "budget": 50000}')
    assert c.parse_need("x") == {"acara": "wisuda", "gaya": "vintage", "pengalaman": "pemula",
                                 "durasi": "1_hari", "budget": 50000, "di_luar_konteks": False}


@pytest.mark.parametrize("answer", ['{"acara": "pernikahan"}', "bukan json", None, '{"budget": 5}'])
def test_llm_parse_invalid_returns_none(answer):
    assert _client_with(answer).parse_need("x") is None


def test_llm_explain_requires_all_ids():
    items = [{"camera_id": "cam-m10"}, {"camera_id": "cam-xa3"}]
    part = '{"alasan": [{"camera_id": "cam-m10", "teks": "ok"}]}'
    full = '{"alasan": [{"camera_id": "cam-m10", "teks": "a"}, {"camera_id": "cam-xa3", "teks": "b"}]}'
    assert _client_with(part).explain({}, items) is None
    assert _client_with(full).explain({}, items) == {"cam-m10": "a", "cam-xa3": "b"}


def test_root_redirects_to_docs(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/docs"


def test_explain_receives_formatted_price(client):
    seen = {}

    def capture(items):
        seen["items"] = items
        return {i["camera_id"]: "ok" for i in items}
    STATE["llm"] = FakeLLM(explain=capture)
    client.post("/api/v1/recommend", json={"kebutuhan": KEB})
    assert all(i["harga_teks"].startswith("Rp") and "." in i["harga_teks"] for i in seen["items"])
