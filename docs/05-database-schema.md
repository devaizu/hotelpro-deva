# 05 — Database Schema

Skema tabel yang dibangun ORM Odoo. Semua uang bertipe **Monetary** dengan `currency_id` (IDR). Tabel dibuat otomatis oleh Odoo dari definisi model — yang ditulis di kode adalah class Python, bukan DDL.

## 1. hotel.room.type — Tipe Kamar

Kategori yang dijual. Tamu memesan tipe, bukan nomor kamar.

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK otomatis |
| company_id | `company_id` | Many2one → res.company | Hotel pemilik tipe kamar (KPI dihitung per perusahaan) |
| name | `name` | Char | Nama tipe, wajib. "Superior", "Deluxe", "Suite" |
| code | `code` | Char | Kode singkat, unik. "SUP", "DLX" |
| base_capacity | `base_occupancy` | Integer | Kapasitas bawaan (tanpa biaya tambahan) |
| max_capacity | `max_occupancy` | Integer | Kapasitas maksimal tamu |
| base_rate | `base_rate` | Monetary | Tarif dasar per malam |
| extra_adult_charge | `extra_adult_charge` | Monetary | Biaya per dewasa tambahan / malam |
| extra_child_charge | `extra_child_charge` | Monetary | Biaya per anak tambahan / malam |
| product_id | `product_id` | Many2one → product.product | Produk kamar — menentukan akun pendapatan saat malam ditagih lewat Buat Invoice (wajib diisi sebelum invoicing) |

Relasi keluar: `room_ids` (One2many → hotel.room), `rate_plan_ids` (One2many → hotel.rate.plan).

Constraint: `max_occupancy >= base_occupancy >= 1`.

## 2. hotel.room — Kamar Fisik

Nomor kamar nyata: 101, 102, 201.

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| name | `name` | Char | Nomor kamar, unik. "101" |
| floor | `floor` | Integer | Lantai |
| room_type_id | `room_type_id` | Many2one → hotel.room.type | Wajib; satu kamar milik satu tipe (tipe memakai `company_id` per hotel) |
| room_status | `room_status` | Selection | `available` Tersedia / `occupied` Terisi / `maintenance` Perbaikan / `blocked` Diblokir |
| housekeeping_status | `housekeeping_status` | Selection | `clean` Bersih / `dirty` Kotor / `cleaning` Sedang Dibersihkan / `inspection` Inspeksi / `broken` Rusak |

Aturan: kamar `maintenance`/`blocked` tidak boleh dijual (tidak dapat ditetapkan ke reservasi).

## 3. hotel.rate.plan — Paket Harga

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| name | `name` | Char | "Room Only", "Dengan Sarapan" |
| room_type_id | `room_type_id` | Many2one → hotel.room.type | Wajib; rate plan milik satu tipe kamar |
| meal_package | `meal_package` | Selection | `none` / `breakfast` / `half_board` / `full_board` |
| base_rate | `base_rate` | Monetary | Tarif dasar paket |
| is_default | `is_default` | Boolean | Satu default per tipe kamar (constraint) |
| is_net_price | `is_net_price` | Boolean | **Varian A (LIK-03)**: tarif sudah termasuk service charge + PBJT; sistem memecah mundur DPP = tarif ÷ (1 + pajak gabungan). Constraint: wajib memakai pajak `price_include` |
| tax_ids | `tax_ids` | Many2many → account.tax | Pajak malam (mesin pajak Odoo), default Service Charge 10% lalu PBJT 10% — tarif di record, bukan di kode |

Relasi: `season_ids` (One2many → hotel.rate.season), `override_ids` terkait via tanggal (lihat §4).

## 4. hotel.rate.season — Tarif Musiman

Aturan yang mengubah tarif dasar pada rentang tanggal tertentu.

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| rate_plan_id | `rate_plan_id` | Many2one → hotel.rate.plan | Wajib |
| name | `name` | Char | "Akhir Pekan", "Natal–Tahun Baru" |
| date_start | `date_start` | Date | Awal berlaku (inklusif) |
| date_end | `date_end` | Date | Akhir berlaku (inklusif) |
| monday..sunday | `monday` … `sunday` | Boolean (7 kolom) | Hari berlaku; tak ada yang dicentang = tiap hari |
| adjustment_type | `adjustment_type` | Selection | `percent` persen / `fixed` tarif tetap |
| percent_value | `percent_value` | Float | +20 (persen), hanya untuk `percent` |
| fixed_rate | `fixed_rate` | Monetary | 900000 (tetap), hanya untuk `fixed` |
| priority | `priority` | Integer | Prioritas bila >1 musim aktif; tertinggi menang |

Constraint: `date_end >= date_start`.

## 5. hotel.rate.override — Override per Tanggal

Tarif khusus satu tanggal; mengalahkan musiman dan tarif dasar.

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| rate_plan_id | `rate_plan_id` | Many2one → hotel.rate.plan | Wajib |
| date | `date` | Date | Tanggal override |
| fixed_rate | `fixed_rate` | Monetary | Tarif tetap pada tanggal itu |

Constraint: unik per (rate_plan_id, date).

## 6. hotel.reservation — Reservasi

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| name | `name` | Char | Nomor reservasi, otomatis dari **ir.sequence** (mis. RES/2026/0001) |
| partner_id | `partner_id` | Many2one → res.partner | Tamu (model kontak bawaan Odoo) |
| room_type_id | `room_type_id` | Many2one → hotel.room.type | Wajib |
| rate_plan_id | `rate_plan_id` | Many2one → hotel.rate.plan | Wajib; default terisi otomatis dari tipe kamar; harus milik tipe kamar |
| room_id | `room_id` | Many2one → hotel.room | Boleh kosong sampai check-in; harus milik tipe kamar |
| check_in | `check_in` | Date | |
| check_out | `check_out` | Date | |
| adults | `adults` | Integer | Minimal 1 |
| children | `children` | Integer | Boleh 0 |
| state | `state` | Selection | `pending` / `confirmed` / `check_in` / `checked_out` / `cancelled` / `no_show` |
| night_ids | `night_ids` | One2many → hotel.reservation.night | Baris malam |
| total_amount | `total_amount` | Monetary | Computed/store: Σ tarif malam + biaya tamu tambahan |

## 7. hotel.reservation.night — Baris Malam

Satu baris per malam. **Kenapa per malam**: tarif bisa beda tiap malam (akhir pekan, musim liburan); menyimpan hanya "total" membuat angka tidak bisa dijelaskan ke tamu dan sebagian malam tidak bisa ditagih.

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| reservation_id | `reservation_id` | Many2one → hotel.reservation | Wajib; ondelete restrict |
| date | `date` | Date | Tanggal malam (check-in s/d sehari sebelum check-out) |
| rate | `rate` | Monetary | Tarif malam itu, **sudah final** |
| rate_source | `rate_source` | Selection | Asal tarif: `override` / `season` / `base` — untuk audit |
| invoiced | `invoiced` | Boolean | Diisi True oleh tombol Buat Invoice; malam yang sudah ditagih tidak boleh diubah/dihapus |

Aturan penting:
- `rate` yang sudah ada **tidak berubah** walau tarif musiman diubah kemudian — kecuali tipe kamar atau rate plan reservasi diganti (maka baris malam dihitung ulang).
- Malam yang sudah ditagihkan **tidak boleh dihapus**.
- Tanggal `date` unik per reservasi.

## 8. hotel.folio.line — Baris Folio (Charge Tambahan)

Tagihan di luar tarif malam (laundry, minibar, restoran, early check-in, late check-out, kerusakan) selama tamu menginap (Pertemuan 4).

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| reservation_id | `reservation_id` | Many2one → hotel.reservation | Wajib; ondelete restrict. Hanya reservasi terbuka (Pending/Confirmed/Check-in) — R37 |
| date | `date` | Date | Tanggal charge; default hari ini |
| category | `category` | Selection | `laundry` / `minibar` / `restaurant` / `early_checkin` / `late_checkout` / `no_show` / `damage` / `other` |
| product_id | `product_id` | Many2one → product.product | Wajib; produk menentukan akun pendapatan **dan** pajak baris ini |
| quantity | `quantity` | Float | Qty, wajib > 0 |
| price_unit | `price_unit` | Monetary | Harga satuan, tidak boleh negatif |
| amount | `amount` | Monetary | Computed/store: Qty × Harga Satuan (DPP sebelum pajak) |
| tax_ids | `tax_ids` | Many2many → account.tax | Computed/store: pajak penjualan produk — tidak diketik manual (R40) |
| invoiced | `invoiced` | Boolean | Ditandai oleh Buat Invoice; baris yang sudah ditagih tidak boleh diubah/dihapus (R38) |

## 9. hotel.night.audit — Night Audit (Tutup Hari Bisnis)

Satu record per hari bisnis yang ditutup (Pertemuan 5).

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| audit_date | `audit_date` | Date | Hari bisnis yang ditutup; unik per (tanggal, perusahaan) |
| company_id | `company_id` | Many2one → res.company | Wajib |
| closed_at | `closed_at` | Datetime | Waktu dinding saat ditutup |
| no_show_marked | `no_show_marked` | Integer | Jumlah reservasi yang otomatis menjadi No-show |
| available_rooms | `available_rooms` | Integer | Snapshot: kamar aktif bukan Perbaikan/Diblokir (per perusahaan) |
| occupied_nights | `occupied_nights` | Integer | Snapshot: malam tanggal itu dari reservasi Check-in/Check-out |
| room_revenue | `room_revenue` | Monetary | Snapshot: tarif malam, sebelum service & PBJT |
| occupancy_rate / adr / revpar | computed snapshot | Float/Monetary | Okupansi (%), ADR, RevPAR hari itu |
| exception_*_count | computed | Integer | Calon no-show, belum check-out, checkout belum lunas, kamar kotor |

## 10. Model Bawaan Odoo yang Dipakai / Diperluas

| Model | Peran |
|-------|-------|
| `res.partner` | Tamu; juga perusahaan penagih (`is_company`) untuk reservasi korporat |
| `res.users` | Staf (resepsionis, housekeeping, dll.) |
| `res.company` (diperluas) | `hotel_dp_percent` (30%), `hotel_checkout_hour` (12.00), `hotel_late_checkout_product_id`, `hotel_audit_date` (hari bisnis terakhir — kunci folio) |
| `account.payment` (diperluas) | `hotel_reservation_id` — pembayaran reservasi; posting → Pending otomatis Confirmed + rekonsiliasi ke invoice |
| `ir.sequence` | Penomoran reservasi dan invoice |
| `res.groups` / `ir.model.access` | Hak akses (grup hotel meng-implikasi `base.group_user`) |
| `product.product` | Produk kamar & produk charge (laundry, minibar, **Denda Late Check-out**); pembawa pajak penjualan |
| `account.tax` | Mesin pajak Odoo — **Service Charge 10%** (urutan 1, `include_base_amount=True`) dan **PBJT 10%** (urutan 2); versi "Termasuk Harga" untuk rate plan nett |
| `account.account` | Kewajiban `21220010 Hutang PBJT`, `21220020 Hutang Service Charge` |
| `account.move` | Invoice hasil Buat Invoice (`out_invoice`); posting membentuk jurnal; rekonsiliasi DP via `js_assign_outstanding_line` |
| `mail.thread` (di `hotel.reservation`) | Riwayat: checkout dengan sisa tagihan, denda late check-out |
