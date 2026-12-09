# 05 — Database Schema

Skema tabel yang dibangun ORM Odoo. Semua uang bertipe **Monetary** dengan `currency_id` (IDR). Tabel dibuat otomatis oleh Odoo dari definisi model — yang ditulis di kode adalah class Python, bukan DDL.

## 1. hotel.room.type — Tipe Kamar

Kategori yang dijual. Tamu memesan tipe, bukan nomor kamar.

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK otomatis |
| name | `name` | Char | Nama tipe, wajib. "Superior", "Deluxe", "Suite" |
| code | `code` | Char | Kode singkat, unik. "SUP", "DLX" |
| base_capacity | `base_occupancy` | Integer | Kapasitas bawaan (tanpa biaya tambahan) |
| max_capacity | `max_occupancy` | Integer | Kapasitas maksimal tamu |
| base_rate | `base_rate` | Monetary | Tarif dasar per malam |
| extra_adult_charge | `extra_adult_charge` | Monetary | Biaya per dewasa tambahan / malam |
| extra_child_charge | `extra_child_charge` | Monetary | Biaya per anak tambahan / malam |

Relasi keluar: `room_ids` (One2many → hotel.room), `rate_plan_ids` (One2many → hotel.rate.plan).

Constraint: `max_occupancy >= base_occupancy >= 1`.

## 2. hotel.room — Kamar Fisik

Nomor kamar nyata: 101, 102, 201.

| Kolom | Field Odoo | Tipe | Keterangan |
|-------|-----------|------|------------|
| id | — | integer | PK |
| name | `name` | Char | Nomor kamar, unik. "101" |
| floor | `floor` | Integer | Lantai |
| room_type_id | `room_type_id` | Many2one → hotel.room.type | Wajib; satu kamar milik satu tipe |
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

Aturan penting:
- `rate` yang sudah ada **tidak berubah** walau tarif musiman diubah kemudian — kecuali tipe kamar atau rate plan reservasi diganti (maka baris malam dihitung ulang).
- Malam yang sudah ditagihkan **tidak boleh dihapus**.
- Tanggal `date` unik per reservasi.

## 8. Model Bawaan Odoo yang Dipakai

| Model | Peran |
|-------|-------|
| `res.partner` | Tamu |
| `res.users` | Staf (resepsionis, housekeeping, dll.) |
| `ir.sequence` | Penomoran reservasi |
| `res.groups` / `ir.model.access` | Hak akses |
| `account.move` | (fase berikutnya) invoice hasil check-out |
