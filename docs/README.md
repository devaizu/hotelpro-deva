# Dokumentasi Sistem HotelPro

Dokumentasi teknis untuk pengembangan sistem HotelPro — sistem manajemen hotel berbasis **Odoo 18 Community** dengan backend web (Odoo) dan mobile client (Flutter).

## Daftar Dokumen

| No | Dokumen | Isi |
|----|---------|-----|
| 01 | [System Overview](01-system-overview.md) | Gambaran besar arsitektur: Odoo sebagai backend, web frontend, Flutter client |
| 02 | [User Role & Permission](02-user-role-permission.md) | Peran pengguna, grup akses Odoo, matriks hak akses |
| 03 | [System Flow](03-system-flow.md) | Alur bisnis end-to-end dari pemesanan sampai check-out |
| 04 | [Flowchart](04-flowchart.md) | Flowchart proses dan diagram status reservasi (Mermaid) |
| 05 | [Database Schema](05-database-schema.md) | Skripsi tabel per model: field, tipe, relasi, constraint |
| 06 | [ERD](06-erd.md) | Entity Relationship Diagram beserta cardinality |
| 07 | [API Endpoints](07-api-endpoints.md) | Endpoint JSON-RPC/XML-RPC Odoo untuk client Flutter |
| 08 | [Business Rules](08-business-rules.md) | Semua aturan bisnis bernomor + contoh angka + kriteria uji |
| 09 | [Flutter Development](09-flutter-development.md) | Panduan membangun client Flutter yang terhubung ke Odoo |
| 10 | [System Usage](10-system-usage.md) | Manual pemakaian per peran + skenario uji manual |

## Sumber Referensi

- `docs/meet/meet01.md` — Konsep ERP, kerangka PRD, siklus kerja
- `docs/meet/meet02/` — Istilah hotel, siklus status, peta model, varian aturan (LIK-01)
- `docs/meet/meet03/` — Anti double booking & pengujian unit (bacaan + LIK-02)
- `docs/uji/anti-double-booking.md` — Skenario uji ketersediaan (LIK-02)
- `docs/uji/reservasi.md` — Hasil uji fitur reservasi & varian LIK-01
- `CLAUDE.md` — Aturan rumah project

## Prinsip Desain (tidak bisa ditawar)

1. Odoo 18 Community, Python 3.12. Modul custom di `addons/`.
2. Label UI dan pesan error dalam **Bahasa Indonesia**.
3. Aturan bisnis (validasi, hitungan) di **model** (constraint/method), bukan di view atau JavaScript.
4. Uang Rupiah memakai field **Monetary**, bukan Float.
5. Setiap aturan bisnis baru wajib punya test di `addons/<modul>/tests/`.
6. Modul bawaan Odoo tidak diedit; diperluas dengan `_inherit`.
