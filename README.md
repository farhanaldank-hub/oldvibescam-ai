# Oldvibescam – Layanan Rekomendasi Kamera (Bagian AE)

Bagian **Next-Gen AI Engineer** dari capstone **A26-CS224** (Asah 2026 led by Dicoding supported by GoTo).
Layanan ini memberi 1–3 rekomendasi kamera sewa sesuai kebutuhan customer, lalu dipakai oleh website tim Full-stack.

> **Status: v0.6.** Kontrak API sudah disepakati dengan tim FS. Model dilatih dengan data sintetis dan diuji dengan 80 skenario validasi berlabel tim AE. Lihat [Keterbatasan](#10-keterbatasan).

---

## 1. Masalah yang diselesaikan

**Pengguna sasaran:** customer Oldvibescam, yang mayoritas pelajar SMA dan mahasiswa, yang menyewa kamera untuk wisuda, acara sekolah atau kampus, konser, liburan, dan pembuatan konten. Pengguna kedua adalah pemilik usaha yang selama ini menjawab pertanyaan customer satu per satu.

**Penanganan sebelum ada solusi:** customer bertanya lewat chat WhatsApp/DM Instagram/TikTok kamera mana yang cocok dan apakah tersedia, menunggu admin membalas dan mengecek jadwal, lalu mengisi Google Form. Informasi spesifikasi, harga, dan ketersediaan tidak ada di satu tempat, sehingga customer sulit memilih kamera sesuai kebutuhan dan budget.

**Solusi AE:** model klasifikasi yang dilatih sendiri untuk menilai kecocokan setiap kamera dengan kebutuhan customer, disajikan lewat REST API (FastAPI). Kemudian LLM (Gemini) dipakai untuk (a) memahami kalimat bebas customer dan (b) menulis alasan rekomendasi. Ranking tetap dilakukan oleh model buatan tim, bukan oleh LLM.

## 2. Arsitektur singkat

```
Website (React, tim FS)
   │  cek ketersediaan tanggal → available_ids
   ▼
POST /api/v1/parse-need ──► LLM (Gemini) ──gagal──► parser kata kunci (fallback)
POST /api/v1/recommend  ──► Model Random Forest (buatan tim) → ranking
                         └► LLM menulis alasan ──gagal──► template (fallback)
```
Kontrak lengkap: [`docs/kontrak_api.md`](docs/kontrak_api.md). Dokumentasi interaktif (Swagger): `GET /docs`.

## 3. Data dan sumbernya

| Data | Sumber | Status | File |
|---|---|---|---|
| Katalog 7 kamera (tipe, resolusi, fitur, jumlah unit) | Daftar unit dari form booking dan pricelist UMKM (semua 7 kamera masih disewakan, dikonfirmasi pemilik); spesifikasi dari informasi publik produsen | Spesifikasi teknis dari sumber publik; jumlah unit selain M10 = 1 (dummy). | `data/catalog_kamera.csv` |
| Harga sewa | Pricelist resmi Oldvibescam (Instagram/WhatsApp, 2 Des 2026) | Harga asli. Sewa multi-hari = harga harian × hari, tanpa diskon (keputusan pemilik); gaya `instan` memakai bundling Instax + paper 175K. | `data/catalog_kamera.csv` |
| Popularitas kamera | Agregat dari ekspor Google Form booking Oldvibescam (Mei 2025 – Nov 2026), dipakai dengan izin pemilik | Hanya angka agregat per kamera. **Nama, nomor HP, dan Instagram penyewa tidak dibaca dan tidak disimpan.** | `data/processed/popularitas.csv` |
| Skenario kebutuhan customer (400) | **SINTETIS** buatan tim. Proporsi durasi dan proporsi gaya (mirrorless ~61%) mengikuti data form booking; budget dan lainnya asumsi tim. | Sementara | `data/synthetic/skenario_sintetis.csv` |
| Label kecocokan | **SEMENTARA:** simulasi penilaian pemilik (asumsi tim) | Diganti label asli dari pemilik | `data/synthetic/label_sementara.csv` |
| Label validasi (80 skenario) | Diisi **tim AE** dengan aturan yang sengaja berbeda dari label sementara: budget batas keras, zoom optik untuk konser, stok M10 (2 unit) didahulukan. Alasan tiap baris ada di kolom catatan. | Bukan penilaian pemilik. Bisa diganti kapan saja jika pemilik mengisi template yang sama (`--sumber pemilik`). | `data/labeling/template_label_terisi_AE.xlsx`, `label_validasi.csv` |

Data form booking mentah **tidak boleh di-commit** (berisi data pribadi). Simpan di `data/raw/`, yang sudah ada di `.gitignore`.

## 4. Preprocessing dan rekayasa fitur

1. **Data form booking:** hanya kolom waktu submit dan unit yang dibaca. Isian dengan beberapa unit dipecah, nama unit dinormalkan ke `camera_id` (mis. "NIKON" → `cam-coolpix`). Popularitas dihitung sebagai permintaan per bulan aktif dalam 6 bulan terakhir, dinormalkan 0–1, supaya unit baru seperti X-A3 tidak dirugikan.
2. **Katalog:** harga total dihitung sesuai pricelist. Digicam dan Instax hanya punya tarif 24 jam, jadi sewa 6 jam dikenai tarif penuh. Gaya `instan` ditambah biaya paket paper. Resolusi yang kosong (jika ada) diisi median digicam.
3. **Pasangan kebutuhan × kamera:** setiap skenario digabung dengan ketujuh kamera, lalu dihitung `harga_total` sesuai durasi.
4. **Encoding:** One-Hot untuk fitur kategori (acara, gaya, pengalaman, durasi, tipe kamera); StandardScaler untuk fitur numerik.
5. **Dua konfigurasi fitur:**
   - `dasar`: atribut kebutuhan dan kamera apa adanya.
   - `rekayasa`: `dasar` + fitur interaksi (`rasio_harga_budget`, `dalam_budget`, `cocok_gaya`, `cocok_pemula`, `mahir_lensa_ganti`, `konten_selfie`).
6. **Pembagian data:** 70% latih / 30% uji, **dibagi per skenario** (GroupShuffleSplit) agar pasangan dari skenario yang sama tidak bocor ke data uji. Tuning hyperparameter memakai GroupKFold 5-fold di data latih.
7. **Keseimbangan kelas:** label positif 39,9% di data latih (26,2% di data validasi), jadi data latih tergolong seimbang dan tidak perlu penanganan. Kalau data latih nanti tidak seimbang (<30% atau >70%), script otomatis memakai `class_weight="balanced"`.

## 5. Perbandingan model

Semua model dilatih dengan **400 skenario sintetis** (tuning hyperparameter memakai GroupKFold di data latih), lalu diuji dengan **80 skenario validasi** yang tidak pernah dipakai saat training. Label validasi dibuat dengan aturan yang berbeda dari label latih, sehingga model tidak sekadar menghafal aturan yang sama.

Metrik ranking dihitung pada 69 skenario validasi yang punya ≥1 kamera cocok:
- `precision@3`: proporsi rekomendasi top-3 yang cocok, dibagi min(3, jumlah kamera yang cocok).
- `hit@1`: rekomendasi pertama cocok.
- `ndcg@3`: kualitas urutan.
- `top3_di_atas_budget`: proporsi rekomendasi yang melebihi budget; makin kecil makin baik.

| model | fitur | precision@3 | hit@1 | ndcg@3 | top3_di_atas_budget | roc_auc | f1 |
|:--|:--|--:|--:|--:|--:|--:|--:|
| Baseline: acak | - | 0.495 | 0.406 | 0.457 | 0.296 | 0.554 | 0.383 |
| Baseline: paling populer | - | 0.524 | 0.304 | 0.445 | 0.471 | 0.547 | 0.377 |
| Logistic Regression | dasar | 0.585 | 0.536 | 0.573 | 0.142 | 0.672 | 0.450 |
| Logistic Regression | rekayasa | 0.882 | 0.884 | 0.879 | 0.142 | **0.920** | **0.777** |
| Random Forest | dasar | 0.872 | 0.783 | 0.835 | 0.154 | 0.887 | 0.693 |
| **Random Forest** | **rekayasa** | **0.947** | **0.928** | **0.929** | 0.142 | 0.911 | 0.740 |

**Model terpilih: Random Forest dengan fitur `rekayasa`** (`max_depth=6`, `n_estimators=400`). Alasannya:
- Terbaik untuk tugas utamanya, yaitu **mengurutkan** kamera: precision@3 0,947, hit@1 0,928, ndcg@3 0,929.
- Logistic Regression sedikit lebih unggul di ROC-AUC dan F1, yang mengukur klasifikasi cocok/tidak per kamera. Untuk rekomendasi, urutan teratas lebih penting.
- Tanpa fitur rekayasa, Random Forest jauh lebih tahan (0,872) dibanding Logistic Regression (0,585), karena bisa menangkap interaksi kebutuhan × kamera sendiri.

**Pengaruh rekayasa fitur:** Logistic Regression naik dari 0,585 ke 0,882 dan Random Forest dari 0,872 ke 0,947.

**Temuan menarik:** baseline "paling populer" hampir sama dengan acak. Kamera paling laris (Canon M10) belum tentu cocok untuk kebutuhan dan budget setiap customer. Inilah alasan rekomendasi perlu dipersonalisasi.

**Catatan:**
- Skor validasi sedikit lebih tinggi daripada uji internal (data sintetis yang disisihkan, precision@3 0,870), karena label validasi tidak mengandung derau acak dan sangat ditentukan oleh budget dan gaya, yang ditangkap baik oleh fitur `rekayasa`.
- `top3_di_atas_budget` mengukur urutan mentah model. Di API, aturan bisnis selalu mendahulukan kamera yang masuk budget.
- Setelah evaluasi, model terpilih dilatih ulang dengan seluruh data (400 sintetis + 80 validasi) dan disimpan sebagai `rf-rekayasa-gabungan-20261202`.

Hasil lengkap ada di `models/metrics.json` dan `models/perbandingan_model.md`, termasuk hyperparameter terbaik. Alur eksperimen lengkap beserta grafiknya ada di [`notebooks/eksperimen_model.ipynb`](notebooks/eksperimen_model.ipynb).

**Fitur paling berpengaruh** (feature importance Random Forest): `rasio_harga_budget` (0,19), `dalam_budget` (0,18), dan `cocok_gaya` (0,16). Jadi model terutama menilai **apakah harga masuk budget** dan **apakah karakter kamera sesuai gaya foto** yang diinginkan. Popularitas hanya berpengaruh kecil (0,02).

## 6. Fitur Gen AI (LLM)

| Fungsi | Peran LLM | Pengaman |
|---|---|---|
| `parse-need` | Kalimat bebas → JSON kebutuhan dengan enum tetap | Output divalidasi Pydantic. Field yang tidak yakin bernilai `null` dan ditanyakan lewat dropdown. Instruksi di dalam pesan customer diabaikan. |
| Penolakan di luar konteks | Mendeteksi pesan yang tidak terkait sewa kamera (`di_luar_konteks: true`) | Customer mendapat pesan sopan dan diarahkan kembali. Fallback kata kunci juga mendeteksi hal yang sama. |
| Alasan rekomendasi | Menulis alasan ≤25 kata per kamera dengan gaya bahasa Oldvibescam (santai, menyapa "kak") | Hanya boleh memakai fakta yang dikirim. `camera_id` dicek harus lengkap. |
| Kegagalan | Timeout (default 8 detik), kuota habis (429), error | Otomatis fallback ke parser kata kunci atau template. Aplikasi tetap jalan (`sumber_penjelasan: "template"`). |

**Prompt terstruktur:** `app/prompts.py` berisi template dengan aturan, daftar nilai yang diizinkan, dan **contoh few-shot** (3 contoh dalam konteks + 1 di luar konteks untuk parsing; 1 contoh untuk penjelasan). Prompt diberi versi (`PROMPT_VERSION`, tampil di `/health`) agar perubahan bisa dilacak.

**Uji 10 pertanyaan di luar konteks:** hasilnya ada di [`docs/hasil_uji_luar_konteks.md`](docs/hasil_uji_luar_konteks.md) (10/10 ditolak, 5/5 pertanyaan kontrol tetap diproses). Jalankan ulang dengan `python scripts/uji_luar_konteks.py` setelah Gemini aktif, agar tabelnya mencatat sumber `llm`.

Provider diatur lewat `LLM_PROVIDER` (`gemini` default, `anthropic`, atau `none`). Kunci API hanya ada di server, tidak pernah di frontend.

## 7. Setup dan menjalankan

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                   # isi GEMINI_API_KEY
python scripts/cek_llm.py                              # cek API key LLM berfungsi

uvicorn app.main:app --reload --port 8000              # buka http://localhost:8000/docs
pytest -q                                              # 36 tes
```

**Membangun ulang data dan model dari awal** (hasil sama karena seed tetap):
```bash
python -m ml.make_popularity data/raw/OldVibesCam_Booking_Form_Jawaban.xlsx   # butuh file form asli (tidak di repo)
python -m ml.make_synthetic                                                    # 400 skenario latih + template label
python -m ml.label_ae                                                          # isi template (penilaian tim AE)
python -m ml.import_owner_labels data/labeling/template_label_terisi_AE.xlsx --sumber ae
python -m ml.train --labels gabungan                                           # latih sintetis, uji 80 validasi
# Kalau pemilik mengisi template_label_pemilik.xlsx:
#   python -m ml.import_owner_labels <file terisi> --sumber pemilik  lalu latih ulang
```

**Deploy ke Hugging Face Spaces, unggah model ke Drive, dan GitHub:** lihat [`docs/deploy.md`](docs/deploy.md).
Daftar keputusan desain dan cara mengubahnya: [`docs/keputusan_desain.md`](docs/keputusan_desain.md).

**Struktur folder:**
```
app/        layanan FastAPI (main, schemas, recommender, llm, prompts, fallback)
ml/         fitur, pembuatan data, pelabelan, training & evaluasi
data/       katalog, popularitas (agregat), data sintetis, label validasi   (data/raw tidak di-commit)
models/     model terlatih + metrik + tabel perbandingan
notebooks/  eksperimen_model.ipynb (sudah dijalankan, berisi output)
scripts/    cek_llm.py, uji_luar_konteks.py
docs/       kontrak API, keputusan desain, panduan deploy, hasil uji
tests/      36 tes otomatis (pytest)
```

## 8. File model

Model terlatih: `models/recommender.joblib` (±beberapa MB).
**Tautan Google Drive:** _[diisi; pastikan capstone@student.devacademy.id punya akses lihat & unduh]_

Untuk memuat model:
```python
import joblib
bundle = joblib.load("models/recommender.joblib")  # {"pipeline", "feature_set", "version", ...}
```
Versi scikit-learn harus sama dengan saat training (1.9.1).

## 9. Pemenuhan checklist Gen AI

**Main Quest (wajib)**

| Checklist | Bukti |
|---|---|
| Menjelaskan masalah, pengguna sasaran, dan penanganan sebelumnya | Bagian 1 |
| Model AI dibangun sendiri sesuai keadaan data | Random Forest (scikit-learn), `ml/train.py`. Bukan TF Hub, AutoML, atau API. |
| Preprocessing sebelum model | Bagian 4, `ml/features.py`, notebook |
| Sumber setiap data dicantumkan | Bagian 3 |
| Fitur Gen AI dengan API proprietary | Gemini untuk memahami input & menulis alasan (bagian 6) |
| Bandingkan ≥2 model dengan metrik sama + alasan | Bagian 5 (Logistic Regression vs Random Forest, 2 konfigurasi fitur, 2 baseline) |
| REST API FastAPI yang bisa diakses online | `app/main.py`, `Dockerfile`, `docs/deploy.md` |

**Side Quest (nilai tambah) yang dikerjakan**

| Checklist | Bukti |
|---|---|
| Cek keseimbangan kelas | 39,9% positif, seimbang. Otomatis `class_weight` jika tidak seimbang (bagian 4). |
| Peningkatan kinerja (tuning hyperparameter) + pengaruhnya | GridSearchCV + GroupKFold; rekayasa fitur menaikkan precision@3 LR 0,585 → 0,882 |
| Uji dengan data uji yang disisihkan + metrik sesuai tugas | 80 skenario validasi, precision@3 / ndcg@3 / hit@1 |
| Prompt terstruktur (template, few-shot) sesuai gaya bahasa usaha | `app/prompts.py` |
| Menolak pertanyaan di luar konteks + uji ≥10 pertanyaan | `docs/hasil_uji_luar_konteks.md` |
| Kontrak API disepakati dengan FS | `docs/kontrak_api.md` (v1.0 disepakati, v1.1 tambahan) |
| Tangani input tidak valid & kegagalan layanan AI (lambat / kuota) | Error 422 seragam, timeout + fallback, tes otomatis |
| Dokumentasi API yang bisa dicoba (Swagger/OpenAPI) | `GET /docs` |

## 10. Keterbatasan

- **Label latih sintetis dan label validasi dibuat tim AE, bukan pemilik.** Aturan keduanya berbeda, tetapi sama-sama asumsi tim, sehingga metrik di atas menunjukkan kemampuan model mengikuti penalaran tim, belum tentu selera customer sebenarnya. Rencana: label dari pemilik atau umpan balik saat demo dipakai untuk validasi ulang.
- **Zoom optik belum menjadi fitur model**, padahal dipakai label validasi untuk acara konser. Ini peluang perbaikan berikutnya.
- **Harga sesuai pricelist tanpa diskon** (keputusan pemilik). Spesifikasi teknis dari sumber publik, dan jumlah unit selain Canon M10 (2 unit) diisi 1 (dummy).
- **Katalog hanya 7 kamera, dan 4 digicam sangat mirip**, sehingga perbedaan antar-digicam terutama ditentukan oleh harga.
- **Data form booking adalah permintaan, bukan booking yang terkonfirmasi.** Data ini hanya dipakai sebagai sinyal popularitas, tidak sebagai bukti jumlah bentrok jadwal.
- **Ketersediaan dan cek bentrok** (termasuk sewa 6 jam) ditangani oleh backend tim FS. Layanan ini hanya menerima `available_ids`.
