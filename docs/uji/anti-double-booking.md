# Hasil Uji — Anti Double Booking (LIK-02, Pertemuan 3)

- **Modul**: `addons/hotel`
- **Status implementasi**: ☑ **selesai (9 Desember 2026)** — pengecekan stok di model
  `hotel.reservation` (`_lock_for_booking` + `_check_availability`, dipanggil di `create` dan
  `write` tanggal/tipe/kamar) + unit test `test_anti_double_booking.py` (17 test, S1–S17).
  ☑ **diperluas (10 Desember 2026)** — penutupan kamar (closure, R31): model
  `hotel.room.closure`, dihitung di `_check_availability`, Detail Availability, dan dropdown
  kamar + unit test `test_room_closure.py` (4 test, S18–S20).
- **Keputusan desain yang dicatat**: (1) *Pending dianggap masih menahan stok* (hold aktif;
  kedaluwarsa hold = fase berikutnya) — sesuai S11; (2) bila tipe kamar **belum punya kamar fisik
  layak jual yang terdaftar**, cek stok dilewati (modul baru yang belum dikonfigurasi tidak
  memblokir semua reservasi).
- **Aturan yang diuji** (dari `docs/08-business-rules.md`, Kelompok 7):
  - **R29** — Stok per tipe kamar per malam: reservasi pemegang stok (Confirmed, Check-in,
    Check-out) tidak boleh melebihi kamar yang bisa dijual malam itu.
  - **R30** — Satu kamar fisik tidak boleh dipakai dua reservasi beririsan.
  - **R31** — Kamar Perbaikan/Diblokir tidak dihitung sebagai stok.
  - **R32** — Dibatalkan, No-show, dan Pending (hold kedaluwarsa) tidak memegang stok.
  - **R33** — Partisi tanggal; batas kritis "menempel" pakai `<` bukan `<=`.
  - **R34** — Aksi ubah dicek seperti buat baru; hanya malam baru yang dicek.
  - **R35** — Pengecekan di model dengan `SELECT … FOR UPDATE` (bukan di form/onchange).
  - **R36** — Varian LIK-01 ikut dicek terhadap stok.

## Data Uji (kecil dan sengaja)

- Tipe **STD**: 1 kamar fisik (S101) — paling mudah membuat bentrok.
- Tipe **DLX**: 2 kamar fisik (D101, D102), **D102 berstatus Perbaikan** → stok jual = 1.
- Satu tamu dummy (`res.partner`).
- Tanggal jauh di masa depan (Desember 2030) — tidak tersentuh aturan masa lalu.
- Reservasi pemegang stok acuan: **Confirmed STD 10–12 Des 2030** (malam 10 dan 11).

## Skenario Uji (Diketahui – Ketika – Maka)

### A. Partisi tanggal (R33) — acuan Confirmed STD 10–12 Des, stok 1

| # | Diketahui | Ketika | Maka |
|---|-----------|--------|------|
| S1 | STD punya 1 kamar; ada Confirmed 10–12 Des | Buat Confirmed STD **7–9 Des** (sepenuhnya sebelum) | **Diterima**; jumlah reservasi menjadi 2 |
| S2 | idem | Buat Confirmed STD **8–10 Des** (menempel di depan) | **Diterima** — check-out 10 pagi vs check-in 10 malam tidak bentrok (batas `<`) |
| S3 | idem | Buat Confirmed STD **9–11 Des** (beririsan di depan) | **Ditolak**: "Tipe kamar penuh pada 10 Des …"; jumlah reservasi tetap 1 |
| S4 | idem | Buat Confirmed STD **10–12 Des** (sama persis) | **Ditolak** dengan pesan yang sama |
| S5 | idem | Buat Confirmed STD **10–11 Des** (di dalam) | **Ditolak** |
| S6 | idem | Buat Confirmed STD **11–13 Des** (beririsan di belakang) | **Ditolak** — malam 11 bentrok |
| S7 | idem | Buat Confirmed STD **12–14 Des** (menempel di belakang) | **Diterima** — malam 12 tidak dimiliki reservasi lama (check-out 12 = tidak dihitung malam) |
| S8 | idem | Buat Confirmed STD **13–15 Des** (sepenuhnya sesudah) | **Diterima** |

### B. Status yang tidak memegang stok (R32)

| # | Diketahui | Ketika | Maka |
|---|-----------|--------|------|
| S9 | STD 1 kamar; ada Confirmed 10–12 Des | Reservasi lama **dibatalkan** (`action_cancel`), lalu buat Confirmed 10–12 Des | **Diterima** — Dibatalkan tidak memegang stok |
| S10 | idem | Reservasi lama **No-show** (`action_no_show`), lalu buat Confirmed 10–12 Des | **Diterima** |
| S11 | idem; reservasi baru **Pending** 10–12 Des | Buat reservasi Confirmed lain 10–12 Des sementara yang pertama masih Pending hold aktif | **Ditolak** — Pending dengan hold aktif masih menahan (aturan hold; hold kedaluwarsa melepas stok) |

### C. Kamar fisik (R30–R31)

| # | Diketahui | Ketika | Maka |
|---|-----------|--------|------|
| S12 | DLX 2 kamar (stok jual 1: D102 Perbaikan); ada Confirmed DLX 10–12 Des tanpa kamar | Buat Confirmed DLX 10–12 Des kedua | **Ditolak** — stok DLX hanya 1 karena D102 tidak dijual (R31) |
| S13 | DLX 2 kamar **dua-duanya layak jual**; Confirmed A 10–12 Des kamar **D101** | Confirmed B 10–12 Des → tetapkan **D101** juga | **Ditolak**: kamar fisik sama untuk dua reservasi beririsan (R30); tetapkan **D102** → diterima |

### D. Aksi ubah (R34)

| # | Diketahui | Ketika | Maka |
|---|-----------|--------|------|
| S14 | STD 1 kamar; Confirmed A 10–12 Des; Confirmed B 15–17 Des | **Perpanjang** A: check-out 12 → 16 Des | **Ditolak** — malam 15–16 menabrak B; hanya malam baru yang dicek, A tidak bentrok dengan dirinya sendiri |
| S15 | STD 1 kamar; Confirmed A 10–12 Des; ada Confirmed lain tipe DLX penuh 10–12 Des | **Ganti** tipe kamar A menjadi DLX | **Ditolak** — stok DLX penuh pada malam yang sama |

### E. Varian LIK-01 (R36 — varian A/B/C)

| # | Diketahui | Ketika | Maka |
|---|-----------|--------|------|
| S16 (A) | STD 2 kamar, keduanya kosong, stok cukup | Buat Confirmed **Sabtu–Minggu** (1 malam, malam Sabtu) | **Ditolak oleh varian A** (minimal 2 malam) — bukan oleh stok; pesan varian yang muncul |
| S17 (C) | STD 1 kamar; Confirmed A 10–17 Des (7 malam, dapat diskon C) | Buat Confirmed B 10–12 Des | **Ditolak oleh stok** — diskon 10% tidak mengubah pemakaian stok |

> Untuk setoran resmi LIK-02, pilih skenario varian sesuai varian yang Anda setorkan di LIK-01
> (kita menerapkan A, B, dan C — S16/S17 memakai A dan C; skenario B menyusul bila diperlukan).

### F. Penutupan kamar / closure (R31 — materi Pertemuan 3)

| # | Diketahui | Ketika | Maka |
|---|-----------|--------|------|
| S18 | SPT 2 kamar; P102 **ditutup** malam 10 Des (closure `hotel.room.closure`) | Buat Confirmed pertama 10–11 Des (lulus), lalu Confirmed kedua 10–11 Des | Kedua **ditolak** — stok jual malam 10 tinggal 1 (P102 ditutup); reservasi **11–12 Des** (menempel dengan penutupan) **diterima** |
| S19 | idem; P102 ditutup 8–9 Des | Buat Confirmed 10–12 Des | **Diterima** — penutupan sudah berakhir sebelum tanggal reservasi |
| S20 | P102 ditutup malam 9 saja (`date_to` = 9); P101 ditutup mulai malam 12 (`date_from` = 12) | Buat Confirmed 10–12 Des (malam 10–11 saja) | **Diterima** — batas penutupan: malam terakhir penutupan adalah `date_to`; malam `date_from` closure kedua (12) tidak ada pada reservasi (check-out 12 = bukan malam, R1) |

## Hasil Eksekusi (langkah 4)

| Tanggal | Cakupan | Hasil |
|---------|---------|-------|
| 9 Des 2026 (16:29) | Seluruh suite + 17 test anti-double-booking | **119 test lulus, 0 gagal** — `0 failed, 0 error(s) of 119 tests when loading database 'hotelpro-test'` |
| 10 Des 2026 (13:42) | Seluruh suite + 4 test baru closure (S18–S20 + Detail Availability), setelah perluasan R31 | **141 test lulus, 0 gagal** — `0 failed, 0 error(s) of 141 tests when loading database 'hotelpro-test'` |

Pemetaan test ↔ skenario: S1→`test_s1_sepenuhnya_sebelum_diterima` … S17→`test_s17_stok_ditolak_meski_ada_diskon_varian_c`
(satu test per skenario, nama langsung menyebut nomor skenario). S18–S20→`test_room_closure.py`
(`test_s18_kamar_ditutup_mengurangi_stok`, dst.) + 1 test tambahan
`test_detail_availability_mengurangi_penutupan` (konsistensi tampilan Detail Availability, bukan skenario LIK).

## Eksperimen Merusak Perbandingan (langkah 5)

Dua mutasi dilakukan satu per satu pada `_check_availability`, lalu suite dijalankan ulang:

| Mutasi | Perubahan | Test yang GAGAL | Arti |
|--------|-----------|-----------------|------|
| 1 | `('check_in', '<', night+1)` → `'<=` | `test_s2_menempel_di_depan_diterima`, `test_s13_kamar_fisik_sama_dilarang_kamar_lain_boleh` (2 error) | Batas **menempel di depan** terlindungi — tanpa test ini, tamu sah di tanggal check-out orang lain akan ditolak (kehilangan penjualan diam-diam) |
| 2 | `('check_out', '>', night)` → `'>=` | `test_s7_menempel_di_belakang_diterima`, `test_s13_kamar_fisik_sama_dilarang_kamar_lain_boleh` (2 error) | Batas **menempel di belakang** terlindungi |

Setelah kedua mutasi dikembalikan, suite kembali hijau: 119 lulus (16:30).
Kedua kasus batas "menempel" dari bacaan Pertemuan 3 terbukti punya penjaga.

## Temuan

**Jawaban wajib LIK-02 — "Kalau Claude menaruh pengecekan bentrok di form, apa risikonya?"**
Dua risiko besar: (1) *bypass total* — data bisa masuk lewat pintu lain (API untuk app Flutter,
impor CSV, skrip) tanpa melewati form, sehingga pengecekan tidak pernah dijalankan; (2) *race
condition* — form tidak bisa mengunci baris database (`SELECT … FOR UPDATE`), jadi dua permintaan
bersamaan untuk kamar terakhir sama-sama menghitung "sisa 1, lolos" lalu sama-sama menyimpan:
terjual 2 dari 1 kamar. Hanya server yang bisa mengunci database — itulah alasan pengecekan stok
wajib di model.

**Kesalahan yang ditemukan selama implementasi (beserta perbaikannya):**

1. **Bug presedensi operator** (ditemukan sebelum test dijalankan): kondisi `sync_fields |
   {'room_id'} & set(vals)` dievaluasi sebagai `sync_fields | ({'room_id'} & set(vals))` — selalu
   benar, cek stok jalan di *setiap* write. Diperbaiki dengan kurung: `(sync_fields | {'room_id'})
   & set(vals)`.
2. **Fixture bentrok kode demo** — kode tipe uji `DLX` bertabrakan dengan demo data; diganti
   `ADL`/`ASD` (pola yang sama dengan temuan 8 Des di `docs/uji/reservasi.md`).
3. **Ekspektasi test yang dikoreksi sebelum eksekusi** — S15 awalnya hanya mengganti
   `room_type_id`, sehingga penolakan akan datang dari constraint rate-plan-milik-tipe, bukan
   dari stok; test dikoreksi menulis `rate_plan_id` sekaligus agar yang diuji benar-benar jalur
   stok. S17: hitungan diskon dikoreksi (7×300.000 = 2.100.000 → diskon 210.000).

**Kasus yang paling diwaspadai (dan cara memastikannya)**: kasus batas "menempel" — karena
kesalahan `<` vs `<=` tidak menimbulkan error apa pun di produksi, hanya tamu yang hilang atau
kamar dobel. Dijamin dengan S2/S7 (lulus) + eksperimen mutasi di atas (gagal saat dibusulkan).

**Perluasan 10 Des (closure, R31)**: kasus yang diwaspadai berikutnya adalah batas penutupan —
penutupan `date_to` = 9 tidak boleh menyentuh reservasi check-in 10, dan penutupan `date_from` =
12 tidak boleh menyentuh reservasi check-out 12 (malam 12 tidak ada, R1). Dijamin dengan S20.
Penutupan hanya mengurangi stok; kamar yang ditutup juga disingkirkan dari dropdown kamar
(`_compute_available_room_ids`) supaya tidak bisa ditetapkan, dan Detail Availability mengurangi
sisa per malam (test tambahan) agar angka yang dilihat resepsionis konsisten dengan pengecekan
di backend.
