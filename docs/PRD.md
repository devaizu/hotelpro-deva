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
| **Akuntansi** | Tagihan & pajak (fase berikutnya) | Membaca reservasi, kamar, dan tarif | Mengubah data operasional |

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

- Pembayaran, folio → invoice, jurnal, pajak "++" (service charge + PBJT) — Pertemuan 4.
- DP, tamu korporat, night audit — Pertemuan 5.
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
