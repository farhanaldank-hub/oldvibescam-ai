# Kontrak API – Layanan AI Oldvibescam (rekomendasi kamera + asisten chat)

**Versi 1.0** · Tim A26-CS224 · 7 Desember 2026 · **Usulan, menunggu persetujuan tim FS**

## 1. Ringkasan

Dokumen ini adalah **usulan kesepakatan** antara tim AE dan tim FS tentang cara website Oldvibescam memakai layanan AI. Setelah tim FS menyetujuinya, kedua pihak bisa bekerja terpisah tanpa saling menunggu.

| Item | Keterangan |
|---|---|
| Layanan | API AI Oldvibescam: rekomendasi kamera + asisten chat |
| Versi kontrak | **v1.0** (versi pertama yang dibagikan ke tim) |
| Status | **Usulan, menunggu persetujuan tim FS** (lihat bagian 11) |
| Base URL | `https://oldvibescam-ai.vercel.app` |
| Dokumentasi interaktif | `https://oldvibescam-ai.vercel.app/docs` (Swagger, bisa langsung dicoba) |
| Spesifikasi OpenAPI | `https://oldvibescam-ai.vercel.app/openapi.json` (bisa diimpor ke Postman) |
| Penanggung jawab | Farhan Aldan Khairian (AE) |

Layanan ini menyediakan **dua fitur** yang bisa dipakai bersamaan:

| Fitur | Endpoint utama | Status | Tampilan yang disiapkan FS |
|---|---|---|---|
| **A. Rekomendasi lewat form** | `POST /api/v1/recommend` | **Aktif** | Form isian (acara, gaya, durasi, budget, tanggal) + kartu hasil rekomendasi |
| **B. Asisten chat** | `POST /api/v1/chat` | **Aktif** | Kotak chat: gelembung pesan, tombol balasan cepat, kartu rekomendasi di dalam chat |

Di balik keduanya ada dua model buatan tim (**Random Forest** untuk menilai kecocokan kamera dan **model intent** untuk memahami maksud pesan), sistem **RAG** yang menjawab dari pengetahuan toko, dan **Gemini** untuk merangkai kalimat.

## 2. Alur integrasi

### 2.1  Fitur A: rekomendasi lewat form

1. **Halaman dibuka** → `GET /health` untuk membangunkan server, tampilkan status *memuat*.
2. **Customer mengisi form** (atau mengetik satu kalimat → `POST /api/v1/parse-need` untuk mengisi form otomatis).
3. **Customer memilih tanggal** → FS mengecek kamera yang kosong, lalu menyusun `available_ids`.
4. **Minta rekomendasi** → `POST /api/v1/recommend` → tampilkan 1–3 kartu kamera + `alasan` (+ `pesan` bila ada).
5. **Customer memilih kamera** → lanjut ke form booking FS dengan `camera_id`.

### 2.2  Fitur B: asisten chat

1. Customer mengetik pesan → `POST /api/v1/chat` dengan `pesan`, `riwayat` (maks. 10 giliran terakhir), dan `konteks` **dari respons sebelumnya** (kosongkan untuk pesan pertama).
2. Tampilkan `balasan` sebagai gelembung chat dan `saran_balasan` sebagai tombol balasan cepat.
3. Jika `rekomendasi` berisi kamera, tampilkan sebagai kartu dengan tombol *Sewa kamera ini*.
4. Jalankan `aksi` sesuai tabel di bagian 6.5 (misalnya buka kalender saat `pilih_tanggal`).
5. **Simpan isian konteks dari respons**, lalu kirim lagi bersama pesan berikutnya. Server tidak menyimpan percakapan.

> Kunci API Gemini hanya tersimpan di server layanan ini. Website **tidak pernah** memegang kunci apa pun.

## 3. Ketentuan umum

| Aspek | Ketentuan |
|---|---|
| Format | JSON, UTF-8. Header `Content-Type: application/json` untuk semua `POST`. |
| Mata uang | Rupiah, bilangan bulat tanpa titik (contoh `75000`). |
| Autentikasi | Opsional: header `X-API-Key`. Saat ini **tidak diwajibkan**. Jika nanti diaktifkan, kuncinya dibagikan lewat jalur pribadi dan dipakai **hanya dari backend FS**. |
| CORS | Sementara terbuka untuk semua domain. Akan dibatasi ke domain website FS setelah dikirimkan. |
| Timeout | Sarankan **30 detik** di sisi website. Respons normal 0,5–3 detik. |
| Cold start | Server bisa "tidur" saat lama tidak dipakai; permintaan pertama bisa beberapa detik lebih lama. |
| Kegagalan Gemini | Tidak pernah menjadi error. Jawaban otomatis memakai template (`sumber_jawaban` / `sumber_penjelasan` = `template`). |
| Privasi | Jangan kirim data pribadi customer (nama, nomor HP, foto KTP) di `pesan` atau `text`, karena teks diteruskan ke Gemini. |
| Versi | Perubahan yang merusak = versi mayor baru dan dikabarkan dulu. Tambahan field = versi minor, aman diabaikan. |

## 4. Daftar endpoint

| Method | Path | Fitur | Fungsi |
|---|---|---|---|
| GET | `/health` | Sistem | Cek layanan hidup, semua model termuat, dan Gemini aktif |
| GET | `/api/v1/cameras` | A | Daftar kamera + pilihan isian untuk dropdown |
| POST | `/api/v1/recommend` | A | 1–3 rekomendasi kamera + alasan |
| POST | `/api/v1/parse-need` | A | Kalimat bebas → isian form |
| POST | `/api/v1/chat` | B | Satu giliran percakapan asisten chat |
| POST | `/api/v1/predict-intent` | B | Menebak maksud pesan (6 intent) |
| GET | `/docs` | Sistem | Dokumentasi interaktif (alamat `/` diarahkan ke sini) |

## 5. Nilai yang diizinkan

| Field | Nilai | Arti |
|---|---|---|
| `acara` | `wisuda` · `acara_sekolah` · `konser` · `liburan` · `konten` · `sehari_hari` | Untuk apa kamera dipakai |
| `gaya` | `vintage` · `jernih` · `instan` | vintage = nuansa digicam/Y2K; jernih = tajam dan detail; instan = langsung cetak |
| `pengalaman` | `pemula` · `menengah` · `mahir` | Kemampuan memakai kamera |
| `durasi` | `6_jam` · `1_hari` · `2_hari` · `3_hari` | Lebih dari 3 hari dikirim sebagai `3_hari` |
| `budget` | 10.000 – 5.000.000 | Total anggaran untuk seluruh durasi |
| `intent` | `sapaan` · `tanya_info` · `minta_rekomendasi` · `cek_jadwal` · `keluhan` · `di_luar_konteks` | Maksud pesan chat |

**Daftar kamera dan harga** sesuai pricelist Oldvibescam:

| camera_id | Kamera | Tipe | 6 jam | 1 hari |
|---|---|---|---|---|
| `cam-m10` | Canon EOS M10 (2 unit: putih, hitam) | mirrorless | Rp50.000 | Rp90.000 |
| `cam-xa3` | Fujifilm X-A3 | mirrorless | Rp50.000 | Rp90.000 |
| `cam-ixus230` | Canon IXUS 230 HS | digicam | Rp45.000* | Rp45.000 |
| `cam-ixus125` | Canon IXUS 125 HS | digicam | Rp45.000* | Rp45.000 |
| `cam-coolpix` | Nikon Coolpix S6400 | digicam | Rp45.000* | Rp45.000 |
| `cam-w810` | Sony Cyber-shot DSC-W810 | digicam | Rp40.000* | Rp40.000 |
| `cam-instaxevo` | Fujifilm Instax Mini Evo | instan | Rp50.000* | Rp50.000 |

Catatan tanda *: Digicam dan Instax hanya punya tarif 24 jam, jadi sewa 6 jam dihitung tarif penuh. Untuk gaya `instan`, harga Instax sudah termasuk paket paper isi 10 (bundling Rp175.000).

> Tabel kamera di database FS perlu kolom **ml_camera_id** berisi nilai di atas. Kalau ada kamera baru, kabari AE agar model diperbarui.

## 6. Detail endpoint

### 6.1  GET /health

```json
{
  "status": "ok",
  "model_loaded": true,
  "model_version": "rf-rekayasa-dsae-20261208",
  "intent_model_version": "intent-b-20261207",
  "rag_backend": "faiss+gemini-embedding (gemini-embedding-001)",
  "llm_provider": "gemini",
  "llm_configured": true,
  "prompt_version": "2026-12-07.v4"
}
```

`status` bernilai `degraded` jika salah satu model gagal dimuat. Panggil endpoint ini sebelum demo dan saat halaman dibuka.

### 6.2  GET /api/v1/cameras

Daftar kamera beserta harga, ditambah semua pilihan isian. Berguna untuk mengisi dropdown.

```json
{
  "kamera": [
    { "camera_id": "cam-m10", "nama": "Canon EOS M10", "tipe": "mirrorless",
      "harga_6jam": 50000, "harga_1hari": 90000 },
    ...
  ],
  "pilihan": {
    "acara": ["wisuda", "acara_sekolah", "konser", "liburan", "konten", "sehari_hari"],
    "gaya": ["vintage", "jernih", "instan"],
    "pengalaman": ["pemula", "menengah", "mahir"],
    "durasi": ["6_jam", "1_hari", "2_hari", "3_hari"]
  }
}
```

### 6.3  POST /api/v1/recommend  (fitur A)

| Field request | Wajib | Aturan |
|---|---|---|
| `kebutuhan.acara` · `gaya` · `pengalaman` · `durasi` | Ya | Lihat bagian 5 |
| `kebutuhan.budget` | Ya | 10.000 – 5.000.000, total untuk seluruh durasi |
| `available_ids` | Tidak | `camera_id` yang kosong di tanggal pilihan (maks. 50). `null` = semua dianggap tersedia. `[]` = tidak ada yang tersedia. |
| `top_k` | Tidak | 1–3, bawaan 3 |
| `with_explanation` | Tidak | Bawaan `true`. Isi `false` jika hanya butuh urutan (lebih cepat). |

**Contoh request**

```json
{
  "kebutuhan": { "acara": "wisuda", "gaya": "vintage", "pengalaman": "pemula",
                 "durasi": "1_hari", "budget": 75000 },
  "available_ids": ["cam-ixus230", "cam-ixus125", "cam-w810", "cam-xa3"],
  "top_k": 3
}
```

**Contoh response** (skor dari model versi saat ini; kalimat `alasan` ditulis Gemini, jadi bisa sedikit berbeda tiap panggilan)

```json
{
  "rekomendasi": [
    { "camera_id": "cam-ixus230", "nama": "Canon IXUS 230 HS", "skor": 0.896,
      "harga": 45000, "dalam_budget": true,
      "alasan": "Buat wisuda gaya vintage, Canon IXUS 230 HS ramah pemula dan harganya Rp45.000 pas di budget kakak." },
    { "camera_id": "cam-w810", "nama": "Sony Cyber-shot DSC-W810", "skor": 0.885,
      "harga": 40000, "dalam_budget": true,
      "alasan": "Sony W810 kasih vibes vintage buat wisuda, gampang dipakai pemula, harganya Rp40.000 jadi aman banget." },
    { "camera_id": "cam-ixus125", "nama": "Canon IXUS 125 HS", "skor": 0.815,
      "harga": 45000, "dalam_budget": true,
      "alasan": "Canon IXUS 125 HS cocok buat foto wisuda ala Y2K, ramah pemula, dan Rp45.000 masih masuk budget." }
  ],
  "pesan": null,
  "sumber_penjelasan": "llm",
  "model_version": "rf-rekayasa-dsae-20261208"
}
```

| Field response | Arti |
|---|---|
| `skor` | Nilai kecocokan dari model, 0–1 |
| `harga` | Harga untuk durasi yang diminta (sudah termasuk paket paper untuk gaya `instan`) |
| `dalam_budget` | `true` jika harga ≤ budget. Kamera yang masuk budget selalu didahulukan. |
| `alasan` | Kalimat untuk customer; `null` jika `with_explanation` = `false` |
| `pesan` | Pesan tambahan untuk ditampilkan, misalnya tidak ada kamera yang masuk budget, atau `available_ids` kosong |
| `sumber_penjelasan` | `llm` (Gemini) · `template` (cadangan otomatis) · `none` |

### 6.4  POST /api/v1/parse-need  (fitur A, opsional)

Mengubah satu kalimat customer menjadi isian form. Field yang tidak disebut bernilai `null` dan dicantumkan di `field_kosong`.

```json
Request : { "text": "buat wisuda, aku pemula, budget 100rb sehari, mau hasil kayak foto jadul" }

Response: {
  "kebutuhan": { "acara": "wisuda", "gaya": "vintage", "pengalaman": "pemula",
                 "durasi": "1_hari", "budget": 100000 },
  "field_kosong": [],
  "sumber": "llm",
  "di_luar_konteks": false,
  "pesan": null
}
```

Jika `di_luar_konteks` = `true`, tampilkan `pesan` dan jangan lanjut ke `/recommend`.

### 6.5  POST /api/v1/chat  (fitur B)

Satu giliran percakapan. Asisten menebak maksud pesan dengan model intent, lalu menjawab sesuai jalurnya: sapaan, info toko (RAG), rekomendasi (bertanya balik bila data kurang), jadwal, keluhan, atau penolakan sopan.

| Field request | Wajib | Aturan |
|---|---|---|
| `pesan` | Ya | 1–500 karakter. Bisa teks ketikan customer atau teks tombol `saran_balasan` yang diklik. |
| `riwayat` | Tidak | Maks. 10 giliran terakhir: `[{"peran": "customer" \| "asisten", "teks": "..."}]` |
| `konteks` | Tidak | Salin **apa adanya** dari respons sebelumnya. Kosongkan (`null`) untuk percakapan baru. |
| `available_ids` | Tidak | Isi setelah customer memilih tanggal (sama seperti fitur A). |

| Field response | Arti |
|---|---|
| `balasan` | Teks gelembung chat dari asisten (boleh berisi baris baru `\n`) |
| `intent`, `confidence` | Maksud pesan menurut model intent, dan keyakinannya (0–1) |
| `aksi` | Apa yang perlu dilakukan website (tabel di bawah) |
| `saran_balasan` | Daftar teks tombol balasan cepat. Saat diklik, kirim teksnya sebagai `pesan`. |
| `rekomendasi` | Kartu kamera (bentuk sama dengan fitur A); kosong jika bukan giliran rekomendasi |
| `referensi` | ID dokumen pengetahuan toko yang dipakai menjawab (untuk riwayat/debug) |
| `konteks` | Status percakapan untuk dikirim lagi di pesan berikutnya |
| `di_luar_konteks` | `true` jika pertanyaan di luar urusan sewa kamera dan sudah ditolak sopan |
| `sumber_jawaban` | `llm` jika Gemini ikut menjawab, `template` jika memakai cadangan |

**Arti setiap nilai aksi**

| aksi | Kapan | Yang dilakukan website |
|---|---|---|
| `none` | Sapaan, info toko, penolakan | Cukup tampilkan `balasan` + `saran_balasan` |
| `minta_info` | Asisten bertanya balik (acara, gaya, durasi, atau budget) | Tampilkan `saran_balasan` sebagai tombol pilihan |
| `tampilkan_rekomendasi` | Kebutuhan sudah lengkap | Tampilkan kartu `rekomendasi` + tombol *Sewa kamera ini* |
| `pilih_tanggal` | Customer menanyakan jadwal / tidak ada kamera kosong | Buka kalender; setelah dipilih, kirim pesan lagi dengan `available_ids` |
| `teruskan_ke_admin` | Keluhan, atau info yang tidak ada di pengetahuan toko | Tampilkan tombol ke WhatsApp admin (dan simpan keluhan bila ada fiturnya) |

**Contoh giliran pertama** (`konteks` kosong):

```json
Request : { "pesan": "kak mau sewa kamera buat wisuda kakakku, budget 75rb", "riwayat": [], "konteks": null }

Response: {
  "balasan": "Siap kak, aku catat: wisuda · budget Rp75.000. Kakak pengen hasil fotonya kayak gimana? Vintage/Y2K ala digicam, jernih dan tajam, atau langsung cetak (instan)?",
  "intent": "minta_rekomendasi",
  "confidence": 0.994,
  "aksi": "minta_info",
  "saran_balasan": ["Vintage / Y2K", "Jernih & tajam", "Langsung cetak"],
  "rekomendasi": [],
  "referensi": [],
  "konteks": {
    "kebutuhan": { "acara": "wisuda", "gaya": null, "pengalaman": null, "durasi": null, "budget": 75000 },
    "menunggu": "gaya"
  },
  "di_luar_konteks": false,
  "sumber_jawaban": "llm",
  "model_version": "rf-rekayasa-dsae-20261208+intent-b-20261207"
}
```

**Contoh giliran akhir** (customer sudah menjawab gaya dan durasi; website mengirim `konteks` terakhir + `available_ids`):

```json
Response: {
  "balasan": "Ini kamera yang paling cocok buat wisuda · gaya vintage/Y2K · 1 hari · budget Rp75.000 📸\n\n1. Canon IXUS 230 HS – Rp45.000\n2. Sony Cyber-shot DSC-W810 – Rp40.000\n3. Canon IXUS 125 HS – Rp45.000",
  "intent": "minta_rekomendasi",
  "aksi": "tampilkan_rekomendasi",
  "saran_balasan": ["Cek jadwal", "Ubah budget", "Syarat sewa"],
  "rekomendasi": [
    { "camera_id": "cam-ixus230", "nama": "Canon IXUS 230 HS", "skor": 0.889, "harga": 45000,
      "dalam_budget": true, "alasan": "..." },
    ...
  ],
  "konteks": {
    "kebutuhan": { "acara": "wisuda", "gaya": "vintage", "pengalaman": null, "durasi": "1_hari", "budget": 75000 },
    "menunggu": null
  },
  ...
}
```

> Website **tidak perlu** memahami isi **konteks**. Cukup simpan dari respons terakhir dan kirim lagi. Untuk memulai percakapan baru, kirim **konteks: null**.

### 6.6  POST /api/v1/predict-intent  (fitur B, opsional)

Hanya menebak maksud pesan, tanpa membalas. Berguna untuk analitik atau pengujian.

```json
Request : { "text": "ada paket instax sama paper?" }

Response: {
  "intent": "tanya_info",
  "confidence": 0.955,
  "semua": { "tanya_info": 0.955, "keluhan": 0.012, "cek_jadwal": 0.01,
             "minta_rekomendasi": 0.01, "di_luar_konteks": 0.009, "sapaan": 0.003 },
  "model_version": "intent-b-20261207"
}
```

## 7. Format error

Semua error memakai bentuk yang sama, sehingga website cukup membaca `error.code` dan `error.message`.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Input tidak valid.",
    "detail": [
      { "field": "kebutuhan.budget", "message": "Input should be greater than or equal to 10000" }
    ]
  }
}
```

| HTTP | code | Kapan terjadi | Yang dilakukan website |
|---|---|---|---|
| 422 | `VALIDATION_ERROR` | Field hilang, nilai di luar pilihan, budget di luar batas, pesan kosong/terlalu panjang | Tandai field yang salah sesuai `detail[].field` |
| 422 | `UNKNOWN_CAMERA_ID` | `available_ids` berisi id yang tidak dikenal | Periksa kolom `ml_camera_id` |
| 401 | `UNAUTHORIZED` | Kunci antar-server diaktifkan tetapi header `X-API-Key` tidak ada/salah | Periksa kunci di backend FS |
| 503 | `MODEL_NOT_READY` | Model gagal dimuat di server | Tampilkan "Coba lagi beberapa saat" + kabari AE |
| 500 | `INTERNAL_ERROR` | Error tak terduga | Tampilkan pesan umum + tombol Coba lagi |
| – | (tidak ada respons) | Koneksi putus atau melewati timeout | Tampilkan "Koneksi bermasalah" + Coba lagi |

## 8. Panduan cepat untuk tim FS

Contoh memanggil asisten chat dengan **Axios**, lengkap dengan penyimpanan `konteks` dan penanganan error:

```javascript
import axios from "axios";

const ai = axios.create({ baseURL: "https://oldvibescam-ai.vercel.app", timeout: 30000 });

let konteks = null;      // disimpan dari respons terakhir
let riwayat = [];        // maks. 10 giliran terakhir

export async function kirimPesan(pesan, availableIds = null) {
  try {
    const { data } = await ai.post("/api/v1/chat", {
      pesan, riwayat, konteks, available_ids: availableIds,
    });
    konteks = data.konteks;
    riwayat = [...riwayat, { peran: "customer", teks: pesan },
                           { peran: "asisten", teks: data.balasan }].slice(-10);
    return data;   // tampilkan balasan, saran_balasan, rekomendasi; jalankan aksi
  } catch (err) {
    throw new Error(err.response?.data?.error?.message
      ?? "Asisten belum bisa dihubungi. Coba lagi ya.");
  }
}

export function mulaiBaru() { konteks = null; riwayat = []; }
```

**Checklist integrasi fitur A (form)**

- [ ] Kolom `ml_camera_id` ada di tabel kamera dan terisi sesuai bagian 5
- [ ] `available_ids` dihitung dari jadwal, termasuk sewa 6 jam; M10 dimasukkan jika minimal 1 dari 2 unit kosong
- [ ] Status di layar: *memuat* → *berhasil* → *gagal + Coba lagi*
- [ ] `pesan` dari API ditampilkan apa adanya bila tidak `null`

**Checklist integrasi fitur B (chat)**

- [ ] Kotak chat dengan gelembung pesan customer dan asisten, plus indikator *sedang mengetik*
- [ ] `saran_balasan` tampil sebagai tombol; klik = kirim teks tombol sebagai `pesan`
- [ ] Kartu `rekomendasi` di dalam chat dengan tombol *Sewa kamera ini*
- [ ] `konteks` disimpan dan dikirim ulang; tombol *Mulai baru* mengosongkannya
- [ ] `aksi` dijalankan: kalender untuk `pilih_tanggal`, tombol WhatsApp admin untuk `teruskan_ke_admin`
- [ ] (Side Quest FS) Percakapan / hasil rekomendasi + `model_version` disimpan ke database sebagai riwayat

**Umum**

- [ ] `GET /health` dipanggil saat halaman dibuka
- [ ] Domain website dikirim ke AE untuk pengaturan CORS
- [ ] Disarankan: panggilan ke API ini lewat backend FS (Side Quest FS: frontend tidak memanggil layanan AI langsung)

## 9. Aturan yang dipakai layanan

| Aturan | Sumber |
|---|---|
| Harga sesuai pricelist; sewa beberapa hari = harga harian × jumlah hari, tanpa diskon | Pricelist + keputusan pemilik |
| Digicam dan Instax 6 jam dikenai tarif 24 jam; gaya `instan` = Instax + paket paper (Rp175.000) | Pricelist |
| Kamera yang masuk budget selalu didahulukan | Indikator Project Plan |
| Asisten bertanya balik sampai acara, gaya, durasi, dan budget terisi; pengalaman bawaan `menengah` bila tidak disebut | Desain AE |
| Jawaban info toko (harga, syarat, denda, cara sewa) **hanya** dari dokumen pengetahuan toko; jika tidak ada, diarahkan ke admin | Desain AE (RAG) |
| Keluhan tidak dijawab AI, tetapi diteruskan ke admin | Desain AE |
| Ketersediaan dan cek bentrok jadwal ditangani FS | Pembagian tugas tim |

## 10. Rencana pengembangan (belum aktif)

> **Belum aktif, jangan dipakai dulu.** Semuanya akan berupa tambahan, sehingga integrasi v1.0 tetap berjalan: field opsional **butuh_video** dan **tanggal_mulai/tanggal_selesai** (AE mengecek ketersediaan langsung ke Supabase); nilai acara **lainnya**; log rekomendasi ke Supabase untuk dashboard DS; asisten yang sama di **Telegram**.

## 11. Persetujuan

Kontrak ini berlaku setelah disetujui perwakilan tim FS. Persetujuan lewat pesan di grup juga sah; simpan tangkapan layarnya sebagai bukti.

| Peran | Nama | Tanggal | Keputusan |
|---|---|---|---|
| AE (pembuat) | Farhan Aldan Khairian | 7 Desember 2026 | Diajukan |
| FS (perwakilan) |  |  | Setuju / Perlu revisi |

Pertanyaan, permintaan perubahan, atau laporan error: hubungi **Farhan (AE)** dengan menyertakan request yang dikirim dan respons yang diterima.
