# 04 — Flowchart

Diagram ditulis dalam Mermaid — tampil langsung di GitHub.

## 1. Diagram Status Reservasi

Enam status. **Panah yang tidak ada sama pentingnya** — tidak ada jalur dari Check-out kembali ke Check-in, tidak ada jalur keluar dari Dibatalkan/No-show.

```mermaid
stateDiagram-v2
    [*] --> Pending : Resepsionis buat reservasi
    Pending --> Confirmed : [Konfirmasi]
    Confirmed --> CheckIn : [Check-in] + kamar fisik wajib
    CheckIn --> CheckOut : [Check-out] kamar jadi Kotor
    Pending --> Dibatalkan : [Batal] sebelum check-in
    Confirmed --> Dibatalkan : [Batal] sebelum check-in
    Pending --> NoShow : [No-show] lewat batas waktu
    Confirmed --> NoShow : [No-show] lewat batas waktu
    Dibatalkan --> [*]
    NoShow --> [*]
    CheckOut --> [*]
```

Kontrak perpindahan status (satu-satunya yang sah):

| Dari | Aksi | Ke | Syarat backend |
|------|------|----|----------------|
| Pending | Konfirmasi | Confirmed | — |
| Confirmed | Check-in | Check-in | Kamar fisik sudah ditetapkan |
| Check-in | Check-out | Check-out | — |
| Pending / Confirmed | Batal | Dibatalkan | Sebelum check-in |
| Pending / Confirmed | No-show | No-show | Melewati batas waktu |

Semua perpindahan lain ditolak dengan pesan Bahasa Indonesia oleh method backend, apa pun pintunya (form, API, skrip).

## 2. Flowchart Proses Reservasi End-to-End

```mermaid
flowchart TD
    A[Tamu memesan tipe kamar] --> B[Resepsionis buat hotel.reservation]
    B --> C{Tanggal valid?<br/>check-out > check-in}
    C -- Tidak --> X1[Ditolak: pesan Bahasa Indonesia]
    X1 --> B
    C -- Ya --> D[Backend buat baris malam<br/>check-in s/d check-out minus 1]
    D --> E{Hitung tarif per malam}
    E --> E1{Ada override<br/>di tanggal itu?}
    E1 -- Ya --> F1[Pakai tarif override]
    E1 -- Tidak --> E2{Ada musim aktif<br/>di hari itu?}
    E2 -- Ya --> F2[Pakai musim<br/>prioritas tertinggi]
    E2 -- Tidak --> F3[Pakai tarif dasar rate plan]
    F1 --> G[Total = Σ tarif malam + biaya tamu tambahan]
    F2 --> G
    F3 --> G
    G --> G2{Stok tipe kamar cukup<br/>untuk semua malam?}
    G2 -- Tidak --> X2[Tolak: Tipe kamar penuh<br/>kunci FOR UPDATE di model]
    X2 --> B
    G2 -- Ya --> H[Status: Pending]
    H --> I{Konfirmasi?}
    I -- Batal --> Z1[Status: Dibatalkan, stok lepas]
    I -- No-show --> Z2[Status: No-show, stok lepas]
    I -- Ya --> J2{Stok masih cukup?<br/>hitung ulang + FOR UPDATE}
    J2 -- Tidak --> X2
    J2 -- Ya --> J[Status: Confirmed]
    J --> K{Tamu datang check-in?}
    K -- Tidak --> Z2
    K -- Ya --> L{Kamar fisik<br/>sudah ditetapkan?}
    L -- Tidak --> M[Tolak: pesan Bahasa Indonesia<br/>pilih kamar dulu]
    M --> N{Kamar milik tipe<br/>reservasi & tidak Perbaikan/Diblokir?}
    N -- Tidak --> O[Tolak: pesan Bahasa Indonesia]
    O --> N
    N -- Ya --> P[Status: Check-in, kamar Terisi]
    P --> Q[Tamu menginap]
    Q --> R[Check-out: status Check-out,<br/>kamar jadi Kotor]
    R --> S[Housekeeping: Kotor → Dibersihkan<br/>→ Inspeksi → Bersih]
    S --> T[Fase berikut: tagihan/invoice<br/>di luar cakupan Pertemuan 2]
```

## 3. Flowchart Penentuan Tarif Satu Malam

```mermaid
flowchart LR
    T[Tanggal 1 malam] --> O{Override untuk<br/>tanggal itu?}
    O -- Ya --> V1[Tarif override]
    O -- Tidak --> S{Musim aktif pada tanggal<br/>dan hari itu?}
    S -- Ya --> V2[Musim prioritas<br/>tertinggi]
    S -- Tidak --> V3[Tarif dasar rate plan]
```

Urutan ini bersifat mengalahkan: override mengalahkan musiman, musiman mengalahkan tarif dasar.

## 4. Flowchart Siklus Status Kamar (Housekeeping)

```mermaid
stateDiagram-v2
    [*] --> Bersih
    Bersih --> Kotor : setelah check-out tamu
    Kotor --> SedangDibersihkan : housekeeping mulai kerja
    SedangDibersihkan --> Inspeksi : selesai, menunggu cek
    Inspeksi --> Bersih : lolos inspeksi
    Inspeksi --> SedangDibersihkan : tidak lolos, ulangi
    Bersih --> Rusak : ditemukan kerusakan
    SedangDibersihkan --> Rusak : ditemukan kerusakan
    Rusak --> Perbaikan : dijadwalkan perbaikan
    Perbaikan --> Bersih : perbaikan selesai
```

Catatan: status kamar (`Tersedia/Terisi/Perbaikan/Diblokir`) adalah status **penjualan**; status housekeeping adalah status **kebersihan**. Kedua-duanya hidup di `hotel.room`, dan kamar `Perbaikan`/`Diblokir` tidak boleh dijual.
