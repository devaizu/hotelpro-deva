# 09 — Flutter Development

Panduan membangun client Flutter untuk HotelPro yang berbicara ke Odoo 18 via JSON-RPC.

## 1. Prinsip

1. **Client bukan tempat aturan bisnis.** Validasi, hitungan tarif, pergerakan status terjadi di Odoo. Flutter hanya: tampilkan, panggil, tunjukkan pesan error.
2. **Pesan error backend ditampilkan apa adanya** (sudah Bahasa Indonesia). Jangan buat validasi duplikat di Dart — akan cepat basi dan bisa bertentangan.
3. Status reservasi di-render dari nilai `state` backend; client tidak pernah "menebak" transisi.

## 2. Struktur Project yang Disarankan

```
hotelpro_mobile/
├── lib/
│   ├── main.dart
│   ├── core/
│   │   ├── odoo_client.dart        # wrapper JSON-RPC (login, call_kw, refresh sesi)
│   │   ├── odoo_const.dart         # url, db
│   │   └── exceptions.dart         # mapping rpc_error → OdooException(pesanIndonesia)
│   ├── models/                     # DTO, satu file per model Odoo
│   │   ├── room_type.dart
│   │   ├── room.dart
│   │   ├── rate_plan.dart
│   │   └── reservation.dart        # termasuk ReservationNight & enum ReservationState
│   ├── services/                   # repository per domain
│   │   ├── master_service.dart     # tipe kamar, kamar, rate plan
│   │   └── reservation_service.dart
│   ├── providers/                  # state management (Riverpod / Bloc — pilih satu)
│   └── ui/
│       ├── screens/
│       │   ├── login_screen.dart
│       │   ├── reservation_list_screen.dart
│       │   ├── reservation_form_screen.dart
│       │   ├── reservation_detail_screen.dart   # tombol aksi sesuai state
│       │   └── housekeeping_screen.dart
│       └── widgets/
└── pubspec.yaml
```

## 3. Koneksi: JSON-RPC

Gunakan package **`odoo_rpc`** (paling matang), atau HTTP sendiri.

```yaml
dependencies:
  odoo_rpc: ^0.5.8
  flutter_riverpod: ^2.5.1
```

```dart
final client = OdooClient('http://<host>:8069');
await client.authenticate('hotelpro', 'resepsionis@hotel.local', 'password');

final reservations = await client.callKW(
  'hotel.reservation',
  'search_read',
  [
    [['state', '=', 'confirmed']],
  ],
  kwargs: {
    'fields': ['name', 'partner_id', 'room_type_id', 'check_in',
               'check_out', 'adults', 'children', 'state', 'total_amount'],
    'order': 'check_in asc',
  },
);
```

Sesi (cookie) dikelola `odoo_rpc`; simpan kredensial di `flutter_secure_storage`, bukan SharedPreferences.

## 4. DTO dan Enum

```dart
enum ReservationState {
  pending('pending', 'Pending'),
  confirmed('confirmed', 'Confirmed'),
  checkIn('check_in', 'Check-in'),
  checkedOut('checked_out', 'Check-out'),
  cancelled('cancelled', 'Dibatalkan'),
  noShow('no_show', 'No-show');

  final String value;
  final String label; // label UI Bahasa Indonesia
  const ReservationState(this.value, this.label);

  static ReservationState fromValue(String v) =>
      values.firstWhere((e) => e.value == v);
}

class Reservation {
  final int id;
  final String name;           // nomor reservasi
  final String guestName;      // partner_id -> [id, "Nama"] dari Odoo
  final ReservationState state;
  final DateTime checkIn;
  final DateTime checkOut;
  final int adults;
  final int children;
  final double totalAmount;
  // ... factory Reservation.fromJson(Map<String, dynamic>)
}
```

## 5. Tombol Aksi Sesuai Status

Daftar aksi per state **berasal dari aturan R16–R20** (dokumen `08-business-rules.md`) — dipakai hanya untuk menentukan tombol mana yang tampil; backend tetap memvalidasi:

| state | Tombol yang tampil |
|-------|--------------------|
| pending | Konfirmasi, Batal, No-show |
| confirmed | Check-in (buka pemilih kamar fisik), Batal, No-show |
| check_in | Check-out |
| checked_out / cancelled / no_show | (tidak ada — status akhir) |

```dart
Future<void> checkIn(int reservationId) async {
  try {
    await client.callKW('hotel.reservation', 'action_check_in', [[reservationId]]);
  } on OdooException catch (e) {
    // e.message berisi pesan backend Bahasa Indonesia,
    // mis. "Kamar fisik wajib ditetapkan sebelum check-in."
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
  }
}
```

## 6. Menampilkan Uang dan Tanggal

- Uang dari backend sudah Monetary (angka + mata uang). Format tampil: `Rp 1.440.000` — pakai `intl` `NumberFormat.currency(locale: 'id_ID', symbol: 'Rp ', decimalDigits: 0)`.
- Tanggal: kirim/terima format `yyyy-MM-dd`; render dengan locale `id_ID` ("Kam, 10 Des 2026").

## 7. Layar Minimum untuk Menjadi Berguna

1. **Login** — autentikasi ke Odoo; simpan sesi.
2. **Daftar Reservasi** — filter tab per status, cari nomor/nama tamu.
3. **Form Reservasi** — pilih tamu (search `res.partner`), tipe kamar, rate plan (otomatis default, bisa diganti), tanggal dengan date-range picker, counter dewasa/anak. Hitung total hanya **menampilkan** `total_amount` dari backend (panggil `onchange`/simpan draft), jangan hitung di Dart.
4. **Detail Reservasi** — baris malam per tanggal beserta tarifnya (bisa dijelaskan ke tamu), tombol aksi sesuai state.
5. **Housekeeping** — daftar kamar + pilihan status housekeeping.

## 8. Jangan Lakukan

- Validasi tanggal/kapasitas di Dart sebagai pengganti backend.
- Mengubah `state` di client tanpa memanggil method aksi (`action_confirm` dst.) via `write` langsung — meski backend menolak, jangan membangun kebiasaan ini.
- Menyimpan cache tarif lama; selalu tampilkan angka terbaru dari backend.
- Menghapus/menyunting baris malam dari client — baris malam hanya milik backend.
