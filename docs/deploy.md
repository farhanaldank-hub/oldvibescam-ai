# Panduan Deploy & Pengumpulan – Bagian AE

Urutan yang disarankan: **(1) cek lokal → (2) deploy Hugging Face → (3) uji online → (4) unggah model ke Drive → (5) GitHub**.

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
Cek juga nama model yang tersedia di AI Studio, lalu sesuaikan `GEMINI_MODEL` kalau `gemini-2.5-flash` sudah tidak ada.

```bash
python scripts/cek_llm.py            # harus berakhir dengan "✅ LLM berfungsi."
pytest -q                            # semua tes lulus
uvicorn app.main:app --port 8000     # buka http://localhost:8000/docs lalu coba endpoint
```

Di terminal kedua (server tetap jalan):
```bash
python scripts/uji_luar_konteks.py   # memperbarui docs/hasil_uji_luar_konteks.md dengan sumber "llm"
```

## 2. Deploy ke Hugging Face Spaces (gratis)

1. Daftar atau masuk di huggingface.co, lalu **New Space**.
   - Space name: mis. `oldvibescam-ai`
   - SDK: **Docker** → template *Blank*
   - Hardware: *CPU basic (free)*
   - Visibility: **Public** (agar backend FS dan asesor bisa mengakses API). Kode sensitif tidak ikut karena key disimpan sebagai secret.
2. Di **Settings → Variables and secrets**:
   - **Secret:** `GEMINI_API_KEY`
   - **Variables:** `LLM_PROVIDER=gemini`, `GEMINI_MODEL=<nama model>`, `ALLOWED_ORIGINS=<domain frontend FS>` (pisahkan dengan koma, mis. `https://oldvibescam.vercel.app,http://localhost:5173`)
3. Upload kode. Cara termudah adalah git:
   ```bash
   git clone https://huggingface.co/spaces/<username>/oldvibescam-ai hf-space
   # salin isi folder: Dockerfile, requirements.txt, app/, ml/, models/, data/catalog_kamera.csv, data/processed/
   cd hf-space && git add . && git commit -m "deploy layanan rekomendasi" && git push
   ```
   File `models/recommender.joblib` (±1 MB) aman di-push biasa.
4. Tunggu status **Running** (build ±3–5 menit).

## 3. Uji versi online

```bash
curl https://<username>-oldvibescam-ai.hf.space/health
python scripts/uji_luar_konteks.py https://<username>-oldvibescam-ai.hf.space
```
Kirim **base URL** ke tim FS. Space gratis akan *sleep* kalau lama tidak dipakai. Sebelum demo atau rekaman video, buka `/health` dulu dan tunggu sampai `"status": "ok"`.

## 4. Unggah model ke Google Drive (wajib menurut panduan)

1. Buat folder di Google Drive pribadi, mis. `A26-CS224 – Model AI`.
2. Unggah `models/recommender.joblib`, `models/metrics.json`, dan `models/perbandingan_model.md`.
3. **Bagikan** folder ke `capstone@student.devacademy.id` dengan akses **Viewer** (bisa lihat & unduh).
4. Salin link folder ke README bagian **8. File model**, menggantikan teks *[diisi ...]*.

## 5. GitHub (repo tim, private)

- Taruh folder ini sebagai subfolder, mis. `ai-service/`, di repo tim.
- **Jangan commit:** `.env`, `data/raw/*` (form booking berisi data pribadi). Keduanya sudah ada di `.gitignore`. Cek dengan `git status` sebelum commit.
- Commit kecil dan sering dengan pesan jelas, karena riwayat commit dilihat sebagai bukti kontribusi.

## Kalau ada masalah

| Gejala | Penyebab umum | Solusi |
|---|---|---|
| `cek_llm.py` gagal, log `404`/`not found` | Nama model salah | Ganti `GEMINI_MODEL` sesuai daftar di AI Studio |
| Log `429` / `RESOURCE_EXHAUSTED` | Kuota gratis habis | Tunggu reset. Aplikasi tetap jalan dengan fallback (`sumber_penjelasan: "template"`). |
| FS kena error CORS di browser | Domain belum terdaftar | Tambahkan domain ke `ALLOWED_ORIGINS`, lalu restart Space |
| `/health` → `model_loaded: false` | Versi scikit-learn berbeda / file model tidak ikut | Pastikan `requirements.txt` tidak diubah dan folder `models/` ikut di-push |
| Respons pertama sangat lambat | Space sedang bangun dari sleep | Normal. Panggil `/health` beberapa menit sebelum dipakai. |
