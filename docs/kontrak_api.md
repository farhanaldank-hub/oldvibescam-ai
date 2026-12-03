# Kontrak API — Layanan Rekomendasi Kamera Oldvibescam (AE)

**Status:** ✅ **DISEPAKATI v1.0** (2 Desember 2026, tim FS). Perubahan berikutnya harus menaikkan versi dan dikabarkan ke FS sebelum deploy.

**v1.1 (2 Des 2026), tambahan, tidak merusak v1.0:** `parse-need` menambah field `di_luar_konteks` dan `pesan`; `/health` menambah `prompt_version`. FS cukup menampilkan `pesan` jika `di_luar_konteks: true`.
**Pemilik layanan:** AE (Farhan)
**Base URL:** `https://<nama-space>.hf.space` (diisi setelah deploy)
**Dokumentasi interaktif:** `GET /docs` (Swagger, otomatis dari FastAPI)

Semua request dan response memakai JSON UTF-8. Uang dalam **Rupiah (integer)**.

---

## 1. Ringkasan endpoint

| Method | Path | Fungsi |
|---|---|---|
| GET | `/health` | Cek layanan hidup dan model sudah dimuat |
| GET | `/api/v1/cameras` | Daftar `camera_id` yang dikenal model, beserta pilihan (enum) input |
| POST | `/api/v1/parse-need` | Mengubah kalimat bebas customer menjadi kebutuhan terstruktur (LLM, dengan fallback) |
| POST | `/api/v1/recommend` | Memberi 1–3 rekomendasi kamera dari model yang dilatih sendiri, ditambah penjelasan |

---

## 2. Nilai yang diizinkan (enum)

| Field | Nilai |
|---|---|
| `acara` | `wisuda`, `acara_sekolah`, `konser`, `liburan`, `konten`, `sehari_hari` |
| `gaya` | `vintage` (tampilan digicam/Y2K), `jernih` (tajam, detail), `instan` (langsung cetak) |
| `pengalaman` | `pemula`, `menengah`, `mahir` |
| `durasi` | `6_jam`, `1_hari`, `2_hari`, `3_hari` |
| `camera_id` | `cam-m10`, `cam-xa3`, `cam-ixus230`, `cam-ixus125`, `cam-w810`, `cam-coolpix`, `cam-instaxevo` |

> **Untuk FS:** tabel kamera di database perlu kolom `ml_camera_id` yang berisi nilai di atas. Rekomendasi bekerja per **model** kamera, sedangkan ketersediaan per **unit**: Canon M10 punya 2 unit (putih & hitam), keduanya `cam-m10`. Masukkan `cam-m10` ke `available_ids` kalau minimal satu unit kosong. Kalau ada kamera baru, kabari AE agar katalog model diperbarui.

---

## 3. `POST /api/v1/recommend`

### Request
```json
{
  "kebutuhan": {
    "acara": "wisuda",
    "gaya": "vintage",
    "pengalaman": "pemula",
    "durasi": "1_hari",
    "budget": 75000
  },
  "available_ids": ["cam-ixus230", "cam-ixus125", "cam-w810", "cam-xa3"],
  "top_k": 3,
  "with_explanation": true
}
```

| Field | Wajib | Keterangan |
|---|---|---|
| `kebutuhan.acara`, `gaya`, `pengalaman`, `durasi` | ya | lihat enum |
| `kebutuhan.budget` | ya | total anggaran untuk `durasi` tersebut, 10.000–5.000.000 |
| `available_ids` | tidak | **Diisi FS** dari hasil cek ketersediaan di tanggal yang dipilih. Kalau dikosongkan (`null`), semua kamera dianggap tersedia. `[]` berarti tidak ada kamera yang tersedia. |
| `top_k` | tidak | 1–3, default 3 |
| `with_explanation` | tidak | default `true`. Set `false` kalau hanya butuh ranking (lebih cepat). |

### Response 200
```json
{
  "rekomendasi": [
    {
      "camera_id": "cam-ixus230",
      "nama": "Canon IXUS 230 HS",
      "skor": 0.91,
      "harga": 45000,
      "dalam_budget": true,
      "alasan": "Digicam ringan dengan warna khas Y2K, mudah dipakai pemula, dan masih di bawah budget Rp75.000."
    }
  ],
  "pesan": null,
  "sumber_penjelasan": "llm",
  "model_version": "rf-2026-12-02"
}
```

- `skor`: probabilitas "cocok" dari model (0–1).
- `harga`: harga untuk `durasi` yang diminta, sesuai pricelist. Digicam dan Instax hanya punya tarif 24 jam, jadi `6_jam` dikenai tarif 24 jam. Untuk gaya `instan`, harga sudah termasuk paket paper (bundling 175K).
- `dalam_budget`: aturan bisnis. Kamera yang masuk budget selalu didahulukan. Kalau tidak ada yang masuk budget, kamera terbaik tetap dikembalikan dengan `dalam_budget: false`, dan `pesan` berisi penjelasannya.
- `sumber_penjelasan`: `llm` (dibuat Gemini/Claude), `template` (fallback saat LLM gagal, lambat, atau kuotanya habis), atau `none` (kalau `with_explanation: false`).
- Kalau `available_ids` = `[]`, maka `rekomendasi: []` dan `pesan` berisi "Tidak ada kamera yang tersedia di tanggal ini."

---

## 4. `POST /api/v1/parse-need`

Dipakai kalau UI menyediakan kotak teks bebas, misalnya *"buat wisuda, aku pemula, budget 100rb sehari"*.

### Request
```json
{ "text": "buat wisuda, aku pemula, budget 100rb sehari, mau hasil kayak foto jadul" }
```
Panjang 3–500 karakter. **Jangan kirim data pribadi** (nama, nomor HP), karena teks ini diteruskan ke penyedia LLM.

### Response 200
```json
{
  "kebutuhan": {
    "acara": "wisuda",
    "gaya": "vintage",
    "pengalaman": "pemula",
    "durasi": "1_hari",
    "budget": 100000
  },
  "field_kosong": [],
  "sumber": "llm",
  "di_luar_konteks": false,
  "pesan": null
}
```

Contoh pesan di luar konteks (`"text": "bisa bantu PR matematika?"`):
```json
{
  "kebutuhan": {"acara": null, "gaya": null, "pengalaman": null, "durasi": null, "budget": null},
  "field_kosong": ["acara", "gaya", "pengalaman", "durasi", "budget"],
  "sumber": "llm",
  "di_luar_konteks": true,
  "pesan": "Maaf kak, aku cuma bisa bantu pilih kamera sewa Oldvibescam 🙏 Ceritain aja acaranya, gaya foto yang kakak mau, durasi, dan budgetnya ya!"
}
```
Jika `di_luar_konteks: true`, **jangan** lanjut memanggil `/recommend`; tampilkan `pesan`.
- Field yang tidak bisa disimpulkan bernilai `null` dan dicantumkan di `field_kosong`. **FS menampilkan dropdown** untuk field tersebut sebelum memanggil `/recommend`.
- `sumber`: `llm` atau `fallback` (parser kata kunci sederhana).

---

## 5. `GET /health`
```json
{ "status": "ok", "model_loaded": true, "model_version": "rf-rekayasa-gabungan-20261202", "llm_provider": "gemini", "llm_configured": true, "prompt_version": "2026-12-02.v2" }
```

---

## 6. Format error (semua endpoint)

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "Input tidak valid.", "detail": [ ... ] } }
```

| HTTP | `code` | Kapan |
|---|---|---|
| 422 | `VALIDATION_ERROR` | Field hilang, enum salah, budget di luar batas, teks terlalu pendek atau panjang |
| 422 | `UNKNOWN_CAMERA_ID` | `available_ids` berisi id yang tidak dikenal model |
| 503 | `MODEL_NOT_READY` | File model gagal dimuat |
| 500 | `INTERNAL_ERROR` | Error tak terduga. Tampilkan pesan umum, lalu coba lagi. |

**Kegagalan LLM tidak pernah menjadi error.** Rekomendasi tetap dikembalikan dengan `sumber_penjelasan: "template"`.

---

## 7. Catatan untuk FS

1. **Kunci API LLM hanya ada di server layanan ini.** Frontend tidak pernah memegang kunci tersebut.
2. **CORS:** kirimkan domain frontend (Vercel/Netlify), nanti dimasukkan ke `ALLOWED_ORIGINS`.
3. **Cold start:** layanan free tier bisa *sleep*. Panggil `GET /health` saat halaman rekomendasi dibuka, dan tampilkan status "sedang memuat". Batas waktu (timeout) di sisi FS sebaiknya ±30 detik.
4. **Status UI** yang perlu ada (Main Quest FS): memuat → berhasil → gagal (dengan tombol coba lagi).
5. **Ketersediaan dan sewa 6 jam:** cek bentrok tetap tanggung jawab FS. Layanan ini hanya menerima hasilnya lewat `available_ids`.
