# 03 — System Flow

Alur bisnis end-to-end, ditulis sebagai langkah bernomor. Diagram visual ada di `04-flowchart.md`.

## A. Alur Setup Data Awal (sekali, oleh Manajer)

1. Manajer membuat **tipe kamar** (`hotel.room.type`): nama, kode, kapasitas bawaan, kapasitas maksimal, tarif dasar per malam, biaya tamu tambahan dewasa/anak. Contoh: Superior, Deluxe, Suite.
2. Manajer membuat **rate plan** (`hotel.rate.plan`) per tipe kamar: "Room Only", "Dengan Sarapan", dsb. Satu rate plan ditandai **default** per tipe kamar.
3. Manajer membuat **musim tarif** (`hotel.rate.season`) di bawah rate plan: rentang tanggal, hari dalam minggu yang berlaku, penyesuaian (+20% akhir pekan, atau tarif tetap Rp900.000 untuk Natal–Tahun Baru), prioritas.
4. Manajer membuat **override** (`hotel.rate.override`) untuk tanggal khusus, mis. malam tahun baru Rp1.200.000.
5. Manajer mendaftarkan **kamar fisik** (`hotel.room`): nomor, lantai, tipe kamar, status awal Tersedia/Bersih.

## B. Alur Pemesanan (Resepsionis)

1. Tamu datang/menelepon memesan **tipe kamar** (bukan nomor kamar) untuk rentang tanggal.
2. Resepsionis membuat `hotel.reservation`: pilih tamu (`res.partner`), tipe kamar, tanggal check-in/check-out, jumlah dewasa & anak.
3. **Rate plan terisi otomatis** dengan default tipe kamar tersebut; resepsionis boleh mengganti.
4. Backend membuat **baris malam** (`hotel.reservation.night`) sebanyak jumlah malam: satu baris per tanggal, dari tanggal check-in sampai sehari sebelum check-out (tanggal check-out **bukan** malam).
5. Backend menghitung tarif tiap malam dengan urutan: **override > musim prioritas tertinggi > tarif dasar rate plan**. Tarif yang sudah tertulis tidak berubah lagi, kecuali tipe kamar/rate plan reservasi diganti.
6. Backend **mengecek stok per tipe kamar per malam** — jumlah reservasi pemegang stok (Confirmed/Check-in/Check-out) tiap malam tidak boleh melebihi kamar yang bisa dijual; baris tipe kamar dikunci `SELECT … FOR UPDATE` dulu agar dua permintaan bersamaan tidak sama-sama lolos (Pertemuan 3).
7. Backend menampilkan **total** = jumlah tarif semua malam + biaya tamu tambahan.
8. Reservasi lahir dengan status **Pending**. Stok kamar dapat ditahan sementara (hold) sampai batas waktu.

## C. Alur Konfirmasi

1. Setelah kesepakatan (mis. DP diterima), resepsionis menekan **Konfirmasi**.
2. Backend mengecek status harus `pending`, **mengunci baris tipe kamar (`FOR UPDATE`)**, menghitung ulang stok semua malam reservasi, lalu memindahkan ke **Confirmed** hanya bila stok cukup — bila tidak, konfirmasi ditolak dengan pesan "Tipe kamar penuh …" (Pertemuan 3). Stok kamar terpakai oleh status Confirmed, Check-in, dan Check-out.

## D. Alur Check-in

1. Tamu datang di tanggal check-in.
2. Resepsionis menekan **Check-in**.
3. Backend menolak jika status bukan `confirmed` **atau kamar fisik belum ditetapkan** — pesan berbahasa Indonesia. Kamar fisik wajib sudah ada paling lambat saat ini.
4. Resepsionis memilih **kamar fisik** milik tipe kamar reservasi (dicek constraint).
5. Backend memindahkan status ke **Check-in** dan mengubah kamar menjadi **Terisi**.

## E. Alur Housekeeping (berjalan paralel)

1. Saat check-out, kamar berubah **Kotor**.
2. Housekeeping mengubah status: Kotor → Sedang Dibersihkan → Inspeksi → Bersih.
3. Kamar **Rusak/Perbaikan** tidak boleh dijual (tidak dapat ditetapkan ke reservasi).

## F. Alur Check-out

1. Tamu selesai menginap, resepsionis menekan **Check-out**.
2. Backend mengecek status harus `check_in`, lalu memindahkan ke **Check-out**.
3. Kamar fisik berubah **Kotor** (pemicu alur housekeeping).
4. Reservasi dengan status Check-out **tidak bisa diubah tanggalnya** — malamnya sudah tertagih; dan tidak ada jalur kembali ke Check-in.
5. Selama menginap, charge tambahan terkumpul di **folio**. Tombol **Buat Invoice** menjadikan malam + charge yang belum ditagih menjadi invoice (`account.move` out_invoice) yang langsung diposting menjadi **jurnal akuntansi** — pajak "++" (service lalu PBJT) dihitung mesin pajak Odoo (Pertemuan 4, R37–R45).

## G. Alur Pembatalan / No-show

1. **Batal**: hanya dari Pending atau Confirmed, sebelum check-in. Stok dilepas.
2. **No-show**: tamu tidak datang sampai batas waktu; hanya dari Pending atau Confirmed. Stok dilepas.
3. Keduanya adalah status akhir — tidak ada jalur keluar.

## H. Alur Night Audit (Pertemuan 5)

1. Petugas malam membuka **Night Audit**, memilih tanggal hari bisnis, dan melihat pengecualian: calon no-show, belum check-out, checkout belum lunas, kamar kotor.
2. **Tutup Hari** menolak tanggal belum terjadi, tidak berurutan (hanya audit terakhir + 1), atau ada tamu belum check-out.
3. Lolos: calon no-show otomatis menjadi No-show (stok lepas), snapshot okupansi/ADR/RevPAR tersimpan, `hotel_audit_date` perusahaan diset — folio bertanggal ≤ hari itu terkunci (charge terlambat memakai tanggal hari ini).

## I. Pengecekan yang Berlaku di Semua Alur

Setiap tombol aksi memanggil pengecekan `_assert_state((...status_sah...), '<NamaAksi>')` di backend sebelum mengubah status. Perpindahan selain daftar di `04-flowchart.md` **ditolak dengan pesan berbahasa Indonesia** — termasuk kalau dipicu lewat API Flutter.

Selain status, **aksi ubah reservasi** (perpanjang tanggal, ganti tipe kamar, tetapkan kamar fisik) juga melewati pengecekan stok dan pemakaian kamar ganda di model — dengan penguncian database — sehingga overbooking tidak bisa lahir dari jalur edit maupun API (aturan R29–R36, `08-business-rules.md`).
