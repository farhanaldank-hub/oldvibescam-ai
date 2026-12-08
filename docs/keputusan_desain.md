# Keputusan Desain AE (default) dan Cara Mengubahnya

Keputusan di bawah ini diambil sebagai **default** supaya pekerjaan bisa jalan tanpa menunggu.
Arahan tim (2 Des 2026): pertanyaan yang belum terjawab **langsung diputuskan AE atau diisi dummy**, lalu dicatat di sini.
Setiap keputusan bisa diubah. Kolom "Cara mengubah" menunjukkan file atau perintah yang terdampak.

## A. Keputusan internal AE (sudah dikunci)

| # | Keputusan | Alasan | Cara mengubah |
|---|---|---|---|
| A1 | Rekomendasi = klasifikasi "cocok/tidak" per pasangan (kebutuhan × kamera), diurutkan berdasarkan probabilitas | Memenuhi syarat "model AI dibangun sendiri"; bisa dievaluasi dengan metrik standar | `ml/train.py` |
| A2 | Model utama Random Forest; pembanding Logistic Regression + baseline acak & populer | Perbandingan ≥2 model dengan metrik sama (Main Quest) | Tambah model di `candidates` (`ml/train.py`), lalu latih ulang |
| A3 | Metrik utama precision@3; pendukung hit@1, ndcg@3, pelanggaran budget, ROC-AUC, F1 | Sesuai indikator Project Plan: "1–3 rekomendasi relevan dan sesuai anggaran" | `ranking_metrics()` |
| A4 | ✅ Evaluasi final (8 Des 2026): bandingkan **sumber data latih AE / DS / DS+AE**, uji di **30% skenario DS yang disisihkan + 80 validasi AE**; pilih dengan rata-rata p@3 dan ndcg@3 di kedua uji (`--labels ds`). Terpilih RF rekayasa DS+AE (`rf-rekayasa-dsae-20261208`) | Model dibangun dari data DS (Main Quest); dua aturan label berbeda saling menguji; ndcg ikut dihitung karena kartu pertama paling dilihat | `ml/train.py` → `main_ds()` |
| A23 | Pemetaan skema DS → API (bukan sebaliknya): CAM-xx → cam-xxx, travel → liburan, lainnya → sehari_hari, panggung_jarak_jauh → konser, tujuan foto → gaya, segmen → pengalaman, anggaran/hari × hari → budget (+125K paper untuk instan), >3 hari → 3_hari | Kontrak API dan chat tetap sama; data DS tetap dipakai utuh | `ml/import_ds_needs.py` |
| A24 | Tambah kolom `zoom_optik` di katalog (dari `cameras.csv` DS) dan fitur `konser_zoom`; Coolpix tetap S6400 (12x) | Menutup keterbatasan "zoom belum jadi fitur"; model Coolpix menunggu konfirmasi pemilik | `data/catalog_kamera.csv`, `ml/features.py`, latih ulang |
| A12 | Prompt few-shot dengan gaya bahasa Oldvibescam (santai, menyapa "kak"), diberi versi `PROMPT_VERSION` | Side Quest prompt terstruktur; konsistensi gaya bahasa usaha | `app/prompts.py` |
| A13 | Pesan di luar konteks ditolak sopan, di `parse-need` (`di_luar_konteks`) dan di chat (intent `di_luar_konteks`) | Side Quest penolakan di luar konteks | `app/prompts.py`, `app/fallback.py`, `app/intent.py` |
| A11 | **Label validasi diisi tim AE** (`ml/label_ae.py`): budget batas keras, zoom untuk konser, stok M10 didahulukan, pemula boleh mirrorless | Arahan tim: template dipikirkan sendiri oleh AE. Ditandai jujur sebagai label AE, bukan pemilik. | Ubah aturan di `ml/label_ae.py`, atau ganti dengan isian pemilik (`--sumber pemilik`) |
| A5 | LLM hanya untuk memahami input & menulis alasan, **bukan** menentukan ranking | Larangan Main Quest: API tidak boleh menggantikan model buatan sendiri | `app/llm.py` |
| A6 | Provider LLM: Gemini (gratis); Claude tersedia sebagai opsi | Biaya nol untuk capstone | `.env` → `LLM_PROVIDER` |
| A7 | LLM gagal / lambat (>15 detik) / kuota habis → fallback template, tidak pernah error | Aplikasi tetap bisa dipakai (Side Quest keandalan) | `.env` → `LLM_TIMEOUT_S` |
| A8 | Aturan bisnis: kamera yang masuk budget selalu didahulukan | Indikator Project Plan "masih sesuai anggaran" | `Recommender.rank()` |
| A9 | Kategori input: 6 acara, 3 gaya (vintage/jernih/instan), 3 tingkat pengalaman, 4 durasi | Sesuai karakter Oldvibescam (digicam/Y2K) dan data form (17% sewa 6 jam) | `ml/features.py` + `app/schemas.py`, lalu buat ulang data & latih ulang |
| A14 | ✅ **Asisten chat disetujui tim** (7 Des 2026). Endpoint `POST /api/v1/chat` + `POST /api/v1/predict-intent` | Side Quest intent, RAG, dan chatbot; memberi pengalaman tanya-jawab seperti admin | `app/chat.py`, `app/main.py` |
| A15 | Model intent: **B (TF-IDF karakter 2–5 + LogReg)**, 6 intent | macro-F1 uji manual 0,944 (A 0,889; C 0,911); tahan singkatan chat | `ml/train_intent.py`, lalu latih ulang |
| A16 | Chat **stateless**: website mengirim balik `konteks` (`kebutuhan`, `menunggu`) dan ≤10 giliran `riwayat` | Vercel serverless tidak menyimpan memori antar-permintaan; tidak perlu database di sisi AE | `app/chat.py`, `app/schemas.py` |
| A17 | Chat menanyakan acara → gaya → durasi → budget; **pengalaman default `menengah`** bila tidak disebut | Mengurangi jumlah pertanyaan balik; pengalaman paling sedikit pengaruhnya ke model | `PENGALAMAN_BAWAAN` di `app/chat.py` |
| A18 | RAG: 24 dokumen toko, FAISS IndexFlatIP, embedding `gemini-embedding-001` 768 dim; cadangan TF-IDF karakter | Gratis, ringan untuk bundle Vercel, tetap jalan tanpa kunci | `data/rag/pengetahuan_toko.csv`, lalu `scripts/build_rag_index.py` |
| A19 | Ambang relevansi `RAG_MIN_SCORE=0.55` (Gemini), `RAG_MIN_SCORE_TFIDF=0.18`; jawaban hanya dari dokumen, kalau tidak ada → arahkan ke admin | Mencegah jawaban karangan; ambang Gemini dikalibrasi dari `docs/hasil_uji_rag.md` | `.env` / env Vercel |
| A20 | Keluhan tidak dijawab AI, langsung `aksi: teruskan_ke_admin` | Keluhan butuh manusia; menghindari janji yang tidak bisa ditepati | `app/chat.py` |
| A21 | Kunci antar-server opsional `SERVICE_API_KEY` (header `X-API-Key`), **default tidak aktif** | Menghindari hambatan integrasi awal; bisa dinyalakan bila FS memanggil lewat backend | env `SERVICE_API_KEY` |
| A22 | Paket `anthropic` dikeluarkan dari `requirements.txt` (opsional di dev) | Memperkecil bundle Vercel; Gemini adalah provider utama | `requirements-dev.txt` |
| A10 | ✅ Deploy ke **Vercel** (Hobby, gratis), FastAPI zero-config; Python 3.13 via `.python-version` | HF Spaces Docker kini berbayar; Render menolak verifikasi kartu debit lokal. Vercel tercantum di Panduan dan tanpa kartu. | `Dockerfile` tetap disimpan untuk Render/HF jika nanti tersedia |

## B. Asumsi sementara (menunggu konfirmasi pihak lain)

| # | Asumsi saat ini | Perlu konfirmasi dari | Kalau berubah |
|---|---|---|---|
| B1 | Harga dari pricelist pemilik (2 Des 2026). Sewa multi-hari = harga harian × hari, **tanpa diskon** (dikonfirmasi pemilik). Digicam/Instax 6 jam = tarif 24 jam. | ✅ Dikonfirmasi | Edit `data/catalog_kamera.csv` atau sheet "Kamera" di template, lalu latih ulang |
| B2 | Spesifikasi kamera dari info publik (Nikon = Coolpix S6400). Jumlah unit: M10 = 2, lainnya **diputuskan 1 (dummy)**. | Diputuskan AE | Edit `data/catalog_kamera.csv`, latih ulang |
| B2b | Sony W810, Nikon S6400, dan Instax Mini Evo tetap di katalog | ✅ Dikonfirmasi masih disewakan | Hapus barisnya dari katalog, latih ulang |
| B2c | Gaya `instan` = sewa Instax + paket paper (bundling 175K) | Diputuskan AE (dari pricelist) | Kolom `biaya_paket_cetak` di katalog |
| B3 | Katalog 7 kamera dengan `camera_id` tetap | Pemilik + FS | Tambah baris di katalog dan `UNIT_MAP`, kabari FS, latih ulang |
| B4 | FS mengirim `available_ids`; layanan AE tidak mengakses database (diusulkan di kontrak API v1.0) | FS (menunggu persetujuan kontrak) | Kalau FS mau AE membaca database: tambah klien Supabase di `app/recommender.py` |
| B5 | Frontend boleh memanggil API AE langsung; disarankan lewat backend FS (Side Quest FS) | FS | Tidak ada perubahan kode; cukup ubah `ALLOWED_ORIGINS` |
| B6 | ✅ `customer_needs` (760 skenario berlabel) diterima dari DS1, 8 Des 2026. Kalimat intent dan dokumen RAG masih buatan AE | – | Data DS baru: ganti `data/ds/customer_needs.csv`, jalankan `python -m ml.import_ds_needs` lalu `python -m ml.train --labels ds` |
| B8 | Model Nikon Coolpix = S6400 (12x zoom, 16 MP). DS memakai nilai tipikal 5x | Pemilik | Ubah baris `cam-coolpix` di `data/catalog_kamera.csv` dan dokumen RAG K17, latih ulang |
| B9 | `prioritas_kualitas` dan `butuh_video` dari DS belum dipakai model | FS (kontrak versi berikutnya) | Tambah field opsional di `app/schemas.py`, fitur di `ml/features.py`, latih ulang | Kalau DS yang membuat: ganti file di `data/synthetic/` dengan format kolom yang sama |
| B7 | Distribusi kebutuhan customer (acara, gaya, budget) = asumsi tim | Pemilik / DS | Ubah konstanta `P_*` di `ml/make_synthetic.py` |

## C. Bukan wewenang AE (hanya dicatat)

- Cek bentrok jadwal dan sewa per jam: FS (chat hanya mengirim `aksi: pilih_tanggal`).
- Persetujuan kontrak API v1.0: FS.
- Pembersihan dan anonimisasi data form booking secara penuh: DS (Main Quest DS).
- Izin pemakaian data booking: pemilik.

## Siklus perubahan standar

```bash
# setelah ada data/keputusan baru
python -m ml.make_synthetic                 # kalau kategori atau distribusi berubah
python -m ml.import_owner_labels <file>     # kalau label/harga pemilik masuk
python -m ml.import_ds_needs                # kalau DS mengirim customer_needs baru
python -m ml.train --labels ds              # latih ulang + tabel perbandingan baru
pytest -q                                   # pastikan API tetap benar
```
Model baru otomatis mendapat versi baru (`model_version`). Tabel di README diperbarui dari `models/perbandingan_model.md`.
Perubahan kontrak API: naikkan versi di `docs/kontrak_api.md` dan kabari FS sebelum deploy.
Model intent: `python -m ml.train_intent`. Dokumen RAG berubah: `python scripts/build_rag_index.py` lalu `python scripts/uji_rag.py`.
