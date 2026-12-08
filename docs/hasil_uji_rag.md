# Hasil uji RAG

- Waktu uji: 2026-12-08 14:30
- Dokumen pengetahuan: 24 | Pertanyaan uji: 20 + 10 di luar konteks
- Backend utama saat ini: `faiss+gemini-embedding (gemini-embedding-001)`

## Ketepatan pencarian (retrieval)

| backend   |   hit@1 |   hit@3 |   relevan_lolos_ambang |   luar_konteks_ditolak |   skor_benar_min |   skor_luar_max |
|:----------|--------:|--------:|-----------------------:|-----------------------:|-----------------:|----------------:|
| tfidf     |    0.8  |       1 |                      1 |                    0.4 |            0.229 |           0.376 |
| gemini    |    0.85 |       1 |                      1 |                    0.1 |            0.707 |           0.641 |

`hit@1` = dokumen benar di urutan pertama · `hit@3` = dokumen benar ada di 3 teratas · `luar_konteks_ditolak` = pertanyaan di luar konteks yang skornya di bawah ambang (tidak dijawab dari dokumen).

## Ketepatan jawaban akhir (Gemini)

**20/20 jawaban memuat informasi kunci yang benar.**

| pertanyaan                                | jawaban                                                                                                                                                                              | memuat_kunci   |
|:------------------------------------------|:-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:---------------|
| berapa harga sewa ixus 230?               | Halo kak! Harga sewa Canon IXUS 230 HS itu Rp45.000 per 24 jam ya kak 📸                                                                                                             | ✅             |
| sewa m10 6 jam berapa kak                 | Bisa banget kak! Untuk sewa Canon EOS M10 selama 6 jam harganya Rp50.000 ya. Mau booking untuk tanggal berapa nih? 😊                                                                | ✅             |
| harga xa3 sehari berapa                   | Halo Kak! Harga sewa Fujifilm X-A3 Rp50.000 untuk 6 jam atau Rp90.000 untuk 1 hari (24 jam) ya Kak 😊                                                                                | ✅             |
| instax berapa sewanya                     | Sewa Fujifilm Instax Mini Evo Rp50.000 per hari kak. Ada juga paket bundling Instax Mini Evo plus paper isi 10 seharga Rp175.000 lho 😊                                              | ✅             |
| ada paket instax sama kertasnya?          | Ada dong kak! Tersedia paket bundling Instax Mini Evo + paper Instax isi 10 seharga Rp175.000 saja loh 📸                                                                            | ✅             |
| paper instax isi 10 harganya?             | Harganya Rp135.000 kak untuk isi 10 lembar 📸                                                                                                                                        | ✅             |
| kalau sewa 3 hari ada diskon?             | Belum ada diskon atau potongan untuk sewa beberapa hari kak, dihitung harga per hari dikali jumlah hari ya 😊                                                                        | ✅             |
| syarat sewanya apa aja                    | Syaratnya wajib serahkan KTP atau SIM sebagai jaminan ya kak. Kalau belum punya, bisa pakai KTP orang tua atau orang terdekat dengan melampirkan kartu pelajar atau KIA 😊           | ✅             |
| aku masih SMA belum punya KTP bisa sewa?  | Bisa banget kak! Kalau belum ada KTP, boleh pakai KTP orang tua atau orang terdekat sebagai jaminan, tapi tetap wajib lampirkan kartu pelajar atau KIA ya 😊                         | ✅             |
| kalau telat ngembaliin kena denda berapa? | Kena denda Rp10.000 setiap 2 jam keterlambatan dari jam yang sudah disepakati ya kak. Jadi usahakan balikin tepat waktu 🙏                                                           | ✅             |
| kalau kameranya rusak gimana              | Kalau ada kerusakan, Kakak bakal dikenakan denda sesuai dengan tingkat kerusakannya ya. Jadi dijaga baik-baik kameranya ya Kak 🙏                                                    | ✅             |
| cara pesennya gimana kak                  | Gampang banget kak! Kakak bisa pilih kamera dan tanggal lalu pesan lewat website ini, atau hubungi admin lewat WhatsApp dan DM Instagram @oldvibescam ya 😊                          | ✅             |
| m10 ada berapa unit                       | Ada 2 unit kak, dengan pilihan warna putih dan hitam 📸                                                                                                                              | ✅             |
| kamera apa aja yang disewain              | Kita nyewain mirrorless Canon EOS M10 dan Fujifilm X-A3, berbagai digicam seperti Canon IXUS, Nikon, dan Sony, serta kamera instan Fujifilm Instax Mini Evo ya kak 📸                | ✅             |
| bedanya digicam sama mirrorless apa       | Digicam itu ringan, gampang dipakai, dan warnanya khas jadul. Kalau mirrorless sensornya lebih besar jadi lebih tajam, bisa bokeh, dan lensanya bisa diganti kak! 📸                 | ✅             |
| kamera yang zoomnya paling jauh yang mana | Nikon Coolpix S6400 kak, zoom optiknya paling jauh yaitu 12x, jadi enak buat foto objek yang jauh 📸                                                                                 | ✅             |
| digicam bisa sewa 6 jam ga                | Belum bisa kak, digicam disewa per 24 jam ya dan belum ada paket 6 jam 😊                                                                                                            | ✅             |
| kamera yang bisa langsung cetak foto?     | Ada kak, Fujifilm Instax Mini Evo sewa Rp50.000 per hari yang bisa langsung cetak foto. Ada juga paket bundling sama paper isi 10 seharga Rp175.000 😊                               | ✅             |
| cetak polaroid satuan berapa              | Halo kak, jasa cetak polaroid Rp15.000 per lembar ya. Pasti dapat diskon kalau mencetak lebih dari 10 lembar 😊                                                                      | ✅             |
| tips biar baterai awet pas naik gunung    | Biar baterai awet, pastikan bawa yang penuh dan matikan kamera pas lagi tidak dipakai ya kak. Karena di gunung dingin bikin baterai cepat habis, coba simpan kamera di saku jaket 👍 | ✅             |

## Rincian per pertanyaan (tfidf)

| pertanyaan                                | benar   | top3          |   skor_top1 | hit1   | hit3   |
|:------------------------------------------|:--------|:--------------|------------:|:-------|:-------|
| berapa harga sewa ixus 230?               | K01     | K01, K16, K02 |       0.411 | ✅     | ✅     |
| sewa m10 6 jam berapa kak                 | K02     | K21, K02, K06 |       0.431 | ❌     | ✅     |
| harga xa3 sehari berapa                   | K02     | K02, K05, K03 |       0.362 | ✅     | ✅     |
| instax berapa sewanya                     | K03     | K03, K21, K20 |       0.472 | ✅     | ✅     |
| ada paket instax sama kertasnya?          | K03     | K03, K21, K20 |       0.488 | ✅     | ✅     |
| paper instax isi 10 harganya?             | K04     | K03, K04, K20 |       0.566 | ❌     | ✅     |
| kalau sewa 3 hari ada diskon?             | K05     | K05, K02, K04 |       0.467 | ✅     | ✅     |
| syarat sewanya apa aja                    | K06     | K06, K07, K21 |       0.491 | ✅     | ✅     |
| aku masih SMA belum punya KTP bisa sewa?  | K07     | K06, K07, K01 |       0.3   | ❌     | ✅     |
| kalau telat ngembaliin kena denda berapa? | K08     | K08, K09, K24 |       0.435 | ✅     | ✅     |
| kalau kameranya rusak gimana              | K09     | K09, K21, K12 |       0.331 | ✅     | ✅     |
| cara pesennya gimana kak                  | K10     | K10, K24, K21 |       0.229 | ✅     | ✅     |
| m10 ada berapa unit                       | K11     | K11, K14, K21 |       0.536 | ✅     | ✅     |
| kamera apa aja yang disewain              | K12     | K21, K12, K09 |       0.327 | ❌     | ✅     |
| bedanya digicam sama mirrorless apa       | K13     | K13, K21, K02 |       0.495 | ✅     | ✅     |
| kamera yang zoomnya paling jauh yang mana | K18     | K18, K19, K21 |       0.445 | ✅     | ✅     |
| digicam bisa sewa 6 jam ga                | K21     | K21, K01, K02 |       0.456 | ✅     | ✅     |
| kamera yang bisa langsung cetak foto?     | K20     | K20, K04, K23 |       0.46  | ✅     | ✅     |
| cetak polaroid satuan berapa              | K04     | K04, K20, K05 |       0.459 | ✅     | ✅     |
| tips biar baterai awet pas naik gunung    | K22     | K22, K23, K07 |       0.591 | ✅     | ✅     |

## Rincian per pertanyaan (gemini)

| pertanyaan                                | benar   | top3          |   skor_top1 | hit1   | hit3   |
|:------------------------------------------|:--------|:--------------|------------:|:-------|:-------|
| berapa harga sewa ixus 230?               | K01     | K01, K16, K12 |       0.806 | ✅     | ✅     |
| sewa m10 6 jam berapa kak                 | K02     | K21, K02, K05 |       0.758 | ❌     | ✅     |
| harga xa3 sehari berapa                   | K02     | K02, K21, K05 |       0.76  | ✅     | ✅     |
| instax berapa sewanya                     | K03     | K03, K04, K01 |       0.81  | ✅     | ✅     |
| ada paket instax sama kertasnya?          | K03     | K03, K04, K20 |       0.781 | ✅     | ✅     |
| paper instax isi 10 harganya?             | K04     | K04, K03, K20 |       0.804 | ✅     | ✅     |
| kalau sewa 3 hari ada diskon?             | K05     | K05, K21, K01 |       0.801 | ✅     | ✅     |
| syarat sewanya apa aja                    | K06     | K06, K05, K07 |       0.799 | ✅     | ✅     |
| aku masih SMA belum punya KTP bisa sewa?  | K07     | K07, K06, K05 |       0.776 | ✅     | ✅     |
| kalau telat ngembaliin kena denda berapa? | K08     | K08, K09, K05 |       0.817 | ✅     | ✅     |
| kalau kameranya rusak gimana              | K09     | K09, K13, K22 |       0.752 | ✅     | ✅     |
| cara pesennya gimana kak                  | K10     | K10, K24, K04 |       0.707 | ✅     | ✅     |
| m10 ada berapa unit                       | K11     | K11, K14, K02 |       0.746 | ✅     | ✅     |
| kamera apa aja yang disewain              | K12     | K02, K12, K01 |       0.745 | ❌     | ✅     |
| bedanya digicam sama mirrorless apa       | K13     | K13, K21, K02 |       0.801 | ✅     | ✅     |
| kamera yang zoomnya paling jauh yang mana | K18     | K18, K19, K16 |       0.738 | ✅     | ✅     |
| digicam bisa sewa 6 jam ga                | K21     | K01, K21, K19 |       0.811 | ❌     | ✅     |
| kamera yang bisa langsung cetak foto?     | K20     | K20, K04, K03 |       0.732 | ✅     | ✅     |
| cetak polaroid satuan berapa              | K04     | K04, K03, K20 |       0.799 | ✅     | ✅     |
| tips biar baterai awet pas naik gunung    | K22     | K22, K24, K13 |       0.823 | ✅     | ✅     |
