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
| R15 | Kamar fisik berstatus Perbaikan/Diblokir tidak boleh ditetapkan ke reservasi. | constraint |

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

## Kesalahan AI yang Sering Muncul (daftar periksa saat review)

Ketika meninjau kode (pun dari Claude), pastikan tidak ada ini:

1. Jumlah malam dihitung **termasuk** tanggal check-out (kelebihan 1 malam) — melanggar R1.
2. Tarif dihitung ulang **setiap** kali reservasi disimpan sehingga harga yang sudah disepakati berubah diam-diam — melanggar R5.
3. Pengecekan status hanya di tombol view (`invisible`), tidak di method — melanggar R17.
4. Constraint kapasitas memakai kapasitas **bawaan** alih-alih **maksimal** — melanggar R11.
5. Field uang memakai Float — melanggar R24.

## Kriteria Selesai (dapat diuji tangan di Odoo)

- Reservasi Jumat–Minggu Deluxe menghasilkan **2 baris malam @720.000** (total 1.440.000).
- Check-in dari Pending **ditolak** dengan pesan berbahasa Indonesia.
- Check-in tanpa kamar fisik **ditolak**.
- Mengubah musim tarif **tidak mengubah** tarif baris malam reservasi lama.
- Tamu melebihi kapasitas maksimal **ditolak**; tamu = kapasitas maksimal **lolos** (dengan biaya tambahan di atas kapasitas bawaan).
