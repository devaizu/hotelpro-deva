# 01 — System Overview

## 1. Tujuan Sistem

HotelPro adalah sistem manajemen hotel (Property Management System) untuk hotel skala menengah — acuan: **Hotel Jago Yogyakarta, 24 kamar, 3 tipe**. Sistem menyatukan proses bisnis hotel dalam **satu basis data**: reservasi, kamar, tarif, sampai akibat akuntansinya. Nilai jual utamanya bukan pencatatan reservasi (CRUD), melainkan **keterhubungan**: satu transaksi hotel mengalir otomatis ke invoice, jurnal akuntansi, dan pajak.

## 2. Arsitektur

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Web Frontend   │     │  Mobile Client  │     │  Admin/Backoffice│
│  (Odoo Web UI)  │     │    (Flutter)    │     │  (Odoo Web UI)  │
│  Resepsionis,   │     │  Resepsionis &  │     │  Manajer,       │
│  Housekeeping   │     │  Tamu/Staf      │     │  Akuntansi      │
└────────┬────────┘     └────────┬────────┘     └────────┬────────┘
         │      HTTP/RPC         │      JSON-RPC         │
         └──────────────┬────────┴───────────────────────┘
                        ▼
              ┌───────────────────┐
              │   Odoo 18 Server  │
              │  ┌─────────────┐  │
              │  │ Modul hotel │  │  ← addons/hotel (custom)
              │  │ (ORM+Logic) │  │    model, constraint, method
              │  └─────────────┘  │
              │  account, mail,   │  ← modul bawaan (via _inherit)
              │  contacts, web    │
              └─────────┬─────────┘
                        ▼
              ┌───────────────────┐
              │    PostgreSQL     │
              └───────────────────┘
```

Tiga lapisan:

| Lapisan | Teknologi | Tanggung jawab |
|---------|-----------|----------------|
| **Backend** | Odoo 18 Community + Python 3.12, modul `addons/hotel` | Semua aturan bisnis: model, constraint, sequence, security, perhitungan tarif, pergerakan status |
| **Web Frontend** | Odoo Web Client (XML view: form, list, kalender) | Layar operasional resepsionis, housekeeping, manajer, akuntansi |
| **Mobile Client** | Flutter | Antarmuka ringkas untuk operasional harian & pemesanan, berkomunikasi lewat JSON-RPC |

## 3. Prinsip Pembagian Tanggung Jawab

Aturan yang **harus selalu benar** hidup di backend (model), karena data bisa masuk dari banyak pintu — form web, impor, API Flutter, skrip. Kalau aturan hanya di form, pintu lain lolos. Konsekuensinya:

- **Backend**: constraint `@api.constrains`, method aksi (`action_confirm`, `action_check_in`, dst.), sequence nomor reservasi, perhitungan tarif per malam, hak akses per grup.
- **Frontend (web maupun Flutter)**: hanya tampilan dan kenyamanan — tombol boleh disembunyikan sesuai status, tetapi pengecekan sesungguhnya ada di method backend. Tombol tersembunyi tidak boleh jadi satu-satunya penghalang; aksi tetap bisa dipanggil lewat API, jadi method wajib menolak sendiri.

## 4. Ruang Lingkup Saat Ini

**Sudah masuk cakupan (Pertemuan 1–2):**
- Tipe kamar, kamar fisik, rate plan, musim tarif, override per tanggal
- Reservasi beserta baris malam (harga per malam)
- Siklus status reservasi 6 status dengan aksi yang sah

**Belum masuk cakupan (mengikuti pertemuan berikutnya):**
- Pembayaran, invoice, pajak (Pertemuan 4)
- Ketersediaan kamar lintas reservasi / anti-overbooking (Pertemuan 3)
- Integrasi channel manager / OTA

## 5. Lingkungan

| Komponen | Nilai |
|----------|-------|
| Odoo | 18 Community |
| Python | 3.12 |
| Database | PostgreSQL |
| Modul custom | `addons/hotel` |
| Bahasa UI | Indonesia |
| Mata uang | IDR (Rupiah), field Monetary |
| Infra lokal | Docker Compose (`docker-compose.yml` di root) |
