# Hasil Uji — Folio, Pajak "++" & Invoice (LIK-03, varian A: Harga Nett)

- **Modul**: `addons/hotel`
- **Tanggal uji**: 15 Desember 2026
- **Penguji**: test otomatis Odoo (`--test-enable --test-tags=/hotel`) + verifikasi langsung di instance (ringkasan reservasi, invoice, jurnal)
- **Hasil akhir**: **163 test lulus, 0 gagal, 0 error** (15 Des 2026) — naik dari 141 setelah `test_folio_invoice.py` terdaftar
- **Perintah**: `docker compose run --rm odoo odoo -d hotelpro-test -i hotel --test-enable --test-tags=/hotel --stop-after-init`
- **Cocok-cocokan jurnal & hitungan manual**: rincian lengkap di `docs/akuntansi/lik-03.md`

## Reservasi uji

Rate plan **"Nett Rp1.210.000"** (Deluxe, `is_net_price`, pajak versi "Termasuk
Harga"), menginap Senin 14 Des → Rabu 16 Des 2026 (2 malam), plus charge folio
laundry 1 × Rp50.000 dan minibar 2 × Rp25.000. Total uji: **Rp2.541.000**
(DPP 2.100.000 + service 210.000 + PBJT 231.000 — pungutan pajak 21%, bukan 20%).

## Skenario Uji — U15 s/d U20

| # | Skenario | Hasil yang diharapkan | Hasil aktual | Bukti (test) | Status |
|---|----------|----------------------|--------------|--------------|--------|
| U15 | Minibar Rp25.000 ke reservasi Check-in → Buat Invoice | Invoice berisi malam + charge; pajak "++" (service lalu PBJT) dari `account.tax` | Sesuai: subtotal + service 10% + PBJT 10% di atas (subtotal + service) | `test_invoice_out_dengan_total_benar`, `test_jurnal_seimbang`, `test_pajak_folio_dari_produk` | ☑ Lulus |
| U16 | Charge susulan → Buat Invoice lagi | Invoice kedua hanya charge baru — tidak tertagih dua kali | Sesuai: invoice kedua 1 baris minibar 60.500; invoice pertama tetap | `test_invoice_kedua_hanya_charge_baru`, `test_invoice_pertama_tidak_berubah`, `test_baris_ditandai_invoiced` | ☑ Lulus |
| U17 | Ubah/hapus baris yang sudah ditagih | Ditolak; hapus charge hanya oleh Manager | Sesuai: write ditolak kecuali field `invoiced`; unlink ditolak untuk non-Manager | `test_baris_ditagih_tidak_bisa_diubah`, `test_baris_ditagih_tidak_bisa_dihapus`, `test_hapus_charge_hanya_manager`, `test_malam_sudah_ditagih_beku` | ☑ Lulus |
| U18 | Charge ke reservasi Dibatalkan / No-show | Ditolak dengan pesan Bahasa Indonesia | Sesuai: hanya Pending/Confirmed/Check-in yang boleh (R37) | `test_charge_di_reservasi_dibatalkan_ditolak`, `test_charge_di_reservasi_no_show_ditolak` | ☑ Lulus |
| U19 | Buat Invoice rate plan nett 2 malam + laundry & minibar | Total Rp2.541.000; jurnal seimbang; service & PBJT terpisah | Sesuai: cocok sampai rupiah (tabel cocok-cocokan di `docs/akuntansi/lik-03.md`) | `test_ringkasan_cocok_hitungan_manual`, `test_nett_pecah_mundur_jadi_dpp_service_pbjt`, `test_jurnal_piutang_debit_pendapatan_kredit` | ☑ Lulus |
| U20 | Rate plan nett kena musim +20% | Harga jual Rp1.452.000 nett; pemecahan pajak mengikuti | Sesuai: DPP 1.200.000 + service 120.000 + PBJT 132.000 | `test_ringkasan_cocok_hitungan_manual` (skenario plus) | ☑ Lulus |

## Skenario Tambahan (Buat Invoice & pajak)

| Skenario | Hasil yang diharapkan | Hasil aktual | Bukti (test) | Status |
|----------|----------------------|--------------|--------------|--------|
| Buat Invoice pada reservasi Pending / Dibatalkan / No-show | Ditolak (R42) | Sesuai | `test_pending_ditolak`, `test_dibatalkan_ditolak`, `test_no_show_ditolak` | ☑ Lulus |
| Buat Invoice lanjutan pada reservasi Confirmed | Lolos | Sesuai | `test_confirmed_dilanjutkan` | ☑ Lulus |
| Buat Invoice tanpa baris baru | Ditolak — bukan invoice kosong | Sesuai: "Semua baris … sudah ditagih." | `test_tanpa_baris_baru_ditolak` | ☑ Lulus |
| PBJT dihitung dari harga + service (bukan harga saja) | Total pungutan 21% | Sesuai: dasar PBJT memuat service charge | `test_pbjt_dasar_sudah_termasuk_service` | ☑ Lulus |
| Rate plan nett dengan pajak bukan `price_include` | Ditolak oleh constraint (R45) | Sesuai: "Rate plan nett harus memakai pajak versi Termasuk Harga" | `test_rate_plan_nett_wajib_pajak_termasuk_harga` | ☑ Lulus |

## Riwayat Eksekusi Test Otomatis

| Tanggal | Cakupan | Hasil |
|---------|---------|-------|
| 15 Des 2026 | Suite penuh termasuk `test_folio_invoice.py` | **163 test lulus, 0 gagal, 0 error** |

## Temuan

Rincian 7 kesalahan yang ditemukan selama pengerjaan (termasuk jebakan Odoo 18:
`company_ids`, repartition line, `price_include_override`) dicatat lengkap di
`docs/akuntansi/lik-03.md` bagian Temuan — termasuk kasus test tetap hijau
padahal file test belum terdaftar, dan blind spot `sudo()` yang hanya ketahuan
lewat verifikasi manual.

## Kriteria Selesai

- ☑ Ringkasan reservasi menampilkan Subtotal (DPP), Service, PBJT, Total — pecahan nett tetap terpisah
- ☑ Invoice dari Buat Invoice: satu baris per malam + satu baris per charge, pajak dari `account.tax`
- ☑ Jurnal invoice seimbang dan cocok hitungan manual sampai rupiah — `docs/akuntansi/lik-03.md`
- ☑ Invoice kedua hanya berisi charge baru — R43 teruji (INV/2026/00002 = 1 baris minibar, 60.500)
- ☑ Charge Dibatalkan/No-show ditolak; baris ditagih bekaku; hapus hanya Manager — R37–R39 teruji
- ☑ Seluruh unit test hijau: 163 test (15 Des 2026), termasuk `test_folio_invoice.py`
