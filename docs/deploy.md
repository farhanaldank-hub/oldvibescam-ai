# Panduan Deploy & Pengumpulan – Bagian AE

Urutan yang disarankan: **(1) cek lokal → (2) GitHub → deploy Vercel → (3) uji online → (4) unggah model ke Drive**.

---

## 1. Cek di komputer sendiri (±15 menit)

```bash
cd oldvibescam-ae
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # Windows: copy .env.example .env
```

**Buat API key Gemini:** buka Google AI Studio → *Get API key* → *Create API key*. Salin ke `.env`:
```
GEMINI_API_KEY=isi_key_di_sini
```
Cek juga nama model yang tersedia di AI Studio, lalu sesuaikan `GEMINI_MODEL` kalau `gemini-3.5-flash-lite` sudah tidak ada.

```bash
python scripts/cek_llm.py            # harus berakhir dengan "✅ LLM berfungsi."
python scripts/build_rag_index.py    # membuat data/rag/gemini.faiss + gemini_meta.json
python scripts/uji_rag.py            # memperbarui docs/hasil_uji_rag.md, cek ambang RAG_MIN_SCORE
pytest -q                            # 63 tes lulus
uvicorn app.main:app --port 8000     # buka http://localhost:8000/docs lalu coba endpoint
```

Di terminal kedua (server tetap jalan):
```bash
python scripts/uji_luar_konteks.py   # menguji /api/v1/chat, memperbarui docs/hasil_uji_luar_konteks.md
```

**Mengatur ambang RAG:** buka `docs/hasil_uji_rag.md`, lihat baris `gemini`: `skor_benar_min` (skor terendah pertanyaan benar) dan `skor_luar_max` (skor tertinggi pertanyaan di luar konteks). Isi `RAG_MIN_SCORE` dengan angka di antara keduanya, mis. dibulatkan ke 0,05 terdekat di bawah `skor_benar_min`. Kalau `skor_luar_max` lebih besar, tidak masalah: model intent sudah menolak pesan di luar konteks sebelum RAG.

## 2. Deploy ke Vercel (gratis, tanpa kartu)

> Catatan 3 Des 2026: Hugging Face Spaces Docker kini berbayar, dan Render meminta verifikasi kartu yang ditolak untuk kartu debit lokal. Karena itu layanan dideploy ke **Vercel** (tercantum di Panduan Capstone).

1. Kode ada di repo GitHub **private** `oldvibescam-ai`, termasuk file `.python-version` berisi `3.13`. **Tanpa `.env` dan `.venv`.**
2. Masuk ke vercel.com dengan akun GitHub (paket **Hobby**) → **Add New → Project** → import repo `oldvibescam-ai`.
3. Framework terdeteksi otomatis sebagai **FastAPI**: Vercel menemukan objek `app` di `app/main.py`.
4. **Environment Variables** (centang Production + Preview):
   `GEMINI_API_KEY`, `LLM_PROVIDER=gemini`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `LLM_TIMEOUT_S=15`, `ALLOWED_ORIGINS` (sementara `*`, lalu ganti dengan domain frontend FS),
   `GEMINI_EMBED_MODEL=gemini-embedding-001`, `GEMINI_EMBED_DIM=768`, `RAG_MIN_SCORE` (hasil kalibrasi). Opsional: `SERVICE_API_KEY`.
   Indeks `data/rag/gemini.faiss` + `gemini_meta.json` **harus ikut di-upload** ke GitHub; Vercel tidak membangun indeks sendiri.
5. Klik **Deploy**. Setiap upload/commit baru ke branch `main` otomatis memicu deploy ulang.

## 3. Uji versi online

```bash
curl https://<project>.vercel.app/health   # cek intent_model_version, rag_backend, prompt_version 2026-12-07.v4
python scripts/uji_luar_konteks.py https://<project>.vercel.app
```
Kirim **base URL** ke tim FS. Membuka alamat utama (`/`) otomatis diarahkan ke `/docs`.
Permintaan pertama setelah lama tidak dipakai bisa sedikit lebih lambat (cold start); panggil `/health` sebelum demo atau rekaman.

## 4. Unggah model ke Google Drive (wajib menurut panduan)

1. Buat folder di Google Drive pribadi, mis. `A26-CS224 – Model AI`.
2. Unggah `models/recommender.joblib`, `models/intent.joblib`, `models/metrics.json`, `models/metrics_intent.json`, `models/perbandingan_model.md`, `models/perbandingan_intent.md`, dan `data/rag/gemini.faiss`.
3. **Bagikan** folder ke `capstone@student.devacademy.id` dengan akses **Viewer** (bisa lihat & unduh).
4. Salin link folder ke README bagian **8. File model**, menggantikan teks *[diisi ...]*.

## 5. GitHub (repo tim, private)

- Taruh folder ini sebagai subfolder, mis. `ai-service/`, di repo tim.
- **Jangan commit:** `.env`, `data/raw/*` (form booking berisi data pribadi). Keduanya sudah ada di `.gitignore`. Cek dengan `git status` sebelum commit.
- Commit kecil dan sering dengan pesan jelas, karena riwayat commit dilihat sebagai bukti kontribusi.

## Kalau ada masalah

| Gejala | Penyebab umum | Solusi |
|---|---|---|
| `cek_llm.py` gagal, log `404`/`not found` | Nama model salah/sudah tidak tersedia | Ganti `GEMINI_MODEL` sesuai daftar di AI Studio |
| Log `429` / `RESOURCE_EXHAUSTED` | Kuota gratis habis | Tunggu reset. Aplikasi tetap jalan dengan fallback (`sumber_penjelasan: "template"`). |
| FS kena error CORS di browser | Domain belum terdaftar | Ubah `ALLOWED_ORIGINS` di Vercel → Settings → Environment Variables, lalu **Redeploy** |
| `/health` → `model_loaded: false` | Versi scikit-learn berbeda / file model tidak ikut | Pastikan `requirements.txt` tidak diubah dan folder `models/` ada di repo |
| Respons pertama lebih lambat | Cold start fungsi Vercel | Normal. Panggil `/health` sebelum dipakai. |
| `rag_backend` di `/health` = `faiss+tfidf` | File `gemini.faiss`/`gemini_meta.json` tidak ikut, atau dokumen berubah setelah indeks dibuat | Jalankan ulang `build_rag_index.py`, upload kedua file |
| `build_rag_index.py` gagal `404` model | Nama model embedding berubah | Ganti `GEMINI_EMBED_MODEL` sesuai AI Studio |
| Log `400 ... deadline ... too short` | Batas waktu < 10 detik ditolak Gemini | Isi `LLM_TIMEOUT_S=15` |
