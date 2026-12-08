# Laporan impor data DS (customer_needs)

Sumber: `data/ds/customer_needs.csv` dari DS1 (Aryoda), notebook `02_synthetic_data_generation`, label dari aturan + noise. Kamus data: `data/ds/kamus_data.md`.

- Baris awal: 800
- Dibuang (`skenario_uji`, sesuai kamus data DS): 40
- Skenario dipakai: **760** (22 tanpa kamera cocok)
- Durasi > 3 hari dijadikan `3_hari`: 15
- Proporsi label positif: 32.3%

## Sebaran setelah dipetakan

- acara: wisuda 196, konten 134, sehari_hari 127, acara_sekolah 114, liburan 105, konser 84
- gaya: jernih 479, vintage 187, instan 94
- pengalaman: menengah 380, pemula 245, mahir 135
- durasi: 1_hari 510, 6_jam 151, 2_hari 75, 3_hari 24

## Pemetaan kolom DS → AE

| DS | AE | Aturan |
|---|---|---|
| camera_id `CAM-01`…`CAM-07` | `cam-m10`… | M10, X-A3, IXUS 125, IXUS 230, W810, Instax Evo, Coolpix |
| jenis_acara + tujuan_foto | acara | `panggung_jarak_jauh` → konser; travel → liburan; lainnya → sehari_hari |
| tujuan_foto | gaya | estetik_vintage → vintage; cetak_langsung → instan; lainnya → jernih |
| segmen | pengalaman | SMA → pemula; mahasiswa → menengah; kreator → mahir |
| paket + durasi_hari | durasi | 6jam → 6_jam; >3 hari → 3_hari |
| anggaran_per_hari | budget | × jumlah hari; gaya instan + 125.000 paket paper |
| prioritas_kualitas, butuh_video | – | disimpan (kolom `ds_*`), belum dipakai model karena belum ada di kontrak API |
