# 10 — System Usage

Manual pemakaian sistem untuk tiap peran, plus skenario uji manual. Mengacu pada aturan di `08-business-rules.md`.

## 1. Persiapan: Pasang Modul & Isi Data Awal

Dilakukan oleh **Manajer** (atau developer), sekali di awal:

1. Pastikan Odoo 18 berjalan (lokal: `docker-compose up`).
2. Pasang modul: Apps → Update Apps List → cari **Hotel** (`addons/hotel`) → Install.
3. Aktifkan Bahasa Indonesia di user (Preferences → Language) supaya label dan pesan tampil Indonesia.

### Data contoh minimal (untuk uji & demo):

| Langkah | Yang dibuat | Nilai contoh |
|---------|-------------|--------------|
| 1 | **Tipe kamar** (2 buah) | Superior: base 2 / max 2, dasar Rp450.000. Deluxe: base 2 / **max 4**, dasar Rp600.000, tamu tambahan dewasa Rp150.000 / anak Rp75.000 per malam |
| 2 | **Kamar fisik** (4 buah) | 101, 102 = Superior (lantai 1); 201, 202 = Deluxe (lantai 2). Status: Tersedia / Bersih |
| 3 | **Rate plan** | Deluxe "Room Only" Rp600.000, ditandai **default** |
| 4 | **Musim** | "Akhir Pekan": Jumat & Sabtu, +20% (adjustment percent 20), prioritas 10 |
| 5 | **Override** | 31 Desember, tarif tetap Rp1.200.000 |
| 6 | **Pajak** (`account.tax`, dibuat otomatis saat install) | Service Charge 10% (urutan 1, memengaruhi dasar PBJT) dan PBJT 10% (urutan 2) — plus versi "Termasuk Harga" untuk rate plan nett |
| 7 | **Rate plan nett** (varian A) | Deluxe "Room Only Nett" Rp1.210.000, `is_net_price` ✓, pajak versi Termasuk Harga |
| 8 | **Produk charge + kamar** | Tipe kamar diisi produk kamar; produk charge: Laundry Rp50.000, Minibar Rp25.000 (masing-masing berpajak "++") |
| 9 | **Konfigurasi hotel** (Pengaturan → Hotel) | Persentase DP 30%, jam check-out 12.00, produk Denda Late Check-out |

## 2. Alur Kerja per Peran

### Resepsionis — operasional harian

1. **Buat reservasi**: menu Hotel → Reservasi → New. Pilih tamu (`res.partner`; buat kontak baru bila tamu belum terdaftar), tipe kamar, tanggal. Rate plan terisi otomatis default — boleh diganti (harus milik tipe kamar yang sama).
2. Periksa **baris malam** yang muncul: satu baris per malam, tanggal check-out tidak ikut. Periksa tarif tiap baris: sesuai urutan override > musim > dasar.
3. Catat jumlah dewasa & anak. Total muncul otomatis.
4. **Konfirmasi** saat kesepakatan pasti (mis. DP).
5. **Check-in**: tetapkan kamar fisik (milik tipe reservasi, tidak Perbaikan/Diblokir), lalu klik Check-in. Tanpa kamar fisik, tombol ditolak dengan pesan Indonesia.
6. **Check-out** saat tamu pulang; kamar otomatis menjadi Kotor.
7. **Catat charge folio** selama tamu menginap (minibar, laundry, restoran): tab Folio di reservasi → tambah baris, pilih kategori & produk, qty, harga. Pajak terisi otomatis dari produk — jangan diketik manual. Charge hanya bisa untuk reservasi Pending/Confirmed/Check-in.
8. **Terima DP / pembayaran**: tombol **Catat Pembayaran** di reservasi (nilai bawaan sisa DP atau sisa tagihan). Reservasi Pending otomatis menjadi Confirmed saat pembayaran pertama diposting. Pembayaran dikunjungi refund bila uang dikembalikan.
9. **Tamu korporat**: isi field **Perusahaan** (kontak bertipe perusahaan, bukan tamu). Invoice otomatis atas nama perusahaan; tamu boleh check-out dengan sisa tagihan — sistem mencatatnya di riwayat.
10. Klik **Buat Invoice**: semua malam + charge yang belum ditagih menjadi invoice yang langsung diposting dan dijodohkan dengan pembayaran yang belum terpakai. Ingin menagih sebagian? Tagih dulu, charge susulan nanti masuk invoice berikutnya.
11. **Check-out telat**: lewat jam check-out hotel (bawaan 12.00), denda otomatis masuk folio — ≤ 3 jam 50% tarif malam terakhir, lebih 100%, berpajak "++".
12. Untuk pembatalan: **Batal** (Pending/Confirmed saja) atau **No-show** bila tamu tak datang.

### Night Audit — menutup hari bisnis

1. Buka menu **Night Audit** (grup Operasional) → New; isi tanggal hari bisnis (bisa berbeda dengan tanggal jam dinding — audit 17 Des bisa dikerjakan 01.00 tanggal 18).
2. Periksa daftar **Pengecualian** di form: calon no-show, belum check-out, check-out belum lunas, kamar kotor. Selesaikan yang bisa diselesaikan.
3. Klik **Tutup Hari**: tamu belum check-out ditolak dulu; calon no-show otomatis menjadi No-show (stok lepas); snapshot okupansi/ADR/RevPAR tersimpan; folio bertanggal ≤ hari itu **terkunci**.
4. Hari berikutnya hanya bisa ditutup setelah hari ini — hari bisnis tidak boleh dilompati.

### Housekeeping — kebersihan kamar

1. Buka daftar kamar; lihat kolom status housekeeping.
2. Kamar Kotor (baru saja check-out) → **Sedang Dibersihkan** saat mulai kerja.
3. Selesai → **Inspeksi**. Lolos → **Bersih**; tidak lolos → kembali Sedang Dibersihkan.
4. Ditemukan kerusakan → **Rusak**, lalu Manajer menjadwalkan **Perbaikan**. Kamar Perbaikan/Diblokir tidak dapat ditetapkan ke reservasi.

### Manajer — konfigurasi & pengawasan

1. Kelola tipe kamar, kamar, rate plan, musim, override (satu-satunya peran yang boleh mengubah tarif).
2. Blokir kamar (Diblokir) untuk keperluan khusus; buka blokir sebelum kamar boleh dijual lagi.
3. Pantau daftar reservasi per status; periksa baris malam bila tamu mempertanyakan rincian harga.

### Akuntansi — penagihan & pembukuan

1. Ringkasan reservasi menampilkan Subtotal (DPP), Service, PBJT, Total — untuk rate plan nett pecahannya tetap tampil terpisah (dipecah mundur).
2. Invoice hasil Buat Invoice sudah terposting otomatis; periksa jurnalnya: debit Piutang Usaha, kredit Pendapatan + Hutang Service Charge + Hutang PBJT — total harus seimbang.
3. Setoran PBJT ke pemda dan pembagian service charge ke karyawan dicatat manual oleh Akuntansi (di luar sistem ini).
4. Tidak mengubah data operasional reservasi — hanya membaca.

## 3. Skenario Uji Manual (kriteria selesai)

Catat hasil uji di `docs/uji/reservasi.md`. Skenario anti-double-booking dicatat di `docs/uji/anti-double-booking.md` (LIK-02); folio, pajak "++" dan jurnal (U15–U20) di `docs/akuntansi/lik-03.md` (LIK-03); pembayaran, korporat, night audit dan varian A dicatat di `docs/uji/pembayaran-night-audit.md` (LIK-04). Setiap baris "harus" bisa dibuktikan langsung di Odoo:

| # | Skenario | Hasil yang diharapkan |
|---|----------|----------------------|
| U1 | Reservasi Deluxe, Jumat–Minggu (2 malam), musim akhir pekan +20% | 2 baris malam @ Rp720.000, total Rp1.440.000 |
| U2 | Reservasi Kamis 30 Des–Sabtu 1 Jan Deluxe dengan override 31 Des & akhir pekan | Malam 1: Rp600.000 (dasar); Malam 2: Rp1.200.000 (override mengalahkan musim); total Rp1.800.000 |
| U3 | Klik Check-in pada reservasi masih Pending | Ditolak, pesan Bahasa Indonesia |
| U4 | Check-in reservasi Confirmed tanpa kamar fisik | Ditolak, pesan Bahasa Indonesia |
| U5 | Check-in Confirmed dengan kamar tipe berbeda (mis. Superior untuk reservasi Deluxe) | Ditolak oleh constraint |
| U6 | Reservasi 5 tamu di Superior (max 2) | Ditolak: melebihi kapasitas maksimal |
| U7 | Reservasi 3 dewasa di Deluxe (base 2, max 4) | Lolos; total = tarif malam + 1 × biaya dewasa tambahan per malam |
| U8 | Ubah musim "Akhir Pekan" jadi +50% setelah reservasi dibuat | Tarif baris malam reservasi lama **tetap** (tidak berubah) |
| U9 | Ganti rate plan reservasi yang belum check-in | Baris malam dihitung ulang sesuai rate plan baru |
| U10 | Check-out, lalu coba ubah tanggal check-in | Ditolak — malam sudah tertagih |
| U11 | Coba perpindahan tak sah (mis. Pending → Check-out langsung) | Ditolak dengan pesan Bahasa Indonesia |
| U12 | Coba hapus reservasi | Diblokir — gunakan Batal/No-show |
| U13 | Membuat 2 rate plan default untuk satu tipe kamar | Ditolak oleh constraint |
| U14 | Set kamar 201 Perbaikan, coba tetapkan ke reservasi | Ditolak — kamar perbaikan tidak dijual |
| U15 | Tambah minibar Rp25.000 ke reservasi Check-in, lalu Buat Invoice | Invoice berisi malam + minibar; total = subtotal + service 10% + PBJT 10% (pajak "++") |
| U16 | Tambah charge susulan, Buat Invoice lagi | Invoice kedua hanya berisi charge baru — tidak tertagih dua kali |
| U17 | Coba ubah/hapus baris yang sudah ditagih | Ditolak; hapus oleh non-Manager juga ditolak |
| U18 | Tambah charge ke reservasi Dibatalkan / No-show | Ditolak dengan pesan Bahasa Indonesia |
| U19 | Buat Invoice dengan rate plan nett Rp1.210.000 × 2 malam + laundry & minibar | Total Rp2.541.000; jurnal seimbang; service 210.000 & PBJT 231.000 tampil terpisah |
| U20 | Rate plan nett kena musim akhir pekan +20% | Harga jual jadi Rp1.452.000 nett; pemecahan pajak ikut menyesuaikan |

## 4. Tips Harian

- Nomor reservasi jangan diedit manual — di-generate sequence.
- Kalau total terlihat janggal, buka baris malam: kolom `rate_source` menjelaskan dari mana tarif tiap malam berasal (override / season / base).
- Pesan error memang berbahasa Indonesia dan spesifik — bacalah; itu bukan bug, itu constraint yang bekerja.
