# Skenario Uji — Pembayaran, Korporat & Night Audit (LIK-04, varian A)

Varian yang dipilih: **A — Denda late check-out** (≤ 3 jam 50% tarif malam
terakhir, > 3 jam 100%; otomatis masuk folio kategori Late Check-out dan ikut
pajak "++").

- **Modul**: `addons/hotel`
- **Tanggal uji**: 16 Desember 2026
- **Bukti**: test otomatis Odoo — `0 failed, 0 error(s) of 210 tests`
  (16 Des 2026). Perintah: `docker compose run --rm odoo odoo -d hotelpro-test
  -i hotel --test-enable --test-tags=/hotel --stop-after-init`
- **Skenario uji apa yang membuktikan tamu tidak tertagih dua kali?** Skenario
  U-P2 dan U-P3: tombol Buat Invoice hanya mengambil baris yang belum
  `invoiced` (R43), dan rekonsiliasi DP menjodohkan kredit piutang dengan
  invoice (R47) sehingga sisa tagihan turun — terbukti di jurnal piutang
  (`test_invoice_setelah_dp_sisa_benar`, `test_pembayaran_setelah_invoice_auto_jodoh`).

## Pembayaran (DP)

| # | Diketahui | Ketika | Maka | Bukti (test) | Status |
|---|-----------|--------|------|--------------|--------|
| U-P1 | Reservasi total Rp1.718.200 ("++") | DP 30% dihitung | Rp516.000 (515.460 dibulatkan ke atas ke ribuan); di-cap di grand total bila persen ekstrem | `test_dp_dibulatkan_ke_ribuan`, `test_dp_cap_di_grand_total` | ☑ Lulus |
| U-P2 | DP Rp516.000 sudah diposting (Pending → Confirmed otomatis) | Invoice dibuat | Sisa invoice Rp1.202.200, status partial; baris kredit piutang DP terjodohkan — tanpa jurnal baru | `test_invoice_setelah_dp_sisa_benar` | ☑ Lulus |
| U-P3 | Invoice pertama sudah terbit (belum dibayar) | Tamu membayar lunas | Pembayaran langsung terjodohkan saat diposting — invoice Lunas, sisa 0, tanpa tindakan manual | `test_pembayaran_setelah_invoice_auto_jodoh` | ☑ Lulus |
| U-P4 | Reservasi masih Pending | Pembayaran pertama diposting | Reservasi otomatis menjadi Confirmed; payment_state Sebagian | `test_pembayaran_pertama_mengonfirmasi_pending` | ☑ Lulus |
| U-P5 | Reservasi sudah Lunas | Refund (pembayaran keluar) diposting | amount_paid berkurang; payment_state kembali Sebagian | `test_refund_mengurangi_dibayar` | ☑ Lulus |
| U-P6 | Pembayaran atas nama orang lain (bukan pihak ditagih) | Pembayaran dibuat | Ditolak dengan pesan Bahasa Indonesia | `test_partner_pembayaran_beda_ditolak` | ☑ Lulus |

## Tamu Korporat

| # | Diketahui | Ketika | Maka | Bukti (test) | Status |
|---|-----------|--------|------|--------------|--------|
| U-K1 | Reservasi korporat PT Maju Jaya (corporate_id diisi) | Invoice dibuat | Partner invoice adalah PT Maju Jaya, bukan tamu | `test_invoice_atas_nama_perusahaan` | ☑ Lulus |
| U-K2 | Tamu korporat pulang dengan sisa tagihan penuh | Check-out | Diizinkan; tercatat di riwayat "Check-out dengan sisa tagihan …"; muncul sebagai pengecualian night audit | `test_checkout_dengan_sisa_diizinkan_dan_dicatat` | ☑ Lulus |
| U-K3 | corporate_id = kontak perorangan / sama dengan tamu | Reservasi dibuat | Ditolak dengan pesan Bahasa Indonesia | `test_corporate_bukan_perusahaan_ditolak`, `test_corporate_sama_dengan_tamu_ditolak` | ☑ Lulus |
| U-K4 | Reservasi korporat | Pembayaran atas nama perusahaan / atas nama tamu | Perusahaan: diterima (piutang dipegang perusahaan); tamu: ditolak | `test_pembayaran_korporat_ke_perusahaan` | ☑ Lulus |

## Night Audit

| # | Diketahui | Ketika | Maka | Bukti (test) | Status |
|---|-----------|--------|------|--------------|--------|
| U-N1 | Audit terakhir 14 Des | Auditor menutup 16 Des (melompati 15 Des) | Ditolak — hari bisnis harus berurutan, yang boleh hanya 15 Des | `test_tolak_melompati_tanggal` | ☑ Lulus |
| U-N2 | Audit terakhir 15 Des | Resepsionis menambah charge bertanggal 14 Des | Ditolak dengan pesan tanggal sudah ditutup; charge terlambat dicatat dengan tanggal hari ini | `test_charge_bertanggal_sudah_diaudit_ditolak`, `test_charge_bertanggal_hari_ini_lulus` | ☑ Lulus |
| U-N3 | Tamu masih Check-in dengan check-out ≤ hari audit | Hari itu ditutup | Ditolak — petugas harus check-out-kan atau perpanjang dulu; setelah check-out, hari bisa ditutup | `test_tolak_tamu_belum_check_out` | ☑ Lulus |
| U-N4 | Reservasi Confirmed check-in ≤ hari audit belum datang | Hari itu ditutup | Menjadi No-show, stok kamar malam itu kembali tersedia (reservasi baru bisa dibuat); jumlah no-show tersimpan di snapshot | `test_calon_no_show_menjadi_no_show`, `test_stok_kembali_tersedia_setelah_no_show` | ☑ Lulus |
| U-N5 | Hotel 3 kamar, malam 14 Des terisi 1 kamar @600.000 (semua aktif) | Hari 14 Des ditutup | Snapshot: tersedia 3, terisi 1, okupansi 33,3%, ADR 600.000, RevPAR 200.000 — cocok hitungan manual; kamar Perbaikan/Diblokir tidak dihitung tersedia | `test_snapshot_kpi_cocok_hitungan_manual`, `test_kamar_perbaikan_tidak_dihitung_tersedia` | ☑ Lulus |
| U-N6 | Hari 14 Des sudah ditutup | Menutup 14 Des lagi | Ditolak — satu hari bisnis hanya bisa ditutup sekali (constraint unik tanggal + perusahaan) | `test_dua_kali_tutup_hari_sama_ditolak` | ☑ Lulus |
| U-N7 | Reservasi Confirmed check-in 15 Des belum datang | Hari 15 Des ditutup | No-show **dan** charge 1 malam sesuai tarif malam pertama (Rp600.000; dengan override 15 Des = 750.000 → denda ikut 750.000), kategori Denda No-show, pajak "++" dari produk, tercatat di riwayat | `test_charge_no_show_satu_malam_tarif_malam_pertama`, `test_charge_mengikuti_tarif_override_malam_pertama` | ☑ Lulus |
| U-N8 | Reservasi sudah No-show manual (resepsionis) sebelum audit | Hari ditutup | Tidak di-charge ulang — hanya no-show saat audit yang di-charge | `test_no_show_manual_sebelum_audit_tidak_dicharge_ulang` | ☑ Lulus |

## Varian A — Denda Late Check-out (jam hotel 12.00, tarif malam terakhir Rp600.000)

| # | Diketahui | Ketika | Maka | Bukti (test) | Status |
|---|-----------|--------|------|--------------|--------|
| U-A1 (batas) | Tamu pulang TEPAT jam 12.00 | Check-out | Tanpa denda | `test_tepat_jam_batas_tanpa_denda` | ☑ Lulus |
| U-A2 (batas) | Tamu pulang TEPAT 3 jam lewat (15.00) | Check-out | Denda 50% = Rp300.000, kategori Late Check-out, pajak dari produk ("++") | `test_tepat_3_jam_denda_50_persen` | ☑ Lulus |
| U-A3 | Tamu pulang 15.01 (> 3 jam) | Check-out | Denda 100% = Rp600.000 | `test_lebih_3_jam_denda_100_persen` | ☑ Lulus |
| U-A4 | Tamu pulang keesokan hari (21 jam) | Check-out | Denda 100% | `test_checkout_esok_hari_denda_100_persen` | ☑ Lulus |
| U-A5 | Pulang sebelum jam 12.00 (jam 11.00) | Check-out | Tanpa denda | `test_sebelum_jam_checkout_tanpa_denda` | ☑ Lulus |
| U-A6 | Denda Rp300.000 masuk folio | Buat Invoice | Denda jadi baris invoice, kena pajak "++" (+30.000 service, +33.000 PBJT), masuk grand total | `test_denda_ikut_tagihan_invoice` | ☑ Lulus |
| U-A7 | Produk denda belum diisi di konfigurasi | Check-out telat | Ditolak dengan pesan konfigurasi jelas — bukan denda tanpa pajak | `test_denda_tanpa_produk_ditolak_dengan_pesan_jelas` | ☑ Lulus |

## Temuan — Kesalahan yang Ditemukan Selama Pengerjaan

1. **Default Python field tidak berlaku untuk record lama** — `hotel_dp_percent`
   dll. kosong di perusahaan yang sudah ada sebelum install, sehingga checkout
   telat gagal "Produk Denda belum diisi". → default dikirim lewat data XML
   (`base.main_company`).
2. **Urutan charge denda vs R37** — denda dibuat setelah status `checked_out`
   ditolak R37 ("charge hanya reservasi terbuka"). → denda dibuat sebelum
   perubahan status; guard R37 justru membuktikan dirinya sendiri.
3. **Odoo 18 memakai status pembayaran `in_process`/`paid`**, bukan `posted` —
   filter `amount_paid` awalnya tidak pernah cocok; ketahuan dari hitungan
   manual yang tidak cocok, bukan dari error.
4. **Kamar demo ikut terhitung di KPI** — kamar tidak punya `company_id`;
   ditambahkan `company_id` pada tipe kamar dan snapshot memfilter per
   perusahaan.
5. **Test berbasis waktu nyata itu flaky** — checkout dipanggil dengan
   parameter `checkout_now` eksplisit di semua test; pesan "sisa tagihan"
   bisa berubah jika denda muncul di waktu nyata.
6. **User test tanpa grup internal** (berulang dari LIK-03) — guard kunci
   folio membaca `res.company`; grup hotel kini meng-implikasi
   `base.group_user`.
7. **`invoice_policy` tidak ada di `product.product` Odoo 18** — field dihapus
   dari data XML produk denda.

## Kriteria Selesai

- ☑ docs/PRD.md punya bagian Pembayaran, Korporat & Night Audit dengan aturan varian (R46–R55)
- ☑ Skenario Diketahui–Ketika–Maka: 24 skenario (U-P1–U-P6, U-K1–U-K4, U-N1–U-N8, U-A1–U-A7) termasuk DP terjodohkan, invoice tidak dobel, tagihan korporat, kunci folio, audit berurutan, no-show, dan **2+ skenario varian dengan kasus batas** (U-A1 tepat jam batas, U-A2 tepat 3 jam)
- ☑ Unit test berjalan dan hasilnya dicatat: 205 test, 0 gagal (16 Des 2026)
- ☑ Jurnal kasus varian: denda Rp300.000 → + service 30.000 + PBJT 33.000 = Rp363.000 masuk tagihan (Contoh 8 PRD); cocok hitungan manual
- ☑ KPI satu hari (okupansi, ADR, RevPAR) dihitung manual dan cocok dengan sistem (U-N5)
- ☑ Jawaban "Skenario uji apa yang membuktikan tamu tidak tertagih dua kali?": U-P2 & U-P3 (lihat atas)
