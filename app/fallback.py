"""Fallback tanpa LLM: parser kata kunci dan penjelasan berbasis template.

Dipakai saat LLM tidak dikonfigurasi, lambat, error, atau kuotanya habis,
sehingga aplikasi tetap bisa dipakai.
"""
from __future__ import annotations

import re

KEYWORDS = {
    "acara": {
        "wisuda": ["wisuda", "graduation", "yudisium"],
        "acara_sekolah": ["sekolah", "pensi", "perpisahan", "osis", "class meeting", "classmeet", "kampus", "ospek"],
        "konser": ["konser", "gig", "festival", "fest", "nonton band", "musik"],
        "liburan": ["liburan", "libur", "trip", "travel", "jalan-jalan", "jalan jalan", "pantai", "study tour", "healing"],
        "konten": ["konten", "tiktok", "reels", "vlog", "youtube", "feed ig", "selfie", "ootd"],
        "sehari_hari": ["sehari-hari", "sehari hari", "daily", "nongkrong", "main", "hangout"],
    },
    "gaya": {
        "instan": ["instan", "instant", "cetak", "print", "polaroid", "instax"],
        "vintage": ["vintage", "jadul", "y2k", "retro", "aesthetic", "estetik", "digicam", "flash", "jaman dulu"],
        "jernih": ["jernih", "tajam", "tajem", "bening", "hd", "detail", "profesional", "bokeh", "blur", "bagus banget",
                   "mirrorless"],
    },
    "pengalaman": {
        "pemula": ["pemula", "baru pertama", "belum pernah", "awam", "gak ngerti", "nggak ngerti", "ga ngerti", "newbie"],
        "mahir": ["mahir", "pro", "expert", "fotografer", "manual mode", "sudah biasa"],
        "menengah": ["menengah", "lumayan", "pernah pakai", "sedikit ngerti"],
    },
}


def _match(text: str, table: dict[str, list[str]]) -> str | None:
    for value, words in table.items():
        if any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text) for w in words):
            return value
    return None


def parse_budget(text: str) -> int | None:
    for num, unit in re.findall(r"(\d+(?:[.,]\d+)*)\s*(rb|ribu|k|jt|juta)?(?!\w)", text):
        unit = unit or ""
        if unit in ("jt", "juta"):
            val = float(num.replace(",", ".")) * 1_000_000
        elif unit in ("rb", "ribu", "k"):
            val = float(num.replace(",", ".")) * 1_000
        else:
            val = float(num.replace(".", "").replace(",", ""))
        if 10_000 <= val <= 5_000_000:
            return int(val)
    return None


def parse_durasi(text: str) -> str | None:
    if re.search(r"24\s*jam", text):
        return "1_hari"
    if re.search(r"(?<!\d)(6|enam)\s*jam|setengah hari|half day|\bjam\b", text):
        return "6_jam"
    m = re.search(r"(\d+)\s*hari", text)
    if m:
        return f"{min(max(int(m.group(1)), 1), 3)}_hari"
    if re.search(r"sehari(?![- ]?hari)|seharian|satu hari|full day|24 jam", text):
        return "1_hari"
    if re.search(r"dua hari|weekend|akhir pekan", text):
        return "2_hari"
    return None


CAMERA_WORDS = ["kamera", "camera", "cam", "sewa", "rent", "rental", "foto", "fotoin", "potret", "digicam",
                "mirrorless", "instax", "polaroid", "canon", "fuji", "fujifilm", "sony", "nikon", "ixus", "lensa"]


def parse_fields(text: str) -> dict:
    """Ambil field kebutuhan dari teks tanpa menilai konteks (dipakai juga oleh asisten chat)."""
    t = text.lower()
    return {
        "acara": _match(t, KEYWORDS["acara"]),
        "gaya": _match(t, KEYWORDS["gaya"]),
        "pengalaman": _match(t, KEYWORDS["pengalaman"]),
        "durasi": parse_durasi(t),
        "budget": parse_budget(t),
    }


def parse_need(text: str) -> dict:
    t = text.lower()
    hasil = parse_fields(text)
    ada_kata_kamera = any(re.search(rf"(?<!\w){w}", t) for w in CAMERA_WORDS)
    sinyal = any(hasil[k] for k in ("acara", "gaya", "pengalaman", "durasi"))
    hasil["di_luar_konteks"] = not (ada_kata_kamera or sinyal)
    if hasil["di_luar_konteks"]:
        hasil.update(acara=None, gaya=None, pengalaman=None, durasi=None, budget=None)
    return hasil


def rupiah(n: float) -> str:
    return "Rp" + f"{int(n):,}".replace(",", ".")


def template_reason(row: dict, kebutuhan: dict) -> str:
    bagian = []
    if row["cocok_gaya"]:
        bagian.append({"vintage": "hasil fotonya punya nuansa digicam/Y2K",
                       "jernih": "sensornya besar sehingga foto lebih tajam dan detail",
                       "instan": "fotonya bisa langsung dicetak"}[kebutuhan["gaya"]])
    if row["cocok_pemula"]:
        bagian.append("mudah dipakai untuk pemula")
    if row["mahir_lensa_ganti"]:
        bagian.append("lensanya bisa diganti untuk kontrol lebih")
    if row["konten_selfie"]:
        bagian.append("layarnya bisa diputar untuk selfie atau rekam konten")
    harga = rupiah(row["harga_total"])
    if kebutuhan["gaya"] == "instan" and row.get("biaya_paket_cetak", 0):
        harga += " (sudah termasuk paket paper isi 10)"
    if row["dalam_budget"]:
        bagian.append(f"harganya {harga}, masih masuk budget {rupiah(kebutuhan['budget'])}")
    else:
        bagian.append(f"harganya {harga}, sedikit di atas budget {rupiah(kebutuhan['budget'])}")
    teks = ", ".join(bagian)
    return f"{row['nama']}: {teks[0].upper()}{teks[1:]}."
