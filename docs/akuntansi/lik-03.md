# LIK-03 — Folio, pajak "++" & jurnal yang cocok dengan hitungan manual

**Varian yang dipilih: A — Harga Nett.**
Tipe kamar Deluxe dijual dengan rate plan yang harganya **sudah termasuk**
service charge 10% dan PBJT 10% (Rp1.210.000 nett). Ringkasan reservasi,
invoice, dan jurnal wajib memecahnya mundur menjadi DPP, service, dan PBJT
yang terpisah.

Spec lengkap: `docs/PRD.md` bagian 9 (aturan R37–R45). Implementasi:
`addons/hotel` (model folio, pajak `account.tax`, tombol Buat Invoice).
Unit test: `addons/hotel/tests/test_folio_invoice.py` —
**0 failed, 0 error(s) of 163 tests** (15 Des 2026).

## Reservasi uji

Rate plan **"Nett Rp1.210.000"** (Deluxe, `is_net_price`, pajak versi
"Termasuk Harga"), tamu menginap **Senin 14 Des → Rabu 16 Des 2026**
(2 malam), ditambah dua charge folio:

| Baris folio | Hitungan | Jumlah |
|---|---|---|
| Laundry | 1 × Rp50.000 | Rp50.000 |
| Minibar | 2 × Rp25.000 | Rp50.000 |

Charge folio dikenakan pajak "++" biasa (dari produk), sedangkan malam
dikenakan pajak nett dari rate plan — dua dunia pajak dalam satu invoice.

## Cara menghitung manual

**Pemecahan mundur rate plan nett** (kunci varian A): tarif sudah termasuk
pajak gabungan 21% (1,1 × 1,1 = 1,21), maka per malam:

- DPP = 1.210.000 ÷ 1,21 = **Rp1.000.000**
- Service charge = 10% × DPP = **Rp100.000**
- PBJT = 10% × (DPP + service) = 10% × 1.100.000 = **Rp110.000**
- Kontrol: 1.000.000 + 100.000 + 110.000 = 1.210.000 ✓

Dua malam = DPP 2.000.000, service 200.000, PBJT 220.000 (total 2.420.000).

**Charge folio "++"** (pajak di atas harga): laundry 50.000 → service
5.000, PBJT 5.500 (total 60.500); minibar 50.000 → service 5.000, PBJT
5.500 (total 60.500).

**Gabungan:** DPP = 2.000.000 + 50.000 + 50.000 = 2.100.000; service =
200.000 + 5.000 + 5.000 = 210.000; PBJT = 220.000 + 5.500 + 5.500 =
231.000. Perhatikan pungutan pajak = 21% dari DPP, bukan 20%.

## Tabel cocok-cocokan (format bacaan bagian 9)

| Komponen | Hitungan manual | Ringkasan reservasi | Invoice | Jurnal | Cocok? |
|---|---:|---:|---:|---:|---|
| Subtotal (DPP) | 2.100.000 | 2.100.000 | 2.100.000 (Untaxed) | 2.100.000 (kredit pendapatan) | ✓ |
| Service charge | 210.000 | 210.000 | 210.000 | 210.000 (kredit 21220020) | ✓ |
| PBJT | 231.000 | 231.000 | 231.000 | 231.000 (kredit 21220010) | ✓ |
| **Total ditagih** | **2.541.000** | **2.541.000** | **2.541.000** | **2.541.000 (debit = kredit)** | ✓ |

Kolom "Hitungan manual" dihitung di atas (kertas), kolom lainnya dibaca
dari aplikasi. Semua cocok sampai rupiah; tidak ada selisih pembulatan
karena tiap baris bulat pas (pembulatan per baris vs global memang bisa
berbeda Rp1–2 pada baris yang tidak bulat — dicatat, bukan disembunyikan).

## Jurnal invoice diposting (Akun–Debit–Kredit)

Tampilan asli tab Jurnal INV/2026/00001 (Odoo membuat satu baris per
record pajak — reservasi ini memakai dua kelompok pajak: malam versi
nett, folio versi "++"):

| Akun | Debit | Kredit |
|---|---:|---:|
| 11210010 Account Receivable (Piutang) | 2.541.000 | |
| 41000010 Sales (Pendapatan kamar, 2 × 1.000.000) | | 2.000.000 |
| 41000020 Pendapatan Lain (laundry + minibar) | | 100.000 |
| 21220020 Hutang Service Charge — dari pajak nett | | 200.000 |
| 21220020 Hutang Service Charge — dari pajak "++" | | 10.000 |
| 21220010 Hutang PBJT — dari pajak nett | | 220.000 |
| 21220010 Hutang PBJT — dari pajak "++" | | 11.000 |
| **Jumlah** | **2.541.000** | **2.541.000** |

Total per akun tetap cocok hitungan manual: Hutang Service Charge =
200.000 + 10.000 = **210.000**; Hutang PBJT = 220.000 + 11.000 =
**231.000**. Odoo tidak menggabungkan dua pajak berbeda jadi satu baris
— jejak kedua kelompok pajak justru terlihat transparan.

Penjelasan tiap baris (draft — **tulis ulang dengan kalimatmu sendiri**
sebelum setor; di bawah ini hanya kerangka):

- **Piutang debit 2.541.000** — hotel baru saja memperoleh *hak menagih*
  sebesar total tagihan; aset bertambah, sehingga debit.
- **Pendapatan kamar kredit 2.000.000** — hasil jasa menginap dua malam
  (hanya DPP-nya — ini pemecahan mundur dari 2.420.000 harga nett);
  pendapatan menambah modal, sehingga kredit. Uangnya belum tentu
  diterima — yang lahir adalah piutang, bukan kas.
- **Pendapatan lain kredit 100.000** — hasil jasa laundry dan minibar
  (DPP folio), dipisah dari pendapatan kamar supaya laporan per lini
  pendapatan terbaca.
- **Hutang Service Charge kredit total 210.000** (200.000 + 10.000) —
  uang service yang dipungut dari tamu *bukan milik hotel*; akan
  dibagikan ke karyawan, jadi kewajiban (bukan pendapatan).
- **Hutang PBJT kredit total 231.000** (220.000 + 11.000) — pajak daerah
  yang hotel titipkan dari tamu dan wajib disetor ke pemda dengan SPTPD;
  kewajiban, bukan pendapatan.

**Jawaban pertanyaan wawancara — "Kenapa jurnal invoice kredit ke
pendapatan, bukan ke kas?"** Saat invoice terbit, uangnya belum tentu
diterima; yang lahir adalah hak menagih (piutang, di debit). Kas baru
bertambah saat pembayaran dicatat (Debit Bank, Kredit Piutang). Kalau
invoice mengkredit kas, neraca mengaku menerima uang yang belum masuk.

**Jurnal lanjutan** (terjadi kemudian, dicatat manual oleh Akuntansi):
tamu melunasi → Debit Bank / Kredit Piutang; setor PBJT bulanan → Debit
Hutang PBJT / Kredit Bank; bagi service ke karyawan → Debit Hutang
Service Charge / Kredit Bank. Setelah semuanya, saldo kedua hutang
kembali nol — saldo yang menumpuk berarti pajak belum disetor atau
service belum dibagikan.

## Uji ulang tagihan (R43 — anti tagihan ganda) — TERLAKSANA ✓

1. Invoice pertama INV/2026/00001 dibuat dari 2 malam + laundry +
   minibar: 4 baris, total 2.541.000; semua baris malam & folio
   bertanda "Sudah Ditagih".
2. **Sekarang ditekan lagi SEBELUM ada charge baru** → sistem menolak:
   *"Semua baris RES/2026/0033 sudah ditagih. Tidak ada baris baru
   untuk diinvoice."* — bukti tombol tidak menagih ulang dan tidak
   membuat invoice kosong (screenshot pesan ini disimpan sebagai bukti).
3. Tamu menambah **minibar susulan 2 × Rp25.000** setelah invoice
   pertama, tombol Buat Invoice ditekan lagi.
4. Invoice kedua **INV/2026/00002 hanya berisi 1 baris minibar**: DPP
   50.000 + service 5.000 + PBJT 5.500 = **total 60.500** (jurnal: SC
   kredit 5.000, PBJT kredit 5.500). Invoice pertama tidak berubah
   (tetap 2.541.000). Tanpa penanda per baris, tombol kedua akan
   menagih ulang semua malam — justru ini yang dicegah R43.

Bukti unit test: `TestNoDoubleBilling` (invoice kedua 1 baris, 60.500;
invoice pertama tetap 1.452.000 pada skenario plus) dan
`TestCreateInvoiceStates.test_tanpa_baris_baru_ditolak` (tombol tanpa
baris baru ditolak, bukan membuat invoice kosong).

<!-- SCREENSHOT: tempel di sini —
     1. Tab Jurnal (Journal Items) invoice pertama setelah diposting.
     2. Invoice kedua (hanya minibar susulan).
     3. Neraca Saldo: 21220010 & 21220020 muncul di kelompok kewajiban,
        total debit = total kredit.
-->

## Catatan

- **Varian yang dipilih**: A — harga nett. **Total reservasi uji**:
  Rp2.541.000.
- **Rate plan nett dijaga constraint**: hanya boleh memakai pajak versi
  "Termasuk Harga" (`price_include`), dicek dari flag pajak — bukan dari
  namanya (R45).
- Tarif pajak 10% TIDAK ditulis di kode Python; semuanya di record
  `account.tax` (`data/account_tax_hotel.xml`) — mengubah tarif PBJT
  cukup dari UI Akuntansi → Konfigurasi → Pajak.

## Temuan

Kesalahan yang ditemukan selama mengerjakan (penyebab → perbaikan):

1. **`company_id` tidak ada lagi di `account.account` (Odoo 18)** —
   data XML akun kewajiban gagal dimuat (`Invalid field 'company_id'`).
   Odoo 18 menggantinya dengan `company_ids` (many2many) karena akun kini
   berbagi lintas perusahaan. → Perbaiki XML memakai `company_ids`.
2. **Repartition line pajak berubah skema** — pola lama memakai field
   `name`/`replayable`; Odoo 18 memakai `repartition_type` (`base`/`tax`).
   Kesalahan pertama juga lupa format command `(0, 0, dict(...))` sehingga
   gagal di `_sanitize_vals` (`KeyError: 0`). → Ikuti pola modul l10n
   bawaan Odoo 18.
3. **`price_include` diam-diam diabaikan** — di Odoo 18 field ini
   *computed* dari `price_include_override`. Menulis `price_include=True`
   di XML tidak error, tidak peringatan — pajak nett hanya menghitung
   seperti pajak "++" (total malah 1.464.100, bukan 1.210.000). Hanya
   ketahuan lewat hitungan pembanding. → Ganti menjadi
   `price_include_override = tax_included`. Ini persis tipe kesalahan
   buatan AI yang bacaan bagian 10 peringatkan: angka "kelihatan dibuat",
   tapi salah — buktinya hanya hitungan manual yang tidak cocok.
4. **File test baru tidak terdaftar** — `test_folio_invoice.py` dibuat
   tapi tidak di-import di `tests/__init__.py`; suite tetap 141 test dan
   "hijau" padahal test baru tidak jalan. → Daftarkan import-nya;
   jumlah test naik 141 → 163.
5. **Salah hitung malam di data test** — checkout D+1 menghasilkan 1
   malam, bukan 2 (R1–R2: check-out tidak dihitung malam), sehingga 3
   test gagal dengan angka setengah dari harapan. → Perbaiki tanggal
   checkout di test; sekaligus membuktikan penjaga anti-double-counting
   bekerja.
6. **Test tidak menangkap kesalahan hak akses** — tombol Buat Invoice
   menandai baris malam `invoiced` tanpa `sudo()`, padahal grup mana pun
   tidak punya hak write pada baris malam (baris ini memang hanya-baca
   di UI). Unit test tidak menemukannya karena test berjalan sebagai
   superuser yang berhak atas segalanya — blind spot klasik test
   environment. → Penandaan diubah menjadi operasi sistem via `sudo()`
   (pola sama dengan `_sync_nights`); penjaga R38 tetap bekerja karena
   write() model tetap dilewati. Pelajaran: lulus test ≠ aman untuk
   pengguna sungguhan — verifikasi manual di instance wajib.
7. **Akun di level produk mengalahkan akun kategori** — jurnal pertama
   menempatkan pendapatan kamar di 41000020 Padahal kategorinya benar;
   penyebabnya field akun pendapatan di produk sendiri terisi (tanpa
   sadar) sehingga mem-bypass kategori. Odoo memakai urutan: akun
   produk → akun kategori produk. → Kosongkan akun di produk, kelola
   akun pendapatan hanya di kategori. Ditemukan lewat cocok-cocokan
   jurnal, bukan lewat error apa pun.

Commit: _isi hash commit terakhir sebelum setor_.
