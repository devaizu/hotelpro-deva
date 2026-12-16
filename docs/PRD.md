# PRD — HotelPro: Sistem Manajemen Hotel "Hotel Jago Yogyakarta"

Dokumen kebutuhan produk (Product Requirements Document), disusun mengikuti **8 bagian PRD**
kelas HotelPro. Bagian yang dirinci khusus adalah **bagian Reservasi** (LIK-01, Pertemuan 2).
Rincian teknis per topik menunjuk ke dokumen pendukung di folder `docs/`.

## 1. Latar Belakang

Hotel Jago Yogyakarta adalah hotel skala menengah — **24 kamar, 3 tipe** (acuan demo:
Superior, Deluxe, Suite). Tanpa ERP, satu malam menginap diinput ulang sampai empat kali:
resepsionis mencatat, akuntansi mengetik ulang tagihan, pajak daerah (PBJT) dihitung manual
di spreadsheet, service charge dihitung lagi di aplikasi gaji. Setiap input ulang adalah
peluang salah ketik, selisih kas, dan pajak yang tidak cocok.

Masalah yang diselesaikan: **satu transaksi hotel mengalir dalam satu basis data** —
reservasi → folio → invoice → jurnal → pajak. Nilai jualnya bukan aplikasi pencatat
reservasi (CRUD), melainkan keterhubungannya. Rincian arsitektur: `docs/01-system-overview.md`.

## 2. Pengguna & Peran

| Peran | Tanggung jawab | Boleh | Tidak boleh |
|-------|----------------|-------|-------------|
| **Resepsionis** | Operasional harian | Buat/ubah reservasi, Konfirmasi, Check-in (tetapkan kamar fisik), Check-out, Batal, No-show; ubah status kamar fisik | Mengubah tarif (rate plan, musim, override) |
| **Housekeeping** | Kebersihan kamar | Ubah status kebersihan (Bersih/Kotor/Sedang Dibersihkan/Inspeksi/Rusak), lihat daftar kamar | Mengubah data reservasi atau tarif |
| **Manajer** | Konfigurasi & pengawasan | Semua: tipe kamar, kamar, rate plan, musim, override, penutupan kamar, laporan, ganti password pengguna | — |
| **Akuntansi** | Tagihan & pajak | Membaca reservasi, kamar, dan tarif; membuat invoice dari folio | Mengubah data operasional; mengetik pajak manual pada baris tagihan |

Grup didefinisikan di `security/hotel_security.xml` (berjenjang: manager ⊃ reception ⊃
housekeeping). Matriks hak akses per model: `docs/02-user-role-permission.md`.

## 3. Alur Bisnis Utama (bagian Reservasi)

1. Tamu memesan **tipe kamar** (bukan nomor kamar) untuk rentang tanggal.
2. Resepsionis membuat `hotel.reservation` — backend menolak bila tanggal tidak valid.
3. Backend membuat **baris malam**: tanggal check-in s/d sehari sebelum check-out.
4. Backend menghitung tarif tiap malam: **override > musim prioritas tertinggi > tarif dasar
   rate plan** — dan menolak bila **stok tipe kamar pada malam itu habis** (cek dengan kunci
   database `SELECT … FOR UPDATE`, berlaku juga saat mengubah reservasi).
5. Status awal **Pending** → **Konfirmasi** → **Confirmed**.
6. **Check-in** hanya dari Confirmed dan wajib kamar fisik sudah ditetapkan; kamar menjadi Terisi.
7. **Check-out**: status akhir menginap; kamar menjadi Kotor untuk housekeeping.
8. Kamar Kotor → Dibersihkan → Inspeksi → Bersih (siap dijual lagi).

Flowchart lengkap (end-to-end, penentuan tarif, siklus kamar): `docs/04-flowchart.md`.

### Diagram 1 — Status Reservasi (wajib PRD/LIK-01)

```mermaid
stateDiagram-v2
    [*] --> Pending : Resepsionis buat reservasi
    Pending --> Confirmed : [Konfirmasi]
    Confirmed --> CheckIn : [Check-in] + kamar fisik wajib
    CheckIn --> CheckOut : [Check-out] kamar jadi Kotor
    Pending --> Dibatalkan : [Batal]
    Confirmed --> Dibatalkan : [Batal]
    Pending --> NoShow : [No-show]
    Confirmed --> NoShow : [No-show]
    Dibatalkan --> [*]
    NoShow --> [*]
    CheckOut --> [*]
```

**Panah yang tidak ada sama pentingnya dengan yang ada**: tidak ada Check-out → Check-in,
tidak ada jalur keluar dari Dibatalkan/No-show, dan Pending tidak bisa langsung Check-in.
Semua perpindahan tak sah ditolak di **method** backend (`_assert_state`), apa pun pintu
datanya (form, API, impor) — tombol yang disembunyikan di view bukan pengaman.

### Diagram 2 — Relasi Data / ERD (wajib PRD/LIK-01)

```mermaid
erDiagram
    TIPE_KAMAR ||--o{ KAMAR_FISIK : "punya"
    TIPE_KAMAR ||--o{ RATE_PLAN : "punya paket harga"
    TIPE_KAMAR ||--o{ RESERVASI : "dipesan via"
    RATE_PLAN ||--o{ RESERVASI : "dipakai"
    KAMAR_FISIK |o--o{ RESERVASI : "ditetapkan (opsional, paling lambat saat check-in)"
    RESERVASI ||--o{ MALAM : "punya (check-out tidak dihitung malam)"

    TIPE_KAMAR {
        char name "Standard / Superior / Deluxe"
        char code UK
        int base_occupancy "sudah termasuk harga"
        int max_occupancy "batas tamu"
        monetary base_rate
        monetary extra_adult_charge
        monetary extra_child_charge
    }
    KAMAR_FISIK {
        char name "nomor kamar, unik"
        int room_type_id FK
        selection room_status "available/occupied/maintenance/blocked"
    }
    RATE_PLAN {
        char name "Room Only / Dengan Sarapan"
        int room_type_id FK
        monetary base_rate
        bool is_default "satu default per tipe"
    }
    RESERVASI {
        char name "RES/2026/0001 dari sequence"
        int partner_id FK "tamu = res.partner bawaan"
        int room_type_id FK
        int rate_plan_id FK "harus milik tipe kamar"
        int room_id FK "opsional"
        date check_in
        date check_out
        int adults "min 1"
        int children
        selection state
    }
    MALAM {
        int reservation_id FK
        date date "unik per reservasi"
        monetary rate "final, tidak berubah diam-diam"
        selection rate_source "override/season/base"
    }
```

ERD lengkap termasuk musim & override: `docs/06-erd.md`. Skema tabel:
`docs/05-database-schema.md`.

## 4. Data yang Dikelola

Enam entitas utama (detail field: ERD di atas dan `docs/05-database-schema.md`):

| Entitas | Isi penting |
|---------|-------------|
| `hotel.room.type` (Tipe kamar) | nama, kode unik, kapasitas bawaan & maksimal, tarif dasar, biaya tamu tambahan dewasa/anak |
| `hotel.room` (Kamar fisik) | nomor unik, lantai, tipe kamar, status kamar (Tersedia/Terisi/Perbaikan/Diblokir), status kebersihan |
| `hotel.rate.plan` (Rate plan) | nama, tipe kamar, paket makan, tarif dasar, penanda default (satu per tipe) |
| `hotel.rate.season` / `hotel.rate.override` | musim (rentang tanggal + hari, persen/tetap, prioritas) dan override satu tanggal |
| `hotel.reservation` (Reservasi) | nomor dari sequence, tamu (res.partner), tipe kamar, rate plan, kamar fisik (opsional), check-in/out, dewasa, anak, status |
| `hotel.reservation.night` (Malam) | tanggal malam, tarif final, asal tarif (override/musim/dasar) |
| `hotel.room.closure` (Penutupan kamar) | kamar + rentang tanggal tutup — kamar yang ditutup tidak dihitung sebagai stok |

Uang selalu field **Monetary + currency_id (IDR)**, bukan Float.

## 5. Aturan Bisnis (bagian Reservasi)

Aturan bernomor R1–R36 lengkap dengan tempat pengecekannya: `docs/08-business-rules.md`.
Ringkasan kelompok yang diuji:

1. **Malam**: malam = check-in s/d sehari sebelum check-out; check-out tidak dihitung (R1–R2).
2. **Tarif per malam**: override > musim prioritas tertinggi > tarif dasar (R3–R4); tarif baris
   malam yang sudah ada tidak dihitung ulang kecuali tipe/rate plan diganti (R5); total =
   Σ tarif malam + biaya tamu tambahan (R6–R7).
3. **Constraint data**: check-out > check-in; dewasa ≥ 1; total tamu ≤ kapasitas **maksimal**;
   kamar fisik dan rate plan harus milik tipe kamar reservasi (R9–R14).
4. **Siklus status**: hanya lewat aksi yang sah, dicek di method, bukan di tombol (R16–R20);
   reservasi tidak dihapus (R22).
5. **Ketersediaan / anti double booking**: stok per tipe kamar per malam; satu kamar fisik
   tidak boleh dipakai dua reservasi beririsan; kamar Perbaikan/Diblokir/ditutup (closure)
   tidak dihitung stok; Dibatalkan/No-show melepas stok; batas "menempel" memakai `<` bukan
   `<=`; aksi ubah dicek seperti buat baru; pengecekan di model dengan `SELECT … FOR UPDATE`
   (R29–R35).
6. **Varian LIK-01**: varian A (minimal 2 malam bila mencakup malam Sabtu), varian B (anak
   < 6 gratis, 6–12 kena biaya anak), varian C (≥ 7 malam diskon 10% dari tarif kamar saja)
   — R26–R28, diuji terhadap stok lewat R36.

## 6. Contoh Angka

**Contoh 1 — akhir pekan (R4, R33; teruji sebagai U1):**
Deluxe rate plan tarif dasar Rp600.000, musim "Akhir Pekan" +20% (Jumat & Sabtu).
Menginap Jumat–Minggu (2 malam, Jumat & Sabtu): 2 × Rp720.000 = **Rp1.440.000**.

**Contoh 2 — override mengalahkan musim (R3; teruji sebagai U2):**
Deluxe Rp600.000, musim akhir pekan +20%, override 31 Desember Rp1.200.000.
Menginap Kamis 30 Des – Sabtu 1 Jan (2 malam): 600.000 + 1.200.000 = **Rp1.800.000**.

**Contoh 3 — varian C + tamu tambahan (R28, R7):**
7 malam @ Rp300.000 = Rp2.100.000 → diskon 10% **dari tarif kamar saja** = Rp210.000;
biaya tamu tambahan Rp1.050.000 tidak didiskon. Total = 2.100.000 − 210.000 + 1.050.000
= **Rp2.940.000**. Diskon tampil sebagai field terpisah (`discount_amount`).

## 7. Di Luar Cakupan

Yang sengaja **belum** dibangun (mengikuti pertemuan berikutnya), sehingga tidak perlu
ditambahkan sekarang:

- DP penuh, tamu korporat, night audit — **sudah masuk cakupan di
  Pertemuan 5, lihat bagian 10**. (Folio → invoice → jurnal dan
  pajak "++" masuk sejak Pertemuan 4 — lihat bagian 9.)
- Pembayaran pelunasan di luar invoice reservasi (setor PBJT ke pemda, bagi service
  charge ke karyawan) — jurnal lanjutannya dicatat manual oleh Akuntansi.
- REST API untuk app Flutter — Pertemuan 6–7.
- Penggajian, booking engine website, pembayaran online, channel manager OTA, inventaris.

## 8. Kriteria Selesai (skenario uji yang harus lulus)

Semua terdokumentasi beserta bukti eksekusinya: `docs/uji/reservasi.md` (U1–U14 + varian)
dan `docs/uji/anti-double-booking.md` (S1–S20). Kriteria inti:

- [x] Reservasi Jumat–Minggu Deluxe menghasilkan **2 baris malam @ Rp720.000** (total 1.440.000).
- [x] Override mengalahkan musim: malam 31 Des = Rp1.200.000 (total 1.800.000).
- [x] Check-in dari Pending **ditolak** dengan pesan Bahasa Indonesia.
- [x] Check-in tanpa kamar fisik **ditolak**.
- [x] Tamu melebihi kapasitas maksimal **ditolak**; tamu = kapasitas maksimal **lolos**
      (dengan biaya tambahan di atas kapasitas bawaan).
- [x] Kamar tipe lain (mis. Superior di reservasi Deluxe) **ditolak**.
- [x] Mengubah musim tarif **tidak mengubah** tarif baris malam reservasi lama.
- [x] Varian LIK-01: 1 malam ber-Sabtu **ditolak**; 2 malam **lolos** (A); anak < 6 gratis,
      anak 6–12 kena biaya anak (B); 7 malam dapat diskon 10% tarif kamar saja (C).
- [x] Reservasi beririsan di malam yang sama **ditolak** ("Tipe kamar penuh …");
      menempel (check-out = check-in berikutnya) **lolos**; Dibatalkan/No-show melepas stok;
      perpanjangan/ganti tipe yang menabrak stok **ditolak**; kamar ditutup (closure)
      mengurangi stok malamnya.
- [x] Seluruh suite test hijau: `0 failed, 0 error(s) of 141 tests` (10 Des 2026).

## 9. Folio & Tagihan (Pertemuan 4 — LIK-03, varian A: Harga Nett)

### 9.1 Tujuan

Setiap tagihan selama tamu menginap terkumpul di **folio**, lalu tombol **Buat Invoice**
mengubah baris yang belum ditagih menjadi invoice (`account.move` `out_invoice`) yang
otomatis menjadi **jurnal akuntansi** saat diposting. Pajak "++" (service charge lalu PBJT)
dihitung oleh **mesin pajak Odoo** (`account.tax`), bukan angka di kode. **Varian A — harga
nett**: rate plan tertentu dijual dengan harga yang **sudah termasuk** service charge dan
PBJT (mis. Rp1.210.000 nett); ringkasan, invoice, dan jurnal wajib memecahnya mundur
menjadi DPP, service, dan PBJT yang terpisah.

### 9.2 Data yang Dikelola

| Entitas | Isi penting |
|---------|-------------|
| `hotel.reservation.night` (Malam — sudah ada) | satu baris per malam dengan tarif malam itu |
| `hotel.folio.line` (Baris folio — baru) | reservasi, tanggal, kategori, produk, qty, harga (Monetary), pajak diambil dari produk, penanda `invoiced` |
| `account.tax` (Pajak hotel — baru) | **Service Charge 10%**: urutan 1, "memengaruhi dasar pajak berikutnya" (`include_base_amount=True`), flag `hotel_is_service_charge`; **PBJT 10%**: urutan 2. Tarif di record, bukan di kode |
| `account.account` (Akun kewajiban — baru) | `21220010 Hutang PBJT`, `21220020 Hutang Service Charge` — kewajiban, **bukan** pendapatan |
| `hotel.rate.plan` (diperluas untuk varian A) | penanda `is_net_price`: tarif sudah termasuk service + PBJT |

Pajak produk extras (laundry, minibar) mengikuti pajak pada produknya — tidak diketik manual.

### 9.3 Aturan Bisnis (R37–R45, lanjutan R1–R36)

1. **R37 — Charge hanya untuk reservasi terbuka**: baris folio hanya bisa ditambahkan ke
   reservasi berstatus Pending, Confirmed, atau Check-in.
2. **R38 — Baris ditagih bersifat tetap**: baris (malam maupun folio) yang sudah masuk
   invoice (`invoiced=True`) tidak boleh diubah atau dihapus.
3. **R39 — Hanya Manager boleh menghapus charge** yang belum ditagih.
4. **R40 — Pajak dari produk, bukan manual**: pajak baris folio dan baris malam diambil
   dari pajak produk/rate plan; pengguna tidak mengetik pajak, dan tarif pajak tidak boleh
   ditulis sebagai angka di kode Python.
5. **R41 — Urutan pajak "++"**: service charge dihitung dulu dari harga, PBJT dihitung dari
   harga + service charge (total pungutan 21%, bukan 20%) — diatur lewat urutan
   `account.tax` dengan `include_base_amount` pada service charge.
6. **R42 — Buat Invoice menolak reservasi belum pasti**: `action_create_invoice` menolak
   reservasi berstatus Pending, Dibatalkan, atau No-show.
7. **R43 — Anti tagihan ganda**: tombol Buat Invoice hanya mengambil baris malam + baris
   folio yang **belum** `invoiced`, lalu menandai semuanya `invoiced=True`; invoice
   berikutnya hanya berisi baris yang belum ditandai (minibar susulan → invoice kedua
   berisi minibar saja).
8. **R44 — Jurnal invoice posting**: invoice diposting (`action_post`) dan jurnalnya
   seimbang — **debit** Piutang Usaha sebesar total ditagih; **kredit** Pendapatan (akun
   pendapatan produk), Hutang Service Charge, Hutang PBJT.
9. **R45 — Varian A, harga nett**: rate plan bertanda `is_net_price` dijual dengan tarif
   yang sudah termasuk service charge + PBJT. Sistem memecah mundur: tarif ÷ (1 + tarif
   pajak gabungan dari `account.tax`) = DPP; service dan PBJT ditampilkan terpisah di
   ringkasan reservasi, baris invoice, dan jurnal. Pajak pada rate plan nett berstatus
   "termasuk dalam harga" (`price_include`).

### 9.4 Contoh Angka

**Contoh 4 — rate plan nett + charge folio "++" (R41, R45; reservasi uji LIK-03):**
Deluxe rate plan nett Rp1.210.000/malam (2 malam, Senin–Rabu, tidak kena musim):

| Komponen | Hitungan | Jumlah |
|----------|----------|--------|
| 2 malam nett | 2 × Rp1.210.000 | Rp2.420.000 |
| Laundry | 1 × Rp50.000 | Rp50.000 |
| Minibar | 2 × Rp25.000 | Rp50.000 |
| Subtotal campuran (DPP efektif) | 2.000.000 (dipecah dari nett) + 100.000 | **Rp2.100.000** |
| Service charge 10% | 10% × 2.100.000 | **Rp210.000** |
| PBJT 10% | 10% × (2.100.000 + 210.000) | **Rp231.000** |
| **Total ditagih** | | **Rp2.541.000** |

Pemecahan mundur rate plan nett: 1.210.000 ÷ 1,21 = DPP 1.000.000, service 100.000,
PBJT 110.000 per malam. Jurnal saat invoice diposting:

| Akun | Debit | Kredit |
|------|------:|-------:|
| 11210010 Piutang Usaha | 2.541.000 | |
| Pendapatan kamar | | 2.000.000 |
| Pendapatan lain (laundry, minibar) | | 100.000 |
| 21220020 Hutang Service Charge | | 210.000 |
| 21220010 Hutang PBJT | | 231.000 |
| **Jumlah** | **2.541.000** | **2.541.000** |

**Contoh 5 — nett kena musim (R45):** akhir pekan +20% pada rate plan nett:
1.210.000 × 1,2 = **Rp1.452.000 nett** = DPP 1.200.000 + service 120.000 + PBJT 132.000.
Musim mengubah harga jual, pemecahan pajaknya mengikuti.

### 9.5 Di Luar Cakupan (bagian ini)

- Night audit (penguncian tanggal charge) — Pertemuan 5; R40 bisa berlaku penuh nanti.
- Penyetoran PBJT ke pemda dan pembagian service charge ke karyawan (jurnal lanjutan).
- DP / uang muka dan pembayaran parsial — Pertemuan 5.
- Faktur pajak PPN — PBJT adalah pajak daerah, bukan PPN.

### 9.6 Kriteria Selesai (bagian ini)

- [x] Ringkasan reservasi menampilkan Subtotal (DPP), Service, PBJT, Total — dan untuk
      rate plan nett pecahannya tetap muncul terpisah (cocok Rp2.541.000 di Contoh 4;
      terverifikasi di instance, 15 Des 2026).
- [x] Invoice dari tombol Buat Invoice berisi satu baris per malam + satu baris per charge,
      dengan pajak dari `account.tax` (service memengaruhi dasar PBJT).
- [x] Jurnal invoice seimbang dan cocok dengan hitungan manual sampai rupiah — dibuktikan
      di `docs/akuntansi/lik-03.md`.
- [x] Invoice kedua (setelah charge susulan) hanya berisi charge baru — R43 teruji di
      instance (INV/2026/00002 = 1 baris minibar, 60.500) dan unit test.
- [x] Charge di reservasi Dibatalkan/No-show ditolak; baris yang sudah ditagih tidak bisa
      diubah/dihapus; hapus charge oleh non-Manager ditolak — R37–R39 teruji.
- [x] Seluruh unit test folio/pajak hijau: `0 failed, 0 error(s) of 163 tests`
      (15 Des 2026), termasuk `test_folio_invoice.py`.

## 10. Pembayaran, Korporat & Night Audit (Pertemuan 5 — LIK-04, varian A: Denda Late Check-out)

### 10.1 Tujuan

Uang yang datang sebelum tagihan (**DP**) adalah kewajiban, bukan pendapatan:
tercatat sebagai kredit ke akun Piutang tamu (outstanding credit) lalu dijodohkan
(rekonsiliasi) dengan invoice — tanpa jurnal baru. Tamu korporat ditagihkan ke
**perusahaan**, bukan ke tamu. **Night audit** menutup satu hari bisnis secara
berurutan, menandai no-show otomatis, menyimpan snapshot statistik
(okupansi/ADR/RevPAR), dan mengunci folio. **Varian A**: tamu yang pulang lewat
jam check-out dikenakan denda otomatis — ≤ 3 jam 50% tarif malam terakhir,
lebih dari 3 jam 100% — masuk folio kategori Late Check-out dan ikut pajak "++".

### 10.2 Data yang Dikelola

| Entitas | Isi penting |
|---------|-------------|
| `res.company` (diperluas) | `hotel_dp_percent` (bawaan 30%), `hotel_checkout_hour` (bawaan 12.00), `hotel_late_checkout_product_id` (produk denda berpajak "++"), `hotel_audit_date` (hari bisnis terakhir) |
| `account.payment` (diperluas) | `hotel_reservation_id` — pembayaran tertaut reservasi |
| `hotel.reservation` (diperluas) | `dp_amount`, `dp_due`, `amount_paid`, `amount_due`, `payment_state` (Belum Bayar/Sebagian/Lunas), `corporate_id`, `invoice_partner_id`, `payment_ids` |
| `hotel.night.audit` (baru) | satu record per hari bisnis yang ditutup: audit_date, snapshot statistik (kamar tersedia/terisi, pendapatan kamar, okupansi, ADR, RevPAR), no_show_marked |
| `product.product` (data) | "Denda Late Check-out" — pajaknya menentukan pajak denda (R40) |

### 10.3 Aturan Bisnis (R46–R56, lanjutan R37–R45)

1. **R46 — DP dibulatkan ke atas ke ribuan**: `dp = ceil(hotel_dp_percent% ×
   grand_total / 1000) × 1000`, di-cap di grand total; `dp_due = dp − dibayar`
   (min 0).
2. **R47 — DP bukan pendapatan**: pembayaran reservasi dicatat sebagai
   pembayaran pelanggan (`account.payment`); Odoo mengkredit akun Piutang
   tamu (outstanding credit). Rekonsiliasi ke invoice via
   `js_assign_outstanding_line` — tanpa jurnal baru.
3. **R48 — Pending menjadi Confirmed otomatis**: pembayaran pertama yang
   diposting mengubah reservasi Pending menjadi Confirmed.
4. **R49 — Pembayaran atas nama pihak ditagih**: partner pembayaran wajib
   sama dengan `invoice_partner_id` — tamu biasa, atau perusahaan untuk
   reservasi korporat. Pembayaran posted terikat reservasi tidak boleh
   dihapus (pakai refund); refund mengurangi `amount_paid`.
5. **R50 — Tamu korporat ditagihkan ke perusahaan**: `corporate_id` wajib
   kontak bertipe Perusahaan dan tidak boleh sama dengan tamu;
   `invoice_partner_id` = perusahaan; invoice dan piutangnya atas nama
   perusahaan.
6. **R51 — Check-out dengan sisa tagihan diizinkan** tetapi dicatat di
   riwayat ("Check-out dengan sisa tagihan …") dan muncul sebagai
   pengecualian night audit. Untuk tamu pribadi ini sinyal resepsionis
   lupa menagih.
7. **R52 — Night audit berurutan**: menolak tanggal yang belum terjadi;
   hari berikutnya yang boleh ditutup hanya `hotel_audit_date + 1`; satu
   hari bisnis hanya bisa ditutup satu kali (constraint unik tanggal +
   perusahaan).
8. **R53 — Tutup hari menolak tamu belum check-out** (status Check-in
   dengan tanggal check-out ≤ hari audit), lalu menandai semua calon
   no-show (Pending/Confirmed, check-in ≤ hari audit) menjadi **No-show** —
   stok kamar malam tersebut kembali tersedia.
9. **R54 — Snapshot statistik + kunci folio**: setiap Tutup Hari menyimpan
   okupansi, ADR, RevPAR, pendapatan kamar (sebelum service & PBJT) ke
   record audit, dan menyetel `hotel_audit_date` — folio bertanggal hari
   itu atau sebelumnya terkunci: tidak bisa ditambah, diubah, atau dihapus.
   Charge terlambat dicatat dengan tanggal hari ini.
10. **R55 — Varian A, denda late check-out**: check-out lewat jam
    `hotel_checkout_hour` pada tanggal check-out dikenakan denda otomatis
    (charge folio kategori Late Check-out, dibuat sebelum status pindah):
    telat ≤ 3 jam = 50% tarif malam terakhir; > 3 jam (termasuk pulang
    keesokan hari) = 100%. Pajak denda mengikuti produk denda ("++").
11. **R56 — Charge no-show**: reservasi yang saat night audit **baru
    berubah** menjadi No-show dikenakan charge **1 malam** sesuai tarif
    malam pertama reservasi (baris malam tanggal check-in — ikut
    override/musim dan rate plan nett). Charge dibuat sebelum status
    berubah (R37), kategori folio "Denda No-show", pajak dari produk
    denda ("++"); reservasi yang sudah No-show manual sebelum audit
    tidak di-charge ulang. Kelebihan DP tamu tampak sebagai kredit
    piutang — pengembaliannya manual oleh Akuntansi.

Rumus KPI (R54): okupansi = terisi ÷ tersedia × 100%; ADR = pendapatan
kamar ÷ terisi; RevPAR = pendapatan kamar ÷ tersedia. Kamar tersedia =
kamar aktif yang bukan Perbaikan/Diblokir (per perusahaan); kamar terisi =
jumlah malam pada tanggal itu dari reservasi Check-in/Check-out.

### 10.4 Contoh Angka

**Contoh 6 — DP & rekonsiliasi:** total Rp1.718.200 ("++", Pertemuan 4).
DP 30% = 515.460 → **Rp516.000**. Tamu transfer 516.000 (Pending →
Confirmed), Buat Invoice → sisa invoice **Rp1.202.200**; pelunasan
1.202.200. Saldo piutang tamu kembali 0.

**Contoh 7 — night audit 2 hari:** hotel 3 kamar (1 Perbaikan → tersedia
2), malam 15 Des terisi 1 kamar @600.000: okupansi 50%, ADR 600.000,
RevPAR 300.000. Audit 15 Des hanya boleh setelah 14 Des ditutup.

**Contoh 8 — denda late check-out (varian A):** tarif malam terakhir
Rp600.000, jam check-out 12.00. Pulang 15.00 (tepat 3 jam) → denda
**Rp300.000** (50%); pulang 15.01 → **Rp600.000** (100%); pulang besok
pagi → 100%. Denda 300.000 kena pajak "++": + service 30.000 + PBJT
33.000 = **Rp363.000** masuk tagihan.

### 10.5 Di Luar Cakupan (bagian ini)

- Pembayaran pelunasan di luar invoice reservasi (setor PBJT ke pemda,
  bagi service charge ke karyawan) — jurnal lanjutan dicatat manual.
- Statistik operasional per malam vs jurnal akuntansi saat invoice terbit
  (Des/Jan gap) — tidak dibangun posting tagihan harian; keputusan desain
  dijelaskan ke klien.
- Termin pembayaran & limit kredit korporat (Net 30, aging) — memakai
  fitur akuntansi Odoo apa adanya, tidak dikustomisasi.
- Channel manager / OTA — materi tambahan Pertemuan 5, tidak dalam cakupan
  modul.

### 10.6 Kriteria Selesai (bagian ini)

- [x] DP dibulatkan & di-cap: 30% × 1.718.200 → Rp516.000
      (`test_dp_dibulatkan_ke_ribuan`), cap di grand total
      (`test_dp_cap_di_grand_total`).
- [x] Pembayaran pertama mengubah Pending → Confirmed
      (`test_pembayaran_pertama_mengonfirmasi_pending`); invoice setelah DP
      bersisa Rp1.202.200 dan terstatus partial
      (`test_invoice_setelah_dp_sisa_benar`); pembayaran pasca-invoice
      langsung terjodohkan (`test_pembayaran_setelah_invoice_auto_jodoh`).
- [x] Invoice korporat atas nama perusahaan; checkout dengan sisa dicatat
      di riwayat; pembayaran wajib pihak ditagih
      (`tests/test_corporate.py`, 9 test).
- [x] Night audit berurutan, tolak tamu belum check-out, no-show otomatis
      + stok lepas, snapshot KPI cocok hitungan manual, folio terkunci
      (`tests/test_night_audit.py`, 13 test).
- [x] Varian A: kasus batas tepat 3 jam = 50%, tepat jam batas = tanpa
      denda, > 3 jam = 100%, pajak dari produk, denda ikut invoice
      (`tests/test_late_checkout.py`, 8 test).
- [x] Seluruh suite hijau: `0 failed, 0 error(s) of 205 tests`
      (16 Des 2026).
