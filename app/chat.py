"""Asisten chat Oldvibescam: mengarahkan pesan customer sesuai intent.

Alur:
  pesan → model intent (buatan sendiri)
        ├─ sapaan            → balasan ramah
        ├─ di_luar_konteks   → penolakan sopan
        ├─ keluhan           → empati + diteruskan ke admin (aksi teruskan_ke_admin)
        ├─ cek_jadwal        → minta pilih tanggal / tampilkan kamera yang kosong (data dari FS)
        ├─ tanya_info        → RAG (FAISS + embedding) → Gemini menjawab HANYA dari dokumen
        └─ minta_rekomendasi → lengkapi kebutuhan (tanya balik) → model Random Forest → Gemini menulis alasan

Stateless: status percakapan dikirim balik di `konteks`, website mengirimkannya lagi di pesan berikutnya.
"""
from __future__ import annotations

import re

from app import fallback
from app.prompts import OFF_TOPIC_MESSAGE
from app.schemas import KebutuhanParsial

FIELD_ORDER = ["acara", "gaya", "durasi", "budget"]  # pengalaman tidak ditanya; bawaan "menengah"
PENGALAMAN_BAWAAN = "menengah"

PERTANYAAN = {
    "acara": "Kameranya mau dipakai buat acara apa nih, kak?",
    "gaya": "Kakak pengen hasil fotonya kayak gimana? Vintage/Y2K ala digicam, jernih dan tajam, atau langsung cetak (instan)?",
    "durasi": "Mau sewa berapa lama, kak? 6 jam, 1 hari, 2 hari, atau 3 hari?",
    "budget": "Budgetnya kira-kira berapa, kak? (total untuk seluruh durasi sewa)",
}
SARAN = {
    "acara": ["Wisuda", "Acara sekolah", "Konser", "Liburan", "Bikin konten", "Sehari-hari"],
    "gaya": ["Vintage / Y2K", "Jernih & tajam", "Langsung cetak"],
    "durasi": ["6 jam", "1 hari", "2 hari", "3 hari"],
    "budget": ["Rp50.000", "Rp100.000", "Rp150.000", "Rp200.000"],
}
SARAN_UMUM = ["Rekomendasi kamera", "Lihat harga sewa", "Syarat sewa"]
LABEL_ACARA = {"wisuda": "wisuda", "acara_sekolah": "acara sekolah/kampus", "konser": "konser", "liburan": "liburan",
               "konten": "bikin konten", "sehari_hari": "sehari-hari"}
LABEL_GAYA = {"vintage": "vintage/Y2K", "jernih": "jernih & tajam", "instan": "langsung cetak"}
LABEL_DURASI = {"6_jam": "6 jam", "1_hari": "1 hari", "2_hari": "2 hari", "3_hari": "3 hari"}
UBAH = re.compile(r"\b(ubah|ganti|ganti in|ubah in)\s+(acara|gaya|durasi|budget)", re.I)
TERIMA_KASIH = re.compile(r"(makasih|terima ?kasih|thanks|thank you|thx|tengkyu)", re.I)


def _rupiah(n) -> str:
    return fallback.rupiah(n)


def _ringkas(keb: dict) -> str:
    bagian = []
    if keb.get("acara"):
        bagian.append(LABEL_ACARA[keb["acara"]])
    if keb.get("gaya"):
        bagian.append(f"gaya {LABEL_GAYA[keb['gaya']]}")
    if keb.get("durasi"):
        bagian.append(LABEL_DURASI[keb["durasi"]])
    if keb.get("budget"):
        bagian.append(f"budget {_rupiah(keb['budget'])}")
    return " · ".join(bagian)


class ChatEngine:
    def __init__(self, intent_model, recommender, kb, llm):
        self.intent_model, self.rec, self.kb, self.llm = intent_model, recommender, kb, llm

    @property
    def version(self) -> str:
        return f"{self.rec.version}+{self.intent_model.version}"

    # ------------------------------------------------------------------ utama
    def handle(self, pesan: str, riwayat: list[dict], konteks: dict | None, available_ids: list[str] | None) -> dict:
        konteks = konteks or {"kebutuhan": KebutuhanParsial().model_dump(), "menunggu": None}
        keb = dict(konteks.get("kebutuhan") or {})
        menunggu = konteks.get("menunggu")
        intent, conf, _ = self.intent_model.predict(pesan)
        self._llm_dipakai = False

        # Tombol "Ubah budget" dsb.: kosongkan field itu lalu tanyakan ulang
        m = UBAH.search(pesan)
        if m:
            field = m.group(2).lower()
            keb[field] = None
            return self._out(PERTANYAAN[field], "minta_rekomendasi", 1.0, "minta_info", SARAN[field], keb, field)

        # Jawaban atas pertanyaan yang sedang ditunggu (mis. customer membalas "wisuda" atau "100rb")
        if menunggu and (intent == "minta_rekomendasi" or conf < 0.6 or self._isi_field(pesan, menunggu)):
            return self._rekomendasi(pesan, keb, available_ids, intent, conf)

        if intent == "di_luar_konteks":
            return self._out(OFF_TOPIC_MESSAGE, intent, conf, "none", SARAN_UMUM, keb, menunggu, luar=True)
        if intent == "sapaan":
            if TERIMA_KASIH.search(pesan):
                teks = "Sama-sama kak! Kalau butuh kamera lagi, aku siap bantu 😊"
            else:
                teks = ("Halo kak! 👋 Aku asisten Oldvibescam. Mau cari kamera buat acara apa nih? "
                        "Mau tanya harga atau syarat sewa juga boleh.")
            return self._out(teks, intent, conf, "none", SARAN_UMUM, keb, menunggu)
        if intent == "keluhan":
            teks = ("Waduh, maaf banget ya kak atas kendalanya 🙏 Supaya cepat ditangani, keluhan kakak aku "
                    "teruskan ke admin, nanti admin langsung menghubungi kakak.")
            return self._out(teks, intent, conf, "teruskan_ke_admin", ["Hubungi admin"], keb, menunggu)
        if intent == "cek_jadwal":
            return self._jadwal(keb, available_ids, intent, conf, menunggu)
        if intent == "tanya_info":
            return self._info(pesan, riwayat, keb, menunggu, intent, conf)
        return self._rekomendasi(pesan, keb, available_ids, intent, conf)

    # ------------------------------------------------------------------ bagian
    def _isi_field(self, pesan: str, field: str) -> bool:
        return fallback.parse_fields(pesan).get(field) is not None

    def _parse(self, pesan: str) -> dict:
        hasil = self.llm.parse_need(pesan) if self.llm else None
        if hasil is not None:
            self._llm_dipakai = True
        else:
            hasil = fallback.parse_fields(pesan)
        return {k: hasil.get(k) for k in ["acara", "gaya", "pengalaman", "durasi", "budget"]}

    def _rekomendasi(self, pesan, keb, available_ids, intent, conf) -> dict:
        intent = "minta_rekomendasi" if intent not in ("minta_rekomendasi", "cek_jadwal") else intent
        for k, v in self._parse(pesan).items():
            if v is not None:
                keb[k] = v
        kurang = [f for f in FIELD_ORDER if not keb.get(f)]
        if kurang:
            f = kurang[0]
            catat = _ringkas(keb)
            awal = f"Siap kak, aku catat: {catat}. " if catat else "Siap kak, aku bantu cariin ya! "
            return self._out(awal + PERTANYAAN[f], intent, conf, "minta_info", SARAN[f], keb, f)

        lengkap = {**keb, "pengalaman": keb.get("pengalaman") or PENGALAMAN_BAWAAN}
        ranked, pesan_rank = self.rec.rank(lengkap, available_ids, 3)
        rows = ranked.to_dict(orient="records")
        if not rows:
            teks = (pesan_rank or "Belum ada kamera yang cocok.") + " Coba pilih tanggal lain ya, kak."
            return self._out(teks, intent, conf, "pilih_tanggal", ["Pilih tanggal lain"], keb, None)
        alasan = self._alasan(lengkap, rows)
        rekom = [{"camera_id": r["camera_id"], "nama": r["nama"], "skor": round(float(r["skor"]), 3),
                  "harga": int(r["harga_total"]), "dalam_budget": bool(r["dalam_budget"]),
                  "alasan": alasan.get(r["camera_id"])} for r in rows]
        daftar = "\n".join(f"{i}. {x['nama']} – {_rupiah(x['harga'])}" for i, x in enumerate(rekom, 1))
        kepala = f"Ini kamera yang paling cocok buat {_ringkas(keb)} 📸"
        teks = "\n\n".join(t for t in [pesan_rank, kepala, daftar] if t)
        return self._out(teks, intent, conf, "tampilkan_rekomendasi",
                         ["Cek jadwal", "Ubah budget", "Syarat sewa"], keb, None, rekomendasi=rekom)

    def _alasan(self, keb: dict, rows: list[dict]) -> dict:
        facts = [{"camera_id": r["camera_id"], "nama": r["nama"], "tipe": r["tipe"], "resolusi_mp": r["resolusi_mp"],
                  "harga": int(r["harga_total"]), "harga_teks": _rupiah(r["harga_total"]),
                  "dalam_budget": bool(r["dalam_budget"]), "cocok_gaya": bool(r["cocok_gaya"]),
                  "ramah_pemula": bool(r["ramah_pemula"]), "layar_selfie": bool(r["layar_selfie"]),
                  "lensa_ganti": bool(r["lensa_ganti"]), "cetak_instan": bool(r["cetak_instan"])} for r in rows]
        hasil = self.llm.explain(keb, facts) if self.llm else None
        if hasil:
            self._llm_dipakai = True
            return hasil
        return {r["camera_id"]: fallback.template_reason(r, keb) for r in rows}

    def _jadwal(self, keb, available_ids, intent, conf, menunggu) -> dict:
        if available_ids is None:
            teks = "Boleh kak! Pilih tanggal sewanya dulu ya, nanti aku cekin kamera yang masih kosong. 🗓️"
            return self._out(teks, intent, conf, "pilih_tanggal", ["Pilih tanggal"], keb, menunggu)
        if all(keb.get(f) for f in FIELD_ORDER):
            return self._rekomendasi("", keb, available_ids, intent, conf)
        nama = self.rec.catalog.set_index("camera_id")["nama"]
        ada = [nama[i] for i in available_ids if i in nama.index]
        if not ada:
            return self._out("Yah kak, di tanggal itu semua kamera sudah dibooking. Coba tanggal lain ya 🙏",
                             intent, conf, "pilih_tanggal", ["Pilih tanggal lain"], keb, menunggu)
        teks = "Di tanggal itu yang masih kosong: " + ", ".join(ada) + ". Mau aku bantu pilihin yang paling cocok?"
        return self._out(teks, intent, conf, "none", ["Rekomendasi kamera"], keb, menunggu)

    def _info(self, pesan, riwayat, keb, menunggu, intent, conf) -> dict:
        hits = self.kb.search(pesan, k=3)
        rel = [h for h in hits if h["relevan"]]
        saran = SARAN[menunggu] if menunggu else ["Rekomendasi kamera", "Syarat sewa", "Cara sewa"]
        if not rel:
            teks = ("Maaf kak, aku belum punya info soal itu. Coba tanya admin lewat WhatsApp atau DM Instagram "
                    "@oldvibescam ya 🙏")
            return self._out(teks, intent, conf, "teruskan_ke_admin", saran, keb, menunggu)
        ans = self.llm.answer_rag(pesan, rel, riwayat) if self.llm else None
        if ans:
            self._llm_dipakai = True
            aksi = "teruskan_ke_admin" if ans["tidak_ada_info"] else "none"
            return self._out(ans["jawaban"], intent, conf, aksi, saran, keb, menunggu,
                             referensi=ans["dipakai"] or [rel[0]["id"]])
        teks = "Ini info yang aku temukan, kak:\n" + "\n".join(f"• {h['isi']}" for h in rel[:2])
        return self._out(teks, intent, conf, "none", saran, keb, menunggu, referensi=[h["id"] for h in rel[:2]])

    def _out(self, balasan, intent, conf, aksi, saran, keb, menunggu, rekomendasi=None, referensi=None, luar=False):
        return {"balasan": balasan, "intent": intent, "confidence": round(float(conf), 3), "aksi": aksi,
                "saran_balasan": saran, "rekomendasi": rekomendasi or [], "referensi": referensi or [],
                "konteks": {"kebutuhan": {k: keb.get(k) for k in ["acara", "gaya", "pengalaman", "durasi", "budget"]},
                            "menunggu": menunggu},
                "di_luar_konteks": luar, "sumber_jawaban": "llm" if self._llm_dipakai else "template",
                "model_version": self.version}
