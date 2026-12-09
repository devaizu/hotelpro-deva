# Hasil Uji — Fitur Reservasi

- **Modul**: `addons/hotel`
- **Tanggal uji**: 8 Desember 2026 (fase 0–2, fitur copy) dan 9 Desember 2026 (varian A/B/C, rincian harga)
- **Penguji**: test otomatis Odoo (`--test-enable --test-tags=/hotel`) + verifikasi langsung di database `hotel` via `odoo shell`
- **Hasil akhir**: **93 test lulus, 0 gagal** (terakhir dijalankan 9 Des 2026 14:16)
- **Perintah**: `docker compose run --rm odoo odoo -d hotelpro-test -i hotel --test-enable --test-tags=/hotel --stop-after-init`

> Catatan kejujuran: seluruh skenario di bawah **lulus melalui test otomatis** (assertion di level
> model — pintu masuk yang sama dengan form maupun API). Verifikasi klik-tangan di UI per skenario
> belum dilakukan; kolom "Bukti" menunjuk test yang membuktikan perilaku yang sama.

## Skenario Uji — U1 s/d U14

| # | Skenario | Hasil yang diharapkan | Hasil aktual | Bukti (test) | Tanggal | Status |
|---|----------|----------------------|--------------|--------------|---------|--------|
| U1 | Akhir pekan 2 malam | 2 baris malam @ Rp720.000, total Rp1.440.000 | Sesuai: 2 malam @720.000, total 1.440.000 | `test_dua_malam_akhir_pekan_1440000` | 8 Des 2026 | ☑ Lulus |
| U2 | Override mengalahkan musim | Malam 1 Rp600.000, malam 2 Rp1.200.000 (override), total Rp1.800.000 | Sesuai | `test_override_1800000`, `test_override_mengalahkan_musim` | 8 Des 2026 | ☑ Lulus |
| U3 | Check-in dari Pending ditolak | Ditolak, pesan Bahasa Indonesia | Sesuai: "Check-in hanya boleh dilakukan pada reservasi berstatus Confirmed. Status saat ini: Pending." | `test_check_in_dari_pending_ditolak` | 8 Des 2026 | ☑ Lulus |
| U4 | Check-in tanpa kamar ditolak | Ditolak: "Kamar fisik wajib ditetapkan sebelum check-in." | Sesuai | `test_check_in_tanpa_kamar_ditolak` | 8 Des 2026 | ☑ Lulus |
| U5 | Kamar beda tipe ditolak | Ditolak oleh constraint | Sesuai | `test_kamar_bukan_milik_tipe_ditolak` | 8 Des 2026 | ☑ Lulus |
| U6 | Melebihi kapasitas maksimal ditolak | Ditolak: kapasitas maksimal | Sesuai: 5 tamu di tipe max 4 ditolak; 4 tamu lolos | `test_lebihi_kapasitas_maksimal_ditolak`, `test_penuhi_kapasitas_maksimal_lolos` | 8 Des 2026 | ☑ Lulus |
| U7 | Tamu di atas base dikenakan tambahan | Lolos; + Rp150.000 per malam | Sesuai: total = 2×720.000 + 2×150.000 = 1.740.000 | `test_tamu_tambahan_dewasa` | 8 Des 2026 | ☑ Lulus* |
| U8 | Ubah musim tidak mengubah tarif lama | Tarif baris malam lama tetap | Sesuai: musim diubah +20%→+50%, malam lama tetap 720.000 | `test_tarif_malam_tidak_berubah_saat_musim_diubah` | 8 Des 2026 | ☑ Lulus |
| U9 | Ganti rate plan menghitung ulang | Semua baris malam dihitung ulang | Sesuai: rate plan tanpa musim → malam jadi tarif dasar baru | `test_ganti_rate_plan_hitung_ulang_semua_malam` | 8 Des 2026 | ☑ Lulus |
| U10 | Ubah tanggal setelah Check-out ditolak | Ditolak: "malamnya sudah ditagihkan" | Sesuai | `test_ubah_tanggal_setelah_check_out_ditolak`, `test_ubah_rate_plan_setelah_check_out_ditolak` | 8 Des 2026 | ☑ Lulus |
| U11 | Perpindahan status tak sah ditolak | Ditolak dengan pesan Bahasa Indonesia | Sesuai: semua transisi tak sah ditolak `_assert_state`, termasuk lewat API | `test_check_out_dari_pending_ditolak`, `test_check_out_dua_kali_ditolak`, `test_konfirmasi_setelah_batal_ditolak`, `test_konfirmasi_setelah_no_show_ditolak`, `test_batal_setelah_check_in_ditolak` | 8 Des 2026 | ☑ Lulus |
| U12 | Hapus reservasi ditolak | Ditolak: gunakan Batal/No-show | Sesuai: `unlink` selalu menolak | `test_reservasi_tidak_boleh_dihapus` | 8 Des 2026 | ☑ Lulus |
| U13 | Dua rate plan default ditolak | Ditolak oleh constraint | Sesuai; setelah default lama dimatikan, default baru lolos | `test_hanya_satu_default_per_tipe`, `test_matikan_default_lalu_buat_default_baru` | 8 Des 2026 | ☑ Lulus |
| U14 | Kamar Perbaikan tidak dijual | Ditolak | Sesuai | `test_kamar_perbaikan_ditolak` | 8 Des 2026 | ☑ Lulus |

\* Lulus di level test dengan data tipe kamar uji yang tarifnya terisi. **Di database `hotel`
produksi, biaya tamu tambahan keempat tipe kamar masih Rp0** — sebelum demo manual, isi
`Biaya Tamu Tambahan (Dewasa/Anak)` di Master Data → Tipe Kamar agar U7 tampak.

## Varian LIK-01 (A, B, C diterapkan; untuk setoran resmi pilih satu)

| Varian | Skenario | Hasil yang diharapkan | Hasil aktual | Bukti | Tanggal | Status |
|--------|----------|----------------------|--------------|-------|---------|--------|
| A | Reservasi Sabtu–Minggu (1 malam) | Ditolak: "wajib minimal menginap 2 malam" | **Ditolak** — dibuktikan juga langsung di database `hotel` via `odoo shell` (bukan hanya test) | `test_sabtu_satu_malam_ditolak` + shell 9 Des | 9 Des 2026 | ☑ Lulus |
| A | Reservasi Jumat–Minggu (2 malam) | Lolos | **Lolos** (test + shell: RES/2026/0021) | `test_jumat_minggu_dua_malam_lolos`, `test_sabtu_senin_dua_malam_lolos`, `test_kamis_jumat_satu_malam_lolos` | 9 Des 2026 | ☑ Lulus |
| A | Sabtu→Senin dipendekkan jadi 1 malam saat edit | Ditolak saat edit | Sesuai | `test_ubah_tanggal_menjadi_sabtu_satu_malam_ditolak` | 9 Des 2026 | ☑ Lulus |
| B | 2 dewasa + 2 anak di bawah 6 tahun | Tanpa biaya tambahan (gratis) | Sesuai: total = tarif kamar saja (1.440.000) | `test_anak_bawah_6_gratis` | 9 Des 2026 | ☑ Lulus |
| B | 2 dewasa + 1 anak 8 tahun | + Rp75.000 per malam | Sesuai: 1.440.000 + 2×75.000 = 1.590.000 | `test_anak_6_12_kena_biaya_anak`, `test_campuran_umur_anak` | 9 Des 2026 | ☑ Lulus |
| B | `below_6` > total anak / negatif | Ditolak | Sesuai | `test_below_6_lebih_dari_total_anak_ditolak`, `test_below_6_negatif_ditolak` | 9 Des 2026 | ☑ Lulus |
| C | Menginap 7 malam | Diskon 10% tarif kamar | Sesuai: subtotal 4.440.000, diskon 444.000, grand total 3.996.000 | `test_tujuh_malam_dapat_diskon_sepuluh_persen` | 9 Des 2026 | ☑ Lulus |
| C | 7 malam + tamu tambahan | Diskon hanya tarif kamar; tambahan penuh | Sesuai: tambahan 1.050.000 tak didiskon, total 5.046.000 | `test_diskon_tidak_mengenai_biaya_tamu_tambahan` | 9 Des 2026 | ☑ Lulus |
| C | Interaksi A+B+C | Konsisten | Sesuai: 7 malam ber-Sabtu lolos A otomatis + dapat diskon C; anak <6 tak mengganggu diskon | `test_interaksi_varian_a_dan_c`, `test_interaksi_varian_b_dan_c` | 9 Des 2026 | ☑ Lulus |

Rincian harga bertingkat (Subtotal → Diskon % → Biaya Tambahan → Grand Total) lulus 5 test
`test_reservation_breakdown.py`, termasuk identitas `grand total = subtotal − diskon + tambahan`
(9 Des 2026).

## Riwayat Eksekusi Test Otomatis

| Tanggal | Cakupan | Hasil |
|---------|---------|-------|
| 8 Des 2026 (15:35) | Fase 0–2: master kamar & tarif | 17 test lulus |
| 8 Des 2026 (15:40) | + Fase 3: reservasi & baris malam | 37 test lulus |
| 8 Des 2026 (15:43) | + Fase 4: siklus status | 52 test lulus |
| 8 Des 2026 (15:45) | + Fase 5: hak akses non-admin | 65 test lulus |
| 8 Des 2026 (16:14) | + Fase 6 demo & fitur copy rate plan | 71 test lulus |
| 9 Des 2026 (12:30) | + Varian A | 76 test lulus |
| 9 Des 2026 (12:31) | + Varian B | 83 test lulus |
| 9 Des 2026 (12:32) | + Varian C | 88 test lulus |
| 9 Des 2026 (14:16) | + Rincian harga bertingkat | **93 test lulus** |

## Temuan — Kesalahan yang Ditemukan Selama Pengerjaan

Kesalahan yang terdeteksi oleh test dan diperbaiki (LIK-01 meminta satu; semua tercatat):

1. **View kalender memakai atribut salah** — `date_end` ditolak validator Odoo 18; yang benar
   `date_stop`. Error RELAXNG terverifikasi di log, lalu diperbaiki (8 Des).
2. **Ekspektasi test yang salah (model benar, test dikoreksi)** —
   (a) `test_override_mengalahkan_musim`: rentang tanggal terbalik (check-in 25 Des > check-out
   13 Des); (b) `test_ganti_rate_plan`: mengharapkan musim ikut pindah, padahal musim menempel di
   rate plan; (c) Varian C: salah hitung kalender — rentang 7 malam menyentuh **dua** malam akhir
   pekan (Jumat 11 + Sabtu 12), Σ tarif 4.440.000 bukan 4.320.000 (9 Des).
3. **Eval XML demo** — `datetime.date.today()` tidak ada di konteks evaluasi Odoo; diganti
   `DateTime.today() + timedelta(...)` (8 Des).
4. **User test tanpa grup internal** — user uji hak akses gagal membaca `res.company`/`res.currency`;
   diperbaiki dengan menambahkan `base.group_user` seperti user nyata (8 Des).
5. **Fixture test bentrok demo data** — kode `DLX`/`SUP` dan kamar `101`/`201` duplikat setelah
   demo aktif; semua kode uji dijadikan unik (8 Des).

Catatan lain:

- Database `hotel` produksi: tarif dasar & biaya tambahan tipe kamar masih Rp0 dan belum semua
  tipe punya rate plan default — demo manual perlu setting ini dulu.
- Verifikasi klik-tangan di UI per skenario belum dilakukan (semua bukti dari test otomatis
  level model + shell); dilakukan sebelum rekam video.

## Kriteria Selesai Keseluruhan

- ☑ Semua skenario U1–U14 lulus (test otomatis, 8–9 Des 2026)
- ☑ Skenario varian A/B/C lulus (test otomatis + shell, 9 Des 2026)
- ☑ Video demo direkam (maks. 3 menit: 1 kasus lolos + 1 ditolak) — diupload pada
  https://jagoflutter.com/academy/kelas/883/lik/2 (9 Desember 2026)
