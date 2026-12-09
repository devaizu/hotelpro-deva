# 02 — User Role & Permission

## 1. Peran Pengguna

Empat peran operasional hotel (dari PRD kelas):

| Peran | Bahasa kerja harian | Kebutuhan sistem |
|-------|--------------------|------------------|
| **Resepsionis** | Menerima pesanan, check-in, check-out | Buat/ubah reservasi, konfirmasi, check-in (tetapkan kamar fisik), check-out, batalkan, no-show |
| **Housekeeping** | Membersihkan, inspeksi kamar | Ubah status housekeeping kamar (Bersih/Kotor/Sedang Dibersihkan/Inspeksi/Rusak), lihat daftar kamar |
| **Manajer** | Pengawasan & konfigurasi tarif | Semua akses: kelola tipe kamar, kamar, rate plan, musim, override; lihat semua reservasi & laporan |
| **Akuntansi** | Tagihan, jurnal, pajak | Lihat reservasi terkonfirmasi/check-out untuk penagihan (fase berikutnya), tidak mengubah data reservasi operasional |

## 2. Implementasi di Odoo

Grup akses dibuat sebagai `res.groups` di modul `hotel` (`security/hotel_security.xml`), berjenjang supaya grup atas mewarisi grup bawah (`implied_ids`):

```
hotel.group_housekeeping
        └─► hotel.group_reception          (implies housekeeping)
                └─► hotel.group_manager    (implies reception + housekeeping)
                    + hotel.group_account  (diberikan terpisah ke staf akuntansi)
```

- Setiap user memakai `res.users.groups` bawaan Odoo; tidak ada mekanisme login custom.
- Login Flutter memakai akun user Odoo yang sama (lihat `07-api-endpoints.md`) — hak akses backend tetap berlaku untuk panggilan API, karena dicek di ORM, bukan di form.

## 3. Matriks Hak Akses per Model

Legenda: **R** = read, **W** = write, **C** = create, **D** = unlink.

### hotel.room.type / hotel.rate.plan / hotel.rate.season / hotel.rate.override

| Grup | R | W | C | D | Catatan |
|------|---|---|---|---|---------|
| Resepsionis | ✔ | ✖ | ✖ | ✖ | Hanya membaca tarif saat buat reservasi |
| Housekeeping | ✖ | ✖ | ✖ | ✖ | |
| Manajer | ✔ | ✔ | ✔ | ✔ | Satu-satunya yang boleh mengubah tarif |
| Akuntansi | ✔ | ✖ | ✖ | ✖ | Perlu harga untuk penagihan |

### hotel.room

| Grup | R | W | C | D | Catatan |
|------|---|---|---|---|---------|
| Resepsionis | ✔ | ✔* | ✖ | ✖ | *Hanya status kamar & kamar fisik pada reservasi; tidak boleh menghapus kamar |
| Housekeeping | ✔ | ✔* | ✖ | ✖ | *Hanya kolom `housekeeping_status` |
| Manajer | ✔ | ✔ | ✔ | ✔ | |
| Akuntansi | ✖ | ✖ | ✖ | ✖ | |

### hotel.reservation / hotel.reservation.night

| Grup | R | W | C | D | Catatan |
|------|---|---|---|---|---------|
| Resepsionis | ✔ | ✔ | ✔ | ✖* | *Unlink diblokir lewat constraint: reservasi tidak boleh dihapus, gunakan Batalkan/No-show |
| Housekeeping | ✔** | ✖ | ✖ | ✖ | **Read-only ditambahkan untuk tampilan Room Plan (nama tamu & check-out); tetap tidak bisa menulis |
| Manajer | ✔ | ✔ | ✔ | ✔ | Penghapusan tetap lolos constraint bisnis (malam tertagih tidak boleh dihapus) |
| Akuntansi | ✔ | ✖ | ✖ | ✖ | |

## 4. Record Rules (bukan sekadar access right)

Selain hak per model, ada aturan tingkat record:

1. **Housekeeping hanya melihat kamar milik hotel/lantai yang ditugaskan** (jika multi-property dipakai; untuk satu properti tidak diperlukan).
2. **Baris malam (`hotel.reservation.night`) tidak pernah diedit langsung** oleh grup mana pun dari UI — hanya ditulis oleh method backend (`_sync_nights`). Access right semua grup: read saja; create/write/unlink hanya untuk user sistem di dalam method (dilakukan dengan `sudo()` di dalam method yang sudah lolos pengecekan status).
3. **Aksi status bukan masalah permission, tapi masalah aturan bisnis** — grup apa pun yang punya tombol tetap ditolak method backend bila perpindahan status tidak sah (mis. Check-in dari Pending). Pesan penolakan berbahasa Indonesia.

## 5. Manajemen Pengguna & Ganti Password

- **Menu Hotel → Konfigurasi → Pengguna** (grup *Manajer Hotel*): master data `res.users` bawaan Odoo — create, update (edit/nonaktifkan), delete memakai mekanisme ORM bawaan, tanpa model custom dan tanpa menyentuh core.
- **Ganti password**:
  - *Oleh user sendiri*: preferensi bawaan Odoo (menu pengguna → Preferensi → Change Password).
  - *Oleh Manajer atas user mana pun*: tombol **Ganti Password** di form pengguna membuka wizard `hotel.change.password.wizard` (minimal 4 karakter; hak dicek di method — hanya grup Manajer Hotel).
- **Syarat teknis bawaan Odoo** untuk CRUD user: grup bawaan **Akses Hak Akses** (`base.group_erp_manager`) dan **Manajer Kontak** (`base.group_partner_manager`, karena membuat user otomatis membuat kontak). User `admin` (Manajer Hotel) memenuhi keduanya; berikan kedua grup ini ke user manajer tambahan.

## 6. Prinsip yang Dijaga

- Permission **tidak menggantikan validasi**: akses boleh ≠ aksi sah. Keduanya berlaku berlapis.
- Tidak ada pengecekan hak di view sebagai satu-satunya penghalang; `ir.model.access` dan record rule di backend yang memutuskan.
- Semua grup didefinisikan di data XML dengan `category_name` "Hotel", supaya rapi di form konfigurasi user Odoo.
