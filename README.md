# hotelpro-deva

Modul HotelPro — Odoo 18 Community. Catatan lingkungan dan perintah yang dipakai di repo ini.

## Lingkungan

| Komponen | Keterangan |
| --- | --- |
| Sistem Operasi | Windows 11 Single Language Version 23H2 |
| Processor | 12th Gen Intel(R) Core(TM) i7-12700H 2.30 GHz |
| RAM | 16 GB |
| Odoo | 18.0 Community (image `odoo:18.0`) |
| Database | PostgreSQL 16 (image `postgres:16`) |

## Menjalankan Odoo (Docker)

Setelah `docker-compose.yml` dibuat, jalankan:

```bash
docker compose up -d
```

Contoh keluaran:

```text
[+] up 33/33
 ✔ Image odoo:18.0           Pulled    50.8s
 ✔ Image postgres:16         Pulled    24.2s
 ✔ Volume hotelpro_odoo-data Created   0.0s
 ✔ Network hotelpro_default  Created   0.0s
 ✔ Volume hotelpro_db-data   Created   0.0s
 ✔ Container hotelpro-db-1   Started   0.5s
 ✔ Container hotelpro-odoo-1 Started   0.7s
```

Aplikasi berjalan di <http://localhost:8069>.

## Update modul `hotel`

Setelah ada perubahan kode di `addons/hotel`, perbarui modulnya:

```bash
docker compose run --rm odoo odoo -d hotelpro -u hotel --stop-after-init
```

> Ganti `hotelpro` dengan nama database kerja kamu.
>
> **Catatan (sejak Pertemuan 4):** modul `hotel` kini bergantung pada `account`
> (invoice & jurnal). Di database yang sudah lama terinstal, perbarui dengan
> `-i account,hotel` sekali agar dependensi barunya ikut terinstal; database
> baru tidak perlu karena `-i hotel` otomatis memasang `account`.

## Menjalankan unit test

Test dijalankan di **database uji tersendiri** (`hotelpro-test`), bukan database kerja, supaya data latihan tetap bersih.

```bash
docker compose run --rm odoo odoo -d hotelpro-test -i hotel \
  --test-tags /hotel --stop-after-init --log-level=test
```

> Di Windows Git Bash, `/hotel` bisa berubah menjadi path Windows
> (`C:/Program Files/Git/hotel`) sehingga tag test tidak dikenali.
> Jalankan dari PowerShell, atau awali dengan `MSYS_NO_PATHCONV=1`.

Cara membaca hasilnya di log:

- Cari baris `FAIL` atau `ERROR`.
  - `FAIL` = hasil tidak sesuai harapan.
  - `ERROR` = test-nya sendiri rusak (misalnya salah nama field).
- Kalau semua lulus, Odoo mencetak ringkasan jumlah test tanpa kegagalan, misalnya:

```text
0 failed, 0 error(s) of 119 tests when loading database 'hotelpro-test'
```
