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
| A4 | Evaluasi final: **latih dengan 400 skenario sintetis, uji dengan 80 skenario validasi** (`--labels gabungan`) | 80 label terlalu sedikit untuk dibagi lagi; label validasi dibuat dengan aturan berbeda sehingga model tidak menghafal | Pilih mode `sementara` / `validasi` / `gabungan` |
| A12 | Prompt few-shot dengan gaya bahasa Oldvibescam (santai, menyapa "kak"), diberi versi `PROMPT_VERSION` | Side Quest prompt terstruktur; konsistensi gaya bahasa usaha | `app/prompts.py` |
| A13 | Pesan di luar konteks ditolak sopan lewat `parse-need` (`di_luar_konteks`), tanpa membuat chatbot penuh | Side Quest penolakan di luar konteks tetap dalam scope MVP (chatbot di luar scope) | `app/prompts.py`, `app/fallback.py` (`CAMERA_WORDS`) |
| A11 | **Label validasi diisi tim AE** (`ml/label_ae.py`): budget batas keras, zoom untuk konser, stok M10 didahulukan, pemula boleh mirrorless | Arahan tim: template dipikirkan sendiri oleh AE. Ditandai jujur sebagai label AE, bukan pemilik. | Ubah aturan di `ml/label_ae.py`, atau ganti dengan isian pemilik (`--sumber pemilik`) |
| A5 | LLM hanya untuk memahami input & menulis alasan, **bukan** menentukan ranking | Larangan Main Quest: API tidak boleh menggantikan model buatan sendiri | `app/llm.py` |
| A6 | Provider LLM: Gemini (gratis); Claude tersedia sebagai opsi | Biaya nol untuk capstone | `.env` → `LLM_PROVIDER` |
| A7 | LLM gagal / lambat (>8 detik) / kuota habis → fallback template, tidak pernah error | Aplikasi tetap bisa dipakai (Side Quest keandalan) | `.env` → `LLM_TIMEOUT_S` |
| A8 | Aturan bisnis: kamera yang masuk budget selalu didahulukan | Indikator Project Plan "masih sesuai anggaran" | `Recommender.rank()` |
| A9 | Kategori input: 6 acara, 3 gaya (vintage/jernih/instan), 3 tingkat pengalaman, 4 durasi | Sesuai karakter Oldvibescam (digicam/Y2K) dan data form (17% sewa 6 jam) | `ml/features.py` + `app/schemas.py`, lalu buat ulang data & latih ulang |
| A10 | Deploy ke Hugging Face Spaces (Docker) | Gratis dan sesuai Project Plan; Render sebagai cadangan | `Dockerfile` dapat dipakai di keduanya |

## B. Asumsi sementara (menunggu konfirmasi pihak lain)

| # | Asumsi saat ini | Perlu konfirmasi dari | Kalau berubah |
|---|---|---|---|
| B1 | Harga dari pricelist pemilik (2 Des 2026). Sewa multi-hari = harga harian × hari, **tanpa diskon** (dikonfirmasi pemilik). Digicam/Instax 6 jam = tarif 24 jam. | ✅ Dikonfirmasi | Edit `data/catalog_kamera.csv` atau sheet "Kamera" di template, lalu latih ulang |
| B2 | Spesifikasi kamera dari info publik (Nikon = Coolpix S6400). Jumlah unit: M10 = 2, lainnya **diputuskan 1 (dummy)**. | Diputuskan AE | Edit `data/catalog_kamera.csv`, latih ulang |
| B2b | Sony W810, Nikon S6400, dan Instax Mini Evo tetap di katalog | ✅ Dikonfirmasi masih disewakan | Hapus barisnya dari katalog, latih ulang |
| B2c | Gaya `instan` = sewa Instax + paket paper (bundling 175K) | Diputuskan AE (dari pricelist) | Kolom `biaya_paket_cetak` di katalog |
| B3 | Katalog 7 kamera dengan `camera_id` tetap | Pemilik + FS | Tambah baris di katalog dan `UNIT_MAP`, kabari FS, latih ulang |
| B4 | ✅ FS mengirim `available_ids`; layanan AE tidak mengakses database (kontrak API v1.0 disepakati) | – | Kalau FS mau AE membaca database: tambah klien Supabase di `app/recommender.py` |
| B5 | Frontend memanggil API AE langsung (tanpa backend Express) | FS | Tidak ada perubahan kode; cukup ubah `ALLOWED_ORIGINS` |
| B6 | Data sintetis & label dibuat oleh AE | DS | Kalau DS yang membuat: ganti file di `data/synthetic/` dengan format kolom yang sama |
| B7 | Distribusi kebutuhan customer (acara, gaya, budget) = asumsi tim | Pemilik / DS | Ubah konstanta `P_*` di `ml/make_synthetic.py` |

## C. Bukan wewenang AE (hanya dicatat)

- Cek bentrok jadwal dan sewa per jam: FS.
- Pembersihan dan anonimisasi data form booking secara penuh: DS (Main Quest DS).
- Izin pemakaian data booking: pemilik.

## Siklus perubahan standar

```bash
# setelah ada data/keputusan baru
python -m ml.make_synthetic                 # kalau kategori atau distribusi berubah
python -m ml.import_owner_labels <file>     # kalau label/harga pemilik masuk
python -m ml.train --labels gabungan        # latih ulang + tabel perbandingan baru
pytest -q                                   # pastikan API tetap benar
```
Model baru otomatis mendapat versi baru (`model_version`). Tabel di README diperbarui dari `models/perbandingan_model.md`.
Perubahan kontrak API: naikkan versi di `docs/kontrak_api.md` dan kabari FS sebelum deploy.
