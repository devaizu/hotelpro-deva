# 07 — API Endpoints

Client Flutter tidak berbicara ke database langsung; ia memakai API Odoo. Odoo 18 menyediakan **XML-RPC** dan **JSON-RPC**. Untuk Flutter disarankan **JSON-RPC** (teman baik dengan `dart:convert`, dan package `odoo_rpc` sudah membungkusnya).

Aturan besar: **tidak ada endpoint business-logic custom.** Semua aturan bisnis tetap dieksekusi backend lewat ORM dan method model — API hanya pintu masuk yang sama dengan form. Artinya constraint dan pengecekan status tetap berlaku untuk semua panggilan API.

## 1. Autentikasi

```
POST /web/session/authenticate
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "params": {
    "db": "hotelpro",
    "login": "resepsionis@hotel.local",
    "password": "••••••"
  }
}
```

Respons sukses membawa `session_id` (cookie) dan data user (uid, nama, peran/grup). Cookie dipakai untuk semua panggilan berikutnya.

- Logout: `POST /web/session/destroy`
- Pengecekan peran user: `call_kw res.users` → `has_group('hotel.group_reception')` dsb.

## 2. Konvensi call_kw

Semua operasi model memakai satu pola:

```
POST /jsonrpc
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [db, uid, password,
             "<model>", "<method>", <args_posisi>,
             <kwargs>]
  }
}
```

Ringkasan operasi standar ORM:

| Tujuan | method | args/kwargs kunci |
|--------|--------|-------------------|
| Baca data | `search_read` | domain, `fields`, `order`, `limit` |
| Hitung jumlah | `search_count` | domain |
| Buat | `create` | dict field |
| Ubah | `write` | [ids], dict field |
| Hapus | `unlink` | [ids] — untuk reservasi akan ditolak constraint |
| Baca satu record + relasi | `read` | [ids], fields |
| Method custom | langsung nama method | sesuai signature |

## 3. Endpoint Fungsional (peta method yang dipanggil)

### 3.1 Master data

| Kebutuhan Flutter | Model | Method |
|-------------------|-------|--------|
| Daftar tipe kamar | `hotel.room.type` | `search_read` — fields: name, code, base_occupancy, max_occupancy, base_rate, extra_adult_charge, extra_child_charge |
| Daftar kamar | `hotel.room` | `search_read` — filter domain `[('room_status','=','available')]` |
| Daftar rate plan per tipe | `hotel.rate.plan` | `search_read` — domain `[('room_type_id','=',<id>)]` |

### 3.2 Reservasi

| Kebutuhan | Model / Method | Catatan |
|-----------|----------------|---------|
| Buat reservasi | `hotel.reservation` → `create` | Backend otomatis: sequence nomor, baris malam, hitung tarif, status awal `pending` |
| Ubah data | `write` | Ditolak bila status tidak mengizinkan (mis. sudah check-out) |
| Daftar reservasi | `search_read` | Filter per status/tanggal; baca `night_ids` untuk rincian |
| Detail reservasi | `read` | termasuk One2many `night_ids` |
| Konfirmasi | `action_confirm` | Valid dari `pending`; lainnya ditolak pesan Indonesia |
| Check-in | `action_check_in` | Valid dari `confirmed` + `room_id` wajib terisi |
| Check-out | `action_check_out` | Valid dari `check_in` |
| Batalkan | `action_cancel` | Valid dari `pending`/`confirmed` |
| No-show | `action_no_show` | Valid dari `pending`/`confirmed` |

Contoh payload check-in:

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": ["hotelpro", 2, "APIKEY|PASSWORD",
             "hotel.reservation", "action_check_in",
             [[42]], {}]
  }
}
```

### 3.3 Kamar & housekeeping

| Kebutuhan | Model / Method |
|-----------|----------------|
| Tetapkan kamar fisik ke reservasi | `hotel.reservation` → `write` field `room_id` — constraint backend menolak bila kamar bukan milik tipe reservasi |
| Ubah status housekeeping | `hotel.room` → `write` field `housekeeping_status` |
| Daftar kamar per status | `hotel.room` → `search_read` dengan domain status |

### 3.4 Folio, charge & invoice (Pertemuan 4)

| Kebutuhan | Model / Method | Catatan |
|-----------|----------------|---------|
| Daftar charge folio | `hotel.folio.line` → `search_read` | domain `[('reservation_id','=',<id>)]`; baca `category`, `amount`, `tax_ids`, `invoiced` |
| Tambah charge | `hotel.folio.line` → `create` | Ditolak (R37) bila reservasi Dibatalkan/No-show; pajak diisi otomatis dari produk (R40) — client tidak mengirim `tax_ids` |
| Ubah charge | `write` | Ditolak (R38) bila sudah `invoiced` |
| Hapus charge | `unlink` | Ditolak kecuali Manager (R39); baris `invoiced` tidak bisa dihapus |
| Buat invoice | `hotel.reservation` → `action_create_invoice` | Valid dari Confirmed/Check-in/Check-out (R42); mengambil baris belum `invoiced`, membuat `account.move` `out_invoice`, posting → jurnal (R44); panggilan berikutnya hanya baris baru (R43) |

Contoh payload tambah charge folio:

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": ["hotelpro", 2, "APIKEY|PASSWORD",
             "hotel.folio.line", "create",
             [{"reservation_id": 42, "date": "2026-12-17",
               "category": "minibar", "product_id": 7,
               "quantity": 2, "price_unit": 25000}], {}]
  }
}
```

### 3.5 Pembayaran & night audit (Pertemuan 5)

| Kebutuhan | Model / Method | Catatan |
|-----------|----------------|---------|
| Catat pembayaran | `account.payment` → `create` + `action_post` | `hotel_reservation_id` wajib; partner = `invoice_partner_id` reservasi (R49); posting → Pending otomatis Confirmed (R48) + rekonsiliasi ke invoice (R47) |
| Baca status bayar | `hotel.reservation` → `read` | fields: `dp_amount`, `dp_due`, `amount_paid`, `amount_due`, `payment_state` |
| Reservasi korporat | `hotel.reservation` → `create/write` field `corporate_id` | Wajib kontak `is_company`, bukan tamu (R50); invoice otomatis ke perusahaan |
| Daftar pengecualian hari | `hotel.night.audit` → `read` | fields `exception_no_show_count`, `exception_not_out_count`, `exception_unpaid_count`, `exception_dirty_count` |
| Tutup hari bisnis | `hotel.night.audit` → `create` + `action_close` | Validasi R52–R53 di method: tolak tanggal belum terjadi/tidak berurutan/tamu belum check-out; no-show otomatis; snapshot KPI; folio ≤ hari audit terkunci (R54) |
| Riwayat audit | `hotel.night.audit` → `search_read` | Snapshot okupansi/ADR/RevPAR per hari |

## 4. Format Error

Error ORM Odoo tiba sebagai `rpc_error` JSON-RPC. `data.message` berisi pesan `ValidationError` berbahasa Indonesia — Flutter menampilkan pesan itu apa adanya (jangan diparsing/diterjemahkan ulang di client), contoh:

- `Tanggal check-out harus setelah check-in.`
- `Check-in hanya boleh dari status Confirmed.`
- `Kamar fisik wajib ditetapkan sebelum check-in.`
- `Jumlah tamu melebihi kapasitas maksimal tipe kamar.`
- `Charge hanya boleh ditambahkan ke reservasi berstatus Pending, Confirmed, atau Check-in.`
- `Baris folio yang sudah ditagih tidak boleh diubah.`
- `Hanya Manager yang boleh menghapus charge folio.`
- `Semua baris RES/2026/0001 sudah ditagih. Tidak ada baris baru untuk diinvoice.`
- `Tanggal 2026-12-18 belum terjadi. Night audit hanya bisa menutup hari yang sudah berlalu atau hari ini.`
- `Hari bisnis harus ditutup berurutan. Audit terakhir 2026-12-14; hari berikutnya yang boleh ditutup hanya 2026-12-15.`
- `Masih ada tamu belum check-out: RES/2026/0040. Check-out-kan atau perpanjang dulu sebelum menutup hari.`
- `Tanggal 2026-12-14 sudah ditutup night audit. Charge terlambat dicatat dengan tanggal hari ini.`
- `Produk Denda Late Check-out belum diisi di konfigurasi hotel — wajib diisi agar denda berpajak dengan benar.`

Client **tidak boleh** membuat duplikat validasi ini — backend adalah sumber kebenaran; client hanya menampilkan.

## 5. Hal yang Sengaja Tidak Ada di API

- Endpoint yang melompati model (SQL langsung, RPC `execute` bebas) — tidak dibuka.
- Validasi bisnis di client sebagai pengganti backend — dilarang; data bisa masuk lewat pintu lain.
- Endpoint anonim — semua panggilan butuh sesi terautentikasi dan hak akses grup berlaku.

## 6. XML-RPC (alternatif)

Setara JSON-RPC, berguna untuk skrip Python:

```python
import xmlrpc.client
url = "http://localhost:8069"
db, user, key = "hotelpro", "resepsionis@hotel.local", "••••"
common = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common")
uid = common.authenticate(db, user, key, {})
models = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/object")
models.execute_kw(db, uid, key, "hotel.reservation", "search_read",
                  [[["state", "=", "pending"]]],
                  {"fields": ["name", "partner_id", "check_in", "check_out", "total_amount"]})
```
