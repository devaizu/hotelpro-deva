# 06 — ERD (Entity Relationship Diagram)

Diagram Mermaid `erDiagram`. Cardinality: `||--o{` = one-to-many.

```mermaid
erDiagram
    HOTEL_ROOM_TYPE ||--o{ HOTEL_ROOM : "punya kamar fisik"
    HOTEL_ROOM_TYPE ||--o{ HOTEL_RATE_PLAN : "punya paket harga"
    HOTEL_RATE_PLAN ||--o{ HOTEL_RATE_SEASON : "punya musim"
    HOTEL_RATE_PLAN ||--o{ HOTEL_RATE_OVERRIDE : "punya override"
    HOTEL_ROOM_TYPE ||--o{ HOTEL_RESERVATION : "dipesan via"
    HOTEL_RATE_PLAN ||--o{ HOTEL_RESERVATION : "dipakai"
    HOTEL_ROOM |o--o{ HOTEL_RESERVATION : "ditetapkan pada (opsional)"
    HOTEL_RESERVATION ||--o{ HOTEL_RESERVATION_NIGHT : "punya malam"
    HOTEL_RESERVATION ||--o{ HOTEL_FOLIO_LINE : "punya charge folio"
    HOTEL_RESERVATION ||--o{ ACCOUNT_PAYMENT : "dibayar via"
    HOTEL_COMPANY ||--o{ HOTEL_NIGHT_AUDIT : "menutup hari"
    RES_PARTNER ||--o{ HOTEL_RESERVATION : "membuat sebagai tamu"

    HOTEL_ROOM_TYPE {
        int id PK
        char name "Superior/Deluxe/Suite"
        char code UK
        int base_occupancy "kapasitas bawaan"
        int max_occupancy "kapasitas maksimal"
        monetary base_rate "tarif dasar/malam"
        monetary extra_adult_charge
        monetary extra_child_charge
    }

    HOTEL_ROOM {
        int id PK
        char name "nomor kamar, unik"
        int floor
        int room_type_id FK
        selection room_status "available/occupied/maintenance/blocked"
        selection housekeeping_status "clean/dirty/cleaning/inspection/broken"
    }

    HOTEL_RATE_PLAN {
        int id PK
        char name "Room Only / Dengan Sarapan"
        int room_type_id FK
        selection meal_package
        monetary base_rate
        bool is_default "satu default per tipe"
        bool is_net_price "varian A: tarif sudah termasuk pajak"
        many2many tax_ids "pajak malam (account.tax)"
    }

    HOTEL_RATE_SEASON {
        int id PK
        int rate_plan_id FK
        char name "Akhir Pekan"
        date date_start
        date date_end
        char weekdays "batasan hari, kosong=tiap hari"
        selection adjustment_type "percent/fixed"
        float adjustment_value
        int priority "tertinggi menang"
    }

    HOTEL_RATE_OVERRIDE {
        int id PK
        int rate_plan_id FK
        date date "unik per rate plan"
        monetary fixed_rate "mengalahkan musim"
    }

    HOTEL_RESERVATION {
        int id PK
        char name "RES/2026/0001 dari sequence"
        int partner_id FK "tamu"
        int corporate_id FK "perusahaan penagih (opsional)"
        int invoice_partner_id "computed: korporat atau tamu"
        int room_type_id FK
        int rate_plan_id FK "harus milik room_type"
        int room_id FK "opsional sampai check-in"
        date check_in
        date check_out
        int adults "min 1"
        int children
        selection state "pending/confirmed/check_in/checked_out/cancelled/no_show"
        selection payment_state "belum/sebagian/lunas"
        monetary dp_amount "DP ceil ke ribuan, cap total"
        monetary amount_paid "posted inbound - refund"
        monetary amount_due "grand_total - dibayar"
        monetary total_amount "computed"
    }

    HOTEL_NIGHT_AUDIT {
        int id PK
        date audit_date "unik per perusahaan"
        int company_id FK
        datetime closed_at
        int no_show_marked
        int available_rooms
        int occupied_nights
        monetary room_revenue "sebelum service & PBJT"
        float occupancy_rate
        monetary adr
        monetary revpar
    }

    ACCOUNT_PAYMENT {
        int id PK
        int hotel_reservation_id FK "pembayaran reservasi"
        int partner_id FK "= invoice_partner reservasi"
        monetary amount
        selection payment_type "inbound/refund outbound"
        selection state "in_process/paid (Odoo 18)"
    }

    HOTEL_RESERVATION_NIGHT {
        int id PK
        int reservation_id FK "ondelete restrict"
        date date "unik per reservasi"
        monetary rate "final, tidak berubah"
        selection rate_source "override/season/base"
        bool invoiced "ditandai Buat Invoice"
    }

    HOTEL_FOLIO_LINE {
        int id PK
        int reservation_id FK "harus reservasi terbuka (R37)"
        date date "tanggal charge"
        selection category "laundry/minibar/restaurant/dll"
        int product_id FK "akun pendapatan + pajak dari produk"
        float quantity "min 1"
        monetary price_unit "tidak negatif"
        monetary amount "qty x harga (DPP)"
        many2many tax_ids "computed dari produk (R40)"
        bool invoiced "sudah ditagih, tetap (R38)"
    }

    RES_PARTNER {
        int id PK
        char name "nama tamu"
    }
```

## Cara Membaca Relasi Kunci

1. **Tipe kamar → kamar fisik** (1:N): satu tipe punya banyak kamar nyata. Tamu memesan tipe; kamar fisik baru ditetapkan paling lambat saat check-in (karena itu relasinya opsional/o pada sisi reservasi).
2. **Tipe kamar → rate plan** (1:N): satu tipe bisa dijual dengan beberapa paket harga; satu di antaranya default.
3. **Rate plan → musim & override** (1:N): perubahan harga terhadap tarif dasar. Urutan kekuatan: **override > musim prioritas tertinggi > tarif dasar**.
4. **Reservasi → baris malam** (1:N): jumlah baris = jumlah malam (check-out tidak dihitung). Baris menyimpan tarif final per tanggal.
5. **res.partner → reservasi** (1:N): tamu memakai model kontak bawaan Odoo, tidak ada tabel tamu baru — satu data untuk semuanya (ERP).
6. **Reservasi → baris folio** (1:N): charge tambahan (minibar, laundry, …) selama menginap. Pajak baris diwarisi dari produknya (R40); baris yang sudah masuk invoice dikunci (R38).
7. **Baris malam + baris folio → invoice (`account.move`)**: tombol Buat Invoice menjadikan baris yang **belum** `invoiced` menjadi invoice — baris malam memakai pajak rate plan, baris folio pajak produknya (R43, R44).

## Jalan Nyata Antar-Entitas (bukan FK, tapi logika)

- `reservation.room_id.room_type_id` **harus sama** dengan `reservation.room_type_id` (constraint).
- `reservation.rate_plan_id.room_type_id` **harus sama** dengan `reservation.room_type_id` (constraint).
- Total tamu (`adults + children`) **≤** `room_type.max_occupancy`, dan `adults ≥ 1` (constraint).
- Jumlah baris malam **=** `check_out − check_in` (dalam hari) — sinkron oleh method backend.
