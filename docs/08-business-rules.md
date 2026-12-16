# 08 — Business Rules

Semua aturan bisnis, bernomor, bisa dibuktikan benar/salah, dan **masing-masing wajib punya test** di `addons/hotel/tests/`. Aturan hidup di model (constraint/method), bukan di view/JavaScript/client.

## Kelompok 1 — Hitungan Malam

| # | Aturan | Tempat pengecekan |
|---|--------|-------------------|
| R1 | Malam = tanggal check-in s/d sehari sebelum check-out. Tanggal check-out **tidak** dihitung malam. Menginap 10–12 Desember = 2 malam (10 dan 11 Des). | method `_sync_nights` |
| R2 | Jumlah baris `hotel.reservation.night` harus tepat = `check_out − check_in` (dalam hari). | method + constraint |

## Kelompok 2 — Penentuan Tarif

| # | Aturan |
|---|--------|
| R3 | Prioritas tarif satu malam: **override > musim prioritas tertinggi > tarif dasar rate plan**. |
| R4 | Tarif musiman hanya berlaku pada tanggal dalam rentang musim **dan** (bila diisi) pada hari-minggu yang cocok. |
| R5 | Tarif baris malam yang sudah ada **tidak berubah** walau tarif musiman/override diubah kemudian — kecuali tipe kamar atau rate plan reservasi diganti (maka baris malam dihitung ulang). |
| R6 | Total reservasi = Σ tarif semua malam + biaya tamu tambahan. |
| R7 | Biaya tamu tambahan berlaku untuk tamu di atas kapasitas **bawaan** (bukan maksimal) — dewasa pakai tarif dewasa tambahan, anak pakai tarif anak tambahan. |
| R8 | Malam yang sudah ditagihkan tidak boleh dihapus. |

### Contoh Angka 1 (wajib lulus sebagai test)

Deluxe Room Only, tarif dasar Rp600.000. Musim "Akhir Pekan" +20% untuk Jumat & Sabtu. Override 31 Desember Rp1.200.000. Menginap Kamis 30 Des s/d Sabtu 1 Jan (2 malam):

| Malam | Penentu | Tarif |
|-------|---------|-------|
| Kamis 30 Des | tanpa override, bukan akhir pekan → tarif dasar | Rp600.000 |
| Jumat 31 Des | ada override → musim kalah | Rp1.200.000 |
| **Total** | | **Rp1.800.000** |

### Contoh Angka 2

Deluxe 600.000, akhir pekan +20%, menginap Jumat–Minggu (2 malam, Jumat & Sabtu): 720.000 + 720.000 = **Rp1.440.000**.

## Kelompok 3 — Constraint Data Reservasi

| # | Aturan | Constraint |
|---|--------|------------|
| R9 | `check_out` > `check_in`. Minimal menginap 1 malam. | `@api.constrains('check_in','check_out')` |
| R10 | Jumlah dewasa minimal 1. | constraint |
| R11 | Total tamu (dewasa + anak) ≤ kapasitas **maksimal** tipe kamar — bukan kapasitas bawaan, supaya tamu tambahan yang sah tidak ikut ditolak. | constraint |
| R12 | Kamar fisik yang dipilih harus milik tipe kamar reservasi. | constraint |
| R13 | Rate plan harus milik tipe kamar reservasi. | constraint |
| R14 | Satu rate plan default per tipe kamar. | constraint di hotel.rate.plan |
| R15 | Kamar fisik berstatus Perbaikan/Diblokir tidak boleh ditetapkan ke reservasi. Kamar **Rusak** tidak boleh ditetapkan untuk reservasi yang check-in-nya hari ini atau sudah lewat; reservasi masa depan masih boleh (asumsi perbaikan selesai sebelum tamu datang). | constraint |

## Kelompok 4 — Siklus Status

| # | Aturan |
|---|--------|
| R16 | Status hanya bergerak lewat tombol aksi: **Konfirmasi, Check-in, Check-out, Batal, No-show**. Daftar lengkap perpindahan sah ada di `04-flowchart.md`. |
| R17 | Setiap aksi mengecek status awal di **method** (`_assert_state`), bukan hanya menyembunyikan tombol di view — panggilan API harus sama ditolaknya. |
| R18 | Check-in hanya dari **Confirmed** dan wajib kamar fisik sudah ditetapkan. |
| R19 | Check-out hanya dari **Check-in**; setelahnya kamar menjadi Kotor dan tanggal reservasi tidak boleh diubah lagi. |
| R20 | Batal/No-show hanya dari **Pending atau Confirmed**. Keduanya status akhir: tidak ada jalur keluar. |
| R21 | Reservasi **Pending tidak boleh ditagih** (relevan saat modul invoice hadir). |
| R22 | Reservasi tidak dihapus (unlink) — gunakan Batal/No-show. |

## Kelompok 5 — Data Master

| # | Aturan |
|---|--------|
| R23 | Nomor reservasi di-generate `ir.sequence`, tidak pernah diinput manual. |
| R24 | Uang selalu Monetary (IDR); tidak ada Float untuk uang. |
| R25 | Field uang dan status **tidak dihitung/dicek di client** — client Flutter hanya menampilkan hasil backend. |

## Kelompok 6 — Aturan Varian LIK-01

| # | Varian | Aturan |
|---|--------|--------|
| R26 | **A** | Reservasi yang mencakup malam Sabtu (salah satu malam jatuh hari Sabtu) wajib minimal 2 malam. |
| R27 | **B** | Anak di bawah 6 tahun **gratis** dan tidak dihitung sebagai tamu tambahan berbayar; anak 6–12 tahun dikenakan biaya tambahan anak; di atas 12 tahun diinput sebagai dewasa. Kapasitas maksimal tetap menghitung semua tamu termasuk anak gratis. |
| R28 | **C** | Menginap 7 malam atau lebih mendapat **diskon 10% dari jumlah tarif kamar saja** — biaya tamu tamu tambahan tidak didiskon. Diskon tampil sebagai field `discount_amount` terpisah di total. |

## Kelompok 7 — Ketersediaan & Anti-Double-Booking (Pertemuan 3)

Aturan induk: **jumlah reservasi yang memegang stok (Confirmed, Check-in, Check-out) untuk satu tipe kamar pada satu malam tidak boleh melebihi jumlah kamar yang bisa dijual pada malam itu.**

| # | Aturan |
|---|--------|
| R29 | Stok dihitung **per tipe kamar per malam**: satu malam satu tipe hanya boleh terjual sebanyak kamar yang bisa dijual malam itu. |
| R30 | Satu **kamar fisik** tidak boleh ditetapkan ke dua reservasi yang malamnya beririsan. |
| R31 | Kamar berstatus **Perbaikan/Diblokir**, dan kamar yang **ditutup (closure)** pada rentang tanggal tertentu, tidak dihitung sebagai stok yang bisa dijual pada malam-malam tersebut. Penutupan dicatat di `hotel.room.closure` (kamar + rentang tanggal); malam terakhir penutupan termasuk tanggal `date_to`. |
| R32 | Status yang **tidak memegang stok**: Dibatalkan, No-show, dan Pending yang hold-nya sudah kedaluwarsa — reservasi pada tanggal yang sama tetap boleh dibuat. |
| R33 | Partisi tanggal terhadap reservasi pemegang stok yang sudah ada (contoh ada 10–12 Des): sepenuhnya sebelum (7–9) **boleh** · menempel di depan (8–10) **boleh** · beririsan di depan (9–11) **ditolak** · sama persis (10–12) **ditolak** · di dalam (10–11) **ditolak** · beririsan di belakang (11–13) **ditolak** · menempel di belakang (12–14) **boleh** · sepenuhnya sesudah (13–15) **boleh**. Batas kritis: perbandingan memakai **`<` bukan `<=`** — check-out pagi, check-in berikutnya siang. |
| R34 | **Aksi ubah wajib dicek sama dengan buat baru**: memperpanjang tanggal atau mengganti tipe kamar tidak boleh melahirkan overbooking. Hanya **malam yang baru diminta** yang dicek, supaya reservasi tidak bentrok dengan dirinya sendiri. |
| R35 | Pengecekan stok hidup di **model** dengan **penguncian database** `SELECT … FOR UPDATE` pada baris tipe kamar sebelum menghitung stok — mencegah race condition dua permintaan bersamaan untuk kamar terakhir. Pengecekan di form/onchange **tidak memadai** karena hanya server yang bisa mengunci database. |
| R36 | Skenario varian LIK-01 ikut dicek terhadap stok — mis. varian A: perpanjangan yang membuat reservasi mencakup malam Sabtu tetap wajib minimal 2 malam **dan** tidak boleh menabrak stok malam yang ditambahkan. |

## Kelompok 8 — Folio, Pajak "++" & Invoice (Pertemuan 4, LIK-03 varian A)

| # | Aturan |
|---|--------|
| R37 | Charge folio hanya bisa ditambahkan ke reservasi berstatus **Pending, Confirmed, atau Check-in** — bukan Dibatalkan/No-show. |
| R38 | Baris (malam maupun folio) yang sudah masuk invoice (`invoiced=True`) **tidak boleh diubah atau dihapus** — invoice yang sudah terbit tidak berubah diam-diam. |
| R39 | Hanya **Manager** boleh menghapus charge folio yang belum ditagih. |
| R40 | Pajak baris folio dan baris malam **diambil dari pajak produk/rate plan** (`account.tax`), tidak diketik manual dan tidak ditulis sebagai angka di kode Python. |
| R41 | Urutan pajak "++": **service charge dihitung dulu**, PBJT dihitung dari harga + service charge (total pungutan 21%, bukan 20%). Diatur lewat urutan `account.tax` dengan `include_base_amount` pada service charge. |
| R42 | Tombol **Buat Invoice** menolak reservasi berstatus Pending, Dibatalkan, atau No-show. |
| R43 | **Anti tagihan ganda**: Buat Invoice hanya mengambil baris malam + folio yang **belum** `invoiced`, lalu menandai semuanya `invoiced=True`; invoice berikutnya hanya berisi baris baru (minibar susulan → invoice kedua berisi minibar saja). |
| R44 | Invoice diposting (`action_post`) dan jurnalnya **seimbang**: debit Piutang Usaha = total ditagih; kredit Pendapatan produk, Hutang Service Charge, Hutang PBJT. |
| R45 | **Varian A — harga nett**: rate plan `is_net_price` dijual dengan tarif yang **sudah termasuk** service + PBJT; sistem memecah mundur DPP = tarif ÷ (1 + pajak gabungan), wajib memakai pajak `price_include`. Musim tetap mengubah harga jual; pemecahan pajaknya mengikuti. |

### Contoh Angka 3 (wajib lulus sebagai test)

Rate plan nett Rp1.210.000/malam × 2 malam + laundry 50.000 + minibar 2×25.000:

| Komponen | Hitungan | Jumlah |
|----------|----------|--------|
| Subtotal campuran (DPP efektif) | 2.000.000 (dipecah dari nett) + 100.000 | Rp2.100.000 |
| Service charge 10% | 10% × 2.100.000 | Rp210.000 |
| PBJT 10% | 10% × (2.100.000 + 210.000) | Rp231.000 |
| **Total ditagih** | | **Rp2.541.000** |

Pemecahan mundur nett: 1.210.000 ÷ 1,21 = DPP 1.000.000 + service 100.000 + PBJT 110.000 per malam.

### Contoh Angka 5 (R56 — denda no-show)

Reservasi 15–17 Des, tarif malam pertama Rp600.000 (override 15 Des =
750.000 pada kasus lain → denda ikut 750.000). Saat audit 15 Des menandai
No-show: charge **1 malam saja** Rp600.000, kategori Denda No-show, pajak
"++" (+60.000 service +66.000 PBJT) → masuk tagihan **Rp726.000**. Reservasi
yang sudah No-show manual sebelum audit: tanpa charge baru.

## Kelompok 9 — Pembayaran, Korporat & Night Audit (Pertemuan 5, LIK-04 varian A)

| # | Aturan |
|---|--------|
| R46 | DP = `ceil(persen × grand total / 1000) × 1000` (persen per hotel, bawaan 30%), di-cap di grand total; `dp_due` = DP − dibayar (min 0). |
| R47 | DP bukan pendapatan: pembayaran reservasi mengkredit akun Piutang (outstanding credit), lalu dijodohkan dengan invoice via `js_assign_outstanding_line` — tanpa jurnal baru. |
| R48 | Pembayaran pertama yang diposting mengubah reservasi **Pending → Confirmed**. |
| R49 | Pembayaran wajib atas nama pihak ditagih (`invoice_partner_id`); refund (outbound) mengurangi `amount_paid`; pembayaran posted terikat reservasi tidak boleh dihapus. |
| R50 | Tamu korporat: `corporate_id` wajib kontak bertipe Perusahaan, tidak boleh sama dengan tamu; invoice & piutang atas nama perusahaan. |
| R51 | Check-out dengan sisa tagihan **diizinkan** (korporat) tetapi dicatat di riwayat dan muncul sebagai pengecualian night audit. |
| R52 | Night audit: tolak tanggal belum terjadi; hari berikutnya yang boleh ditutup hanya `hotel_audit_date + 1`; satu hari bisnis ditutup satu kali (constraint unik). |
| R53 | Tutup hari menolak tamu belum check-out; calon no-show (Pending/Confirmed, check-in ≤ hari audit) otomatis menjadi No-show — stok malam itu kembali tersedia. |
| R54 | Tutup hari menyimpan snapshot okupansi/ADR/RevPAR (pendapatan kamar sebelum service & PBJT) dan mengunci folio bertanggal ≤ hari audit; charge terlambat dicatat dengan tanggal hari ini. |
| R55 | **Varian A**: pulang lewat jam check-out hotel dikenakan denda otomatis (charge folio kategori Late Check-out, dibuat sebelum status berubah): ≤ 3 jam 50% tarif malam terakhir, > 3 jam 100%; pajak denda dari produk ("++", R40). |
| R56 | No-show saat night audit: reservasi yang **saat audit** baru berubah menjadi No-show di-charge **1 malam** sesuai tarif malam pertama (baris malam check-in — ikut override/musim/nett); charge sebelum status berubah (R37), kategori folio "Denda No-show", pajak dari produk ("++"); no-show manual sebelum audit tidak di-charge ulang; kelebihan DP = kredit piutang, refund manual Akuntansi. |

### Contoh Angka 4 (wajib lulus sebagai test)

Jam check-out 12.00, tarif malam terakhir Rp600.000: pulang 15.00 (tepat 3 jam)
→ denda **Rp300.000**; 15.01 → **Rp600.000**; tepat 12.00 atau sebelum → tanpa
denda. Denda 300.000 kena pajak "++" → +30.000 service +33.000 PBJT =
**Rp363.000** masuk tagihan.

## Kesalahan AI yang Sering Muncul (daftar periksa saat review)

Ketika meninjau kode (pun dari Claude), pastikan tidak ada ini:

1. Jumlah malam dihitung **termasuk** tanggal check-out (kelebihan 1 malam) — melanggar R1.
2. Tarif dihitung ulang **setiap** kali reservasi disimpan sehingga harga yang sudah disepakati berubah diam-diam — melanggar R5.
3. Pengecekan status hanya di tombol view (`invisible`), tidak di method — melanggar R17.
4. Constraint kapasitas memakai kapasitas **bawaan** alih-alih **maksimal** — melanggar R11.
5. Field uang memakai Float — melanggar R24.
6. DP/charge dicatat sebagai pendapatan langsung — service charge dan PBJT adalah **kewajiban** (Hutang Service Charge, Hutang PBJT), melanggar R44.
7. Pajak diketik manual di form atau ditulis sebagai angka di kode — melanggar R40.
8. Buat Invoice mengambil ulang baris yang sudah `invoiced` sehingga tamu tertagih dua kali — melanggar R43.
9. Rate plan nett ditambahkan pajak di atas tarif alih-alih dipecah mundur — melanggar R45.

## Kriteria Selesai (dapat diuji tangan di Odoo)

- Reservasi Jumat–Minggu Deluxe menghasilkan **2 baris malam @720.000** (total 1.440.000).
- Check-in dari Pending **ditolak** dengan pesan berbahasa Indonesia.
- Check-in tanpa kamar fisik **ditolak**.
- Mengubah musim tarif **tidak mengubah** tarif baris malam reservasi lama.
- Tamu melebihi kapasitas maksimal **ditolak**; tamu = kapasitas maksimal **lolos** (dengan biaya tambahan di atas kapasitas bawaan).
- Buat Invoice pada rate plan nett menghasilkan total **Rp2.541.000** (Contoh Angka 3), jurnal seimbang, service & PBJT tampil terpisah.
- Invoice kedua setelah minibar susulan hanya berisi minibar — tidak tertagih dua kali.
- Charge di reservasi Dibatalkan ditolak; baris yang sudah ditagih tidak bisa diubah/dihapus; hapus charge oleh non-Manager ditolak.
