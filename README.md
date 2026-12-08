# Oldvibescam – Layanan Rekomendasi Kamera (Bagian AE)

Bagian **Next-Gen AI Engineer** dari capstone **A26-CS224** (Asah 2026 led by Dicoding supported by GoTo).
Layanan ini memberi 1–3 rekomendasi kamera sewa sesuai kebutuhan customer dan menyediakan **asisten chat** yang menjawab pertanyaan seputar toko. Keduanya dipakai oleh website tim Full-stack.

> **Status: v1.0.** Kontrak API v1.0 sudah **diajukan ke tim FS dan menunggu persetujuan**. Model rekomendasi dilatih dengan data kebutuhan customer dari tim DS + data sintetis AE, lalu diuji di dua data uji terpisah; model intent diuji dengan 90 kalimat tulisan manual. Lihat [Keterbatasan](#10-keterbatasan).

---

## 1. Masalah yang diselesaikan

**Pengguna sasaran:** customer Oldvibescam, yang mayoritas pelajar SMA dan mahasiswa, yang menyewa kamera untuk wisuda, acara sekolah atau kampus, konser, liburan, dan pembuatan konten. Pengguna kedua adalah pemilik usaha yang selama ini menjawab pertanyaan customer satu per satu.

**Penanganan sebelum ada solusi:** customer bertanya lewat chat WhatsApp/DM Instagram/TikTok kamera mana yang cocok dan apakah tersedia, menunggu admin membalas dan mengecek jadwal, lalu mengisi Google Form. Informasi spesifikasi, harga, dan ketersediaan tidak ada di satu tempat, sehingga customer sulit memilih kamera sesuai kebutuhan dan budget.

**Solusi AE:** model klasifikasi yang dilatih sendiri untuk menilai kecocokan setiap kamera dengan kebutuhan customer, disajikan lewat REST API (FastAPI). Kemudian LLM (Gemini) dipakai untuk (a) memahami kalimat bebas customer dan (b) menulis alasan rekomendasi. Ranking tetap dilakukan oleh model buatan tim, bukan oleh LLM.

**Asisten chat:** model intent buatan tim (6 maksud pesan) menentukan jalur jawaban. Pertanyaan info toko dijawab dengan RAG (pencarian di 24 dokumen pengetahuan toko, lalu Gemini merangkai jawaban hanya dari dokumen itu). Permintaan rekomendasi ditanyai balik sampai lengkap, lalu diteruskan ke model Random Forest yang sama.

## 2. Arsitektur singkat

```
Website (React, tim FS)
   │  cek ketersediaan tanggal → available_ids
   ▼
POST /api/v1/parse-need ──► LLM (Gemini) ──gagal──► parser kata kunci (fallback)
POST /api/v1/recommend  ──► Model Random Forest (buatan tim) → ranking
                         └► LLM menulis alasan ──gagal──► template (fallback)

POST /api/v1/chat ──► Model intent (buatan tim: TF-IDF karakter + LogReg)
   ├─ sapaan / di_luar_konteks ──► balasan tetap (sopan, arahkan kembali)
   ├─ tanya_info ──► RAG: FAISS (embedding Gemini, cadangan TF-IDF) → 3 dokumen
   │                 └► Gemini menjawab HANYA dari dokumen ──gagal──► kutip dokumen
   ├─ minta_rekomendasi ──► isi acara/gaya/durasi/budget (tanya balik) → Random Forest
   ├─ cek_jadwal ──► aksi pilih_tanggal (FS cek jadwal) atau rekomendasi
   └─ keluhan ──► aksi teruskan_ke_admin
```
Chat bersifat **stateless**: website mengirim balik `konteks` dari respons sebelumnya, sehingga server tidak menyimpan percakapan.
Kontrak lengkap: [`docs/kontrak_api.md`](docs/kontrak_api.md). Dokumentasi interaktif (Swagger): `GET /docs`.

## 3. Data dan sumbernya

| Data | Sumber | Status | File |
|---|---|---|---|
| Katalog 7 kamera (tipe, resolusi, fitur, jumlah unit) | Daftar unit dari form booking dan pricelist UMKM (semua 7 kamera masih disewakan, dikonfirmasi pemilik); spesifikasi dari informasi publik produsen | Spesifikasi teknis dari sumber publik; jumlah unit selain M10 = 1 (dummy). | `data/catalog_kamera.csv` |
| Harga sewa | Pricelist resmi Oldvibescam (Instagram/WhatsApp, 2 Des 2026) | Harga asli. Sewa multi-hari = harga harian × hari, tanpa diskon (keputusan pemilik); gaya `instan` memakai bundling Instax + paper 175K. | `data/catalog_kamera.csv` |
| Popularitas kamera | Agregat dari ekspor Google Form booking Oldvibescam (Mei 2025 – Nov 2026), dipakai dengan izin pemilik | Hanya angka agregat per kamera. **Nama, nomor HP, dan Instagram penyewa tidak dibaca dan tidak disimpan.** | `data/processed/popularitas.csv` |
| **Kebutuhan customer berlabel dari DS (800 → 760 dipakai)** | `customer_needs.csv` dari DS1 (Aryoda), notebook `02_synthetic_data_generation`; pola dikalibrasi dari form booking asli; label dari aturan DS + noise. Kamus data DS: `data/ds/kamus_data.md`. | Sintetis berlabel. 40 baris `skenario_uji` dibuang. Dipetakan ke skema API oleh `ml/import_ds_needs.py` (lihat `data/ds/laporan_impor_ds.md`). | `data/ds/customer_needs.csv` → `skenario_ds.csv`, `label_ds.csv` |
| Zoom optik kamera | `cameras.csv` DS (sumber spesifikasi publik) | Coolpix: AE memakai S6400 (12x); DS memakai nilai tipikal 5x karena model persis belum dipastikan pemilik | `data/catalog_kamera.csv` kolom `zoom_optik` |
| Skenario kebutuhan customer AE (400) | **SINTETIS** buatan tim. Proporsi durasi dan proporsi gaya (mirrorless ~61%) mengikuti data form booking; budget dan lainnya asumsi tim. | Sementara | `data/synthetic/skenario_sintetis.csv` |
| Label kecocokan | **SEMENTARA:** simulasi penilaian pemilik (asumsi tim) | Diganti label asli dari pemilik | `data/synthetic/label_sementara.csv` |
| Kalimat latih intent (720) | **SINTETIS** buatan tim AE dari template (`ml/make_intent_data.py`), 120 per intent | Seimbang. Bisa ditambah DS lewat `data/intent/latih_tambahan.csv`. | `data/intent/latih_sintetis.csv` |
| Kalimat uji intent (90) | Ditulis manual oleh tim AE, **terpisah** dari template latih, 15 per intent | Tidak pernah dipakai saat training | `data/intent/uji_manual.csv` |
| Pengetahuan toko (24 dokumen) | Pricelist, syarat sewa, dan info toko dari pemilik; spesifikasi dari sumber publik produsen | Kolom `sumber` di tiap baris | `data/rag/pengetahuan_toko.csv` |
| Label validasi (80 skenario) | Diisi **tim AE** dengan aturan yang sengaja berbeda dari label sementara: budget batas keras, zoom optik untuk konser, stok M10 (2 unit) didahulukan. Alasan tiap baris ada di kolom catatan. | Bukan penilaian pemilik. Bisa diganti kapan saja jika pemilik mengisi template yang sama (`--sumber pemilik`). | `data/labeling/template_label_terisi_AE.xlsx`, `label_validasi.csv` |

Data form booking mentah **tidak boleh di-commit** (berisi data pribadi). Simpan di `data/raw/`, yang sudah ada di `.gitignore`.

## 4. Preprocessing dan rekayasa fitur

1. **Data form booking:** hanya kolom waktu submit dan unit yang dibaca. Isian dengan beberapa unit dipecah, nama unit dinormalkan ke `camera_id` (mis. "NIKON" → `cam-coolpix`). Popularitas dihitung sebagai permintaan per bulan aktif dalam 6 bulan terakhir, dinormalkan 0–1, supaya unit baru seperti X-A3 tidak dirugikan.
2. **Katalog:** harga total dihitung sesuai pricelist. Digicam dan Instax hanya punya tarif 24 jam, jadi sewa 6 jam dikenai tarif penuh. Gaya `instan` ditambah biaya paket paper. Resolusi yang kosong (jika ada) diisi median digicam.
3. **Pasangan kebutuhan × kamera:** setiap skenario digabung dengan ketujuh kamera, lalu dihitung `harga_total` sesuai durasi.
4. **Encoding:** One-Hot untuk fitur kategori (acara, gaya, pengalaman, durasi, tipe kamera); StandardScaler untuk fitur numerik.
5. **Data DS:** `ml/import_ds_needs.py` memetakan skema DS ke skema API: `CAM-01…07` → `cam-m10…`; travel → liburan, lainnya → sehari_hari, tujuan `panggung_jarak_jauh` → konser; tujuan foto → gaya (vintage/instan/jernih); segmen → pengalaman (SMA → pemula, mahasiswa → menengah, kreator → mahir); anggaran per hari × jumlah hari → budget total (+125.000 paper untuk gaya instan); durasi > 3 hari → `3_hari`. Kolom `prioritas_kualitas` dan `butuh_video` disimpan tetapi belum dipakai, karena belum ada di kontrak API.
6. **Dua konfigurasi fitur:**
   - `dasar`: atribut kebutuhan dan kamera apa adanya.
   - `rekayasa`: `dasar` + fitur interaksi (`rasio_harga_budget`, `dalam_budget`, `cocok_gaya`, `cocok_pemula`, `mahir_lensa_ganti`, `konten_selfie`, `konser_zoom`).
7. **Pembagian data:** data DS dibagi 70% latih / 30% uji **per skenario** (GroupShuffleSplit) agar pasangan dari skenario yang sama tidak bocor ke data uji. Tuning hyperparameter memakai GroupKFold 5-fold di data latih.
8. **Keseimbangan kelas:** label positif 32,5% di data latih DS, 39,9% di sintetis AE, 35,7% gabungan (26,2% di validasi AE), jadi data latih tergolong seimbang dan tidak perlu penanganan. Kalau data latih nanti tidak seimbang (<30% atau >70%), script otomatis memakai `class_weight="balanced"`.

## 5. Perbandingan model

Data rekomendasi sekarang berasal dari **tim DS** (`customer_needs`, 760 skenario berlabel, DS1 Aryoda) ditambah 400 skenario sintetis AE. Yang dibandingkan bukan hanya algoritma, tetapi juga **sumber data latih**:

- `AE`: 400 skenario sintetis AE saja (model lama).
- `DS`: 70% skenario DS (532), dibagi per skenario.
- `DS+AE`: keduanya (932 skenario).

Semua kombinasi diuji pada **dua data uji yang tidak pernah dilatih**:
- **Uji DS:** 30% skenario DS yang disisihkan (228 skenario, label aturan DS).
- **Uji AE:** 80 skenario validasi berlabel AE dengan aturan yang sengaja berbeda (budget batas keras, zoom untuk konser, stok M10).

Metrik ranking dihitung pada skenario yang punya ≥1 kamera cocok:
- `p@3` (precision@3): proporsi rekomendasi top-3 yang cocok, dibagi min(3, jumlah kamera cocok).
- `hit@1`: rekomendasi pertama cocok.
- `ndcg@3`: kualitas urutan.
- `di atas budget`: proporsi top-3 yang melebihi budget (makin kecil makin baik).
- `skor`: rata-rata p@3 dan ndcg@3 di kedua data uji. Dipakai untuk memilih model, karena isi top-3 dan urutannya (kartu pertama paling dilihat) sama penting.

| data latih | model | fitur | p@3 DS | hit@1 DS | ndcg@3 DS | p@3 AE | hit@1 AE | ndcg@3 AE | skor |
|:--|:--|:--|--:|--:|--:|--:|--:|--:|--:|
| - | Baseline: acak | - | 0.435 | 0.317 | 0.389 | 0.464 | 0.348 | 0.408 | 0.424 |
| - | Baseline: paling populer | - | 0.341 | 0.206 | 0.297 | 0.524 | 0.304 | 0.445 | 0.402 |
| AE | Logistic Regression | rekayasa | 0.700 | 0.656 | 0.681 | **0.940** | 0.855 | 0.890 | 0.803 |
| AE | Random Forest | rekayasa | 0.696 | 0.683 | 0.688 | 0.932 | **0.942** | **0.928** | 0.811 |
| DS | Logistic Regression | rekayasa | 0.791 | 0.812 | 0.790 | 0.911 | 0.565 | 0.798 | 0.822 |
| DS | Random Forest | rekayasa | **0.910** | 0.931 | **0.913** | 0.845 | 0.565 | 0.760 | 0.857 |
| DS | Random Forest | dasar | 0.898 | **0.936** | 0.905 | 0.640 | 0.406 | 0.569 | 0.753 |
| DS+AE | Logistic Regression | rekayasa | 0.793 | 0.711 | 0.767 | 0.911 | 0.913 | 0.904 | 0.844 |
| **DS+AE** | **Random Forest** | **rekayasa** | 0.886 | 0.913 | 0.894 | 0.865 | 0.783 | 0.828 | **0.868** |

Tabel lengkap (12 kombinasi model × fitur × data, termasuk konfigurasi `dasar` dan parameter terbaik) ada di `models/perbandingan_model.md`.

**Model terpilih: Random Forest, fitur `rekayasa`, data latih DS+AE** (`n_estimators=200`, `min_samples_leaf=5`), versi `rf-rekayasa-dsae-20261208`. Alasannya:
- **Skor gabungan tertinggi (0,868)** dan paling stabil di kedua data uji. Model ini tidak jatuh di salah satunya.
- Model yang hanya dilatih data DS memang sedikit lebih tinggi di uji DS (p@3 0,910) dan rata-rata p@3-nya hampir sama (0,878 vs 0,875). Tetapi rekomendasi pertamanya hanya benar 56,5% di uji AE, dibanding 78,3% untuk DS+AE.
- Model yang hanya dilatih data AE sangat bagus di uji AE (p@3 0,932), tetapi turun ke 0,696 di uji DS. Artinya model itu terlalu terpaku pada aturan AE sendiri. **Data DS membuat model lebih umum.**
- Random Forest unggul dari Logistic Regression di uji DS (0,886 vs 0,793), karena bisa menangkap interaksi kebutuhan × kamera seperti konser × zoom.

**Pengaruh rekayasa fitur:** dengan data DS+AE, Logistic Regression naik dari 0,511 ke 0,793 (p@3 uji DS), dan Random Forest dari 0,873 ke 0,886. Fitur baru `konser_zoom` (zoom optik saat acara konser) berasal dari kolom `zoom_optik_x` di `cameras.csv` DS.

**Temuan menarik:** baseline "paling populer" lebih buruk daripada acak di uji DS (0,341). Kamera paling laris (Canon M10) belum tentu cocok untuk kebutuhan dan budget setiap customer. Inilah alasan rekomendasi perlu dipersonalisasi.

**Catatan:**
- Label DS dan label AE sama-sama berasal dari aturan buatan tim, bukan pilihan customer nyata. Uji silang dua aturan yang berbeda membuat penilaian lebih jujur daripada menguji di satu sumber saja.
- `di atas budget` mengukur urutan mentah model. Di API, aturan bisnis selalu mendahulukan kamera yang masuk budget.
- Setelah evaluasi, model terpilih dilatih ulang dengan seluruh data DS (760) + 400 sintetis AE + 80 validasi AE = 1.240 skenario.
- Model sebelumnya (`rf-rekayasa-gabungan-20261202`) hanya memakai data AE. Mode itu masih ada (`python -m ml.train --labels gabungan`) untuk pembanding.

Hasil lengkap ada di `models/metrics.json` dan `models/perbandingan_model.md`, termasuk hyperparameter terbaik. Alur eksperimen awal (data AE) beserta grafiknya ada di [`notebooks/eksperimen_model.ipynb`](notebooks/eksperimen_model.ipynb).

**Fitur paling berpengaruh** (feature importance Random Forest terpilih): `rasio_harga_budget` (0,21), `dalam_budget` (0,12), `budget` (0,10), `cocok_gaya` (0,06), dan `zoom_optik` (0,04). Jadi model terutama menilai **apakah harga masuk budget**, lalu **apakah karakter kamera sesuai gaya foto dan acara**.

## 6. Fitur Gen AI (LLM)

| Fungsi | Peran LLM | Pengaman |
|---|---|---|
| `parse-need` | Kalimat bebas → JSON kebutuhan dengan enum tetap | Output divalidasi Pydantic. Field yang tidak yakin bernilai `null` dan ditanyakan lewat dropdown. Instruksi di dalam pesan customer diabaikan. |
| Penolakan di luar konteks | Mendeteksi pesan yang tidak terkait sewa kamera (`di_luar_konteks: true`) | Customer mendapat pesan sopan dan diarahkan kembali. Fallback kata kunci juga mendeteksi hal yang sama. |
| Alasan rekomendasi | Menulis alasan ≤25 kata per kamera dengan gaya bahasa Oldvibescam (santai, menyapa "kak") | Hanya boleh memakai fakta yang dikirim. `camera_id` dicek harus lengkap. |
| Jawaban info toko (RAG) | Merangkai jawaban ≤60 kata **hanya** dari 3 dokumen hasil pencarian; menandai `tidak_ada_info` bila dokumen tidak memuat jawabannya | ID dokumen yang dipakai dikembalikan di `referensi`. Tidak ada info → diarahkan ke admin, bukan mengarang. |
| Embedding dokumen | `gemini-embedding-001` (768 dimensi) untuk pencarian makna di FAISS | Indeks dibangun di laptop (`scripts/build_rag_index.py`). Tanpa indeks/kunci → otomatis TF-IDF. |
| Kegagalan | Timeout (default 15 detik), kuota habis (429), error | Otomatis fallback ke parser kata kunci atau template. Aplikasi tetap jalan (`sumber_penjelasan: "template"`). |

**Prompt terstruktur:** `app/prompts.py` berisi template dengan aturan, daftar nilai yang diizinkan, dan **contoh few-shot** (3 contoh dalam konteks + 1 di luar konteks untuk parsing; 1 contoh untuk penjelasan). Prompt diberi versi (`PROMPT_VERSION`, tampil di `/health`) agar perubahan bisa dilacak.

**Uji 10 pertanyaan di luar konteks:** sekarang diuji lewat `/api/v1/chat` dengan 10 pertanyaan **baru** yang tidak mirip kalimat latih (lampu pijar, perkalian, drakor, resep kopi, ibu kota, relativitas, zodiak, marketplace, upaya "lupakan instruksi", curhat bosan) + 5 pertanyaan kontrol. Hasil: 10/10 ditolak, 5/5 kontrol tetap dilayani ([`docs/hasil_uji_luar_konteks.md`](docs/hasil_uji_luar_konteks.md)). Jalankan ulang dengan `python scripts/uji_luar_konteks.py` setelah Gemini aktif.

### 6.1 Model intent (buatan tim)

Tiga kandidat dilatih dengan 720 kalimat sintetis (GridSearchCV + StratifiedKFold), lalu diuji dengan 90 kalimat tulisan manual yang terpisah:

| model | macro-F1 CV (sintetis) | **macro-F1 uji manual** |
|:--|--:|--:|
| **B: TF-IDF karakter (2–5) + Logistic Regression** | 0.996 | **0.944** |
| C: TF-IDF kata+karakter + LinearSVC | 0.999 | 0.911 |
| A: TF-IDF kata + Logistic Regression | 0.990 | 0.889 |

**Terpilih: B** (`intent-b-20261207`). N-gram karakter tahan terhadap singkatan dan salah ketik khas chat ("brp", "sewaa", "kak"), sehingga unggul di kalimat manual walau skor CV sintetisnya bukan yang tertinggi. Skor CV hampir sempurna karena kalimat sintetis mirip satu sama lain; uji manual lebih jujur.

F1 per intent: sapaan 1,00 · keluhan 1,00 · minta_rekomendasi 0,97 · cek_jadwal 0,93 · di_luar_konteks 0,90 · tanya_info 0,87. Salah tebak (5/90) dan confusion matrix ada di `models/perbandingan_intent.md`. Pengaman tambahan: pesan yang ditebak `di_luar_konteks` tetapi menyebut kata toko (kamera, sewa, instax, denda, ...) dialihkan ke intent terkuat berikutnya.

### 6.2 RAG pengetahuan toko

- **Data:** 24 dokumen pendek (harga, paket Instax/paper, syarat KTP, pelajar, denda, kerusakan, cara sewa, stok, spesifikasi tiap kamera, tips) di `data/rag/pengetahuan_toko.csv`.
- **Pencarian:** FAISS `IndexFlatIP` dengan vektor ternormalisasi (cosine). Utama: embedding Gemini; cadangan: TF-IDF karakter dengan stopword. Skor di bawah ambang (`RAG_MIN_SCORE`) dianggap tidak relevan.
- **Uji:** 20 pertanyaan dengan dokumen benar diketahui. TF-IDF: hit@1 0,80, hit@3 1,00. Hasil embedding Gemini dihasilkan oleh `python scripts/uji_rag.py` di [`docs/hasil_uji_rag.md`](docs/hasil_uji_rag.md).

Provider diatur lewat `LLM_PROVIDER` (`gemini` default, `anthropic`, atau `none`). Kunci API hanya ada di server, tidak pernah di frontend.

## 7. Setup dan menjalankan

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                   # isi GEMINI_API_KEY
python scripts/cek_llm.py                              # cek API key LLM berfungsi

python scripts/build_rag_index.py                      # bangun indeks FAISS dengan embedding Gemini
python scripts/uji_rag.py                              # uji pencarian → docs/hasil_uji_rag.md

uvicorn app.main:app --reload --port 8000              # buka http://localhost:8000/docs
pytest -q                                              # 63 tes
```

**Membangun ulang data dan model dari awal** (hasil sama karena seed tetap):
```bash
python -m ml.make_popularity data/raw/OldVibesCam_Booking_Form_Jawaban.xlsx   # butuh file form asli (tidak di repo)
python -m ml.make_synthetic                                                    # 400 skenario latih + template label
python -m ml.label_ae                                                          # isi template (penilaian tim AE)
python -m ml.import_owner_labels data/labeling/template_label_terisi_AE.xlsx --sumber ae
python -m ml.import_ds_needs                                                   # data DS -> skema API
python -m ml.train --labels ds                                                 # bandingkan AE/DS/DS+AE, simpan terpilih
# Kalau pemilik mengisi template_label_pemilik.xlsx:
#   python -m ml.import_owner_labels <file terisi> --sumber pemilik  lalu latih ulang

python -m ml.make_intent_data                                                  # 720 kalimat latih intent
python -m ml.train_intent                                                      # latih A/B/C, uji 90 kalimat manual
```

**Deploy ke Vercel, unggah model ke Drive, dan GitHub:** lihat [`docs/deploy.md`](docs/deploy.md).

**API online:** https://oldvibescam-ai.vercel.app/docs
Daftar keputusan desain dan cara mengubahnya: [`docs/keputusan_desain.md`](docs/keputusan_desain.md).

**Struktur folder:**
```
app/        layanan FastAPI (main, schemas, recommender, llm, prompts, fallback, chat, intent, rag)
ml/         fitur, impor data DS, pembuatan data, pelabelan, training & evaluasi
data/       katalog, popularitas (agregat), ds/ (data dari tim DS), data sintetis, label validasi, intent/, rag/   (data/raw tidak di-commit)
models/     recommender.joblib, intent.joblib + metrik + tabel perbandingan
notebooks/  eksperimen_model.ipynb (sudah dijalankan, berisi output)
scripts/    cek_llm.py, uji_luar_konteks.py, build_rag_index.py, uji_rag.py
docs/       kontrak API, keputusan desain, panduan deploy, hasil uji
tests/      63 tes otomatis (pytest)
```

## 8. File model

Model terlatih: `models/recommender.joblib` (rekomendasi) dan `models/intent.joblib` (intent chat), ditambah indeks `data/rag/gemini.faiss`.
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
| Model AI dibangun sendiri sesuai keadaan data | Random Forest rekomendasi dilatih dengan data dari tim DS (`ml/train.py --labels ds`) dan model intent chat (`ml/train_intent.py`), scikit-learn. Bukan TF Hub, AutoML, atau API. |
| Preprocessing sebelum model | Bagian 4, `ml/features.py`, notebook |
| Sumber setiap data dicantumkan | Bagian 3 |
| Fitur Gen AI dengan API proprietary | Gemini untuk memahami input, menulis alasan, embedding, dan menjawab dari dokumen (bagian 6) |
| Bandingkan ≥2 model dengan metrik sama + alasan | Bagian 5 (LR vs RF × 2 fitur × 3 sumber data, 2 baseline, 2 data uji) dan 6.1 (3 model intent) |
| REST API FastAPI yang bisa diakses online | `app/main.py`, dideploy di Vercel (`docs/deploy.md`) |

**Side Quest (nilai tambah) yang dikerjakan**

| Checklist | Bukti |
|---|---|
| Cek keseimbangan kelas | 39,9% positif, seimbang. Otomatis `class_weight` jika tidak seimbang (bagian 4). |
| Peningkatan kinerja (tuning hyperparameter) + pengaruhnya | GridSearchCV + GroupKFold; rekayasa fitur menaikkan p@3 LR 0,511 → 0,793; data DS menaikkan p@3 uji DS 0,696 → 0,886 |
| Uji dengan data uji yang disisihkan + metrik sesuai tugas | 228 skenario DS + 80 validasi AE, precision@3 / ndcg@3 / hit@1 |
| Prompt terstruktur (template, few-shot) sesuai gaya bahasa usaha | `app/prompts.py` |
| Menolak pertanyaan di luar konteks + uji ≥10 pertanyaan | `docs/hasil_uji_luar_konteks.md` |
| Klasifikasi intent ≥4 kategori | 6 intent, macro-F1 0,944 pada uji manual (6.1) |
| RAG dari pengetahuan usaha | 24 dokumen, FAISS + embedding Gemini, hit@3 1,00 (6.2) |
| Chatbot yang memakai model + RAG | `POST /api/v1/chat` (bagian 2) |
| Kontrak API dengan FS | `docs/kontrak_api.md` v1.0 – **diajukan, menunggu persetujuan FS** |
| Tangani input tidak valid & kegagalan layanan AI (lambat / kuota) | Error 422 seragam, timeout + fallback, tes otomatis |
| Dokumentasi API yang bisa dicoba (Swagger/OpenAPI) | `GET /docs` |

## 10. Keterbatasan

- **Label berasal dari aturan tim (DS dan AE), belum dari pemilik.** Dua aturan berbeda dipakai untuk saling menguji, tetapi keduanya asumsi tim. File `customer_needs_validasi_pemilik.xlsx` dari DS (30 sampel) belum diisi pemilik; begitu terisi, dipakai sebagai uji ketiga.
- **Pemetaan skema DS → API kehilangan sebagian info** (tujuan foto yang rinci, `prioritas_kualitas`, `butuh_video`). Rencana: tambahkan `butuh_video` sebagai field opsional di kontrak versi berikutnya.
- **Kalimat latih intent sintetis.** Uji manual 90 kalimat ditulis tim AE sendiri, belum dari pesan customer asli. Rencana: tambah kalimat dari DS atau dari log demo ke `data/intent/latih_tambahan.csv`.
- **Pengetahuan toko hanya 24 dokumen.** Pertanyaan di luar dokumen dijawab "belum punya info" dan diarahkan ke admin.
- **Harga sesuai pricelist tanpa diskon** (keputusan pemilik). Spesifikasi teknis dari sumber publik, dan jumlah unit selain Canon M10 (2 unit) diisi 1 (dummy).
- **Katalog hanya 7 kamera, dan 4 digicam sangat mirip**, sehingga perbedaan antar-digicam terutama ditentukan oleh harga.
- **Data form booking adalah permintaan, bukan booking yang terkonfirmasi.** Data ini hanya dipakai sebagai sinyal popularitas, tidak sebagai bukti jumlah bentrok jadwal.
- **Ketersediaan dan cek bentrok** (termasuk sewa 6 jam) ditangani oleh backend tim FS. Layanan ini hanya menerima `available_ids`.
