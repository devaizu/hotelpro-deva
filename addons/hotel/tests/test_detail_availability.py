from datetime import date

from odoo import fields
from odoo.tests import TransactionCase

# Desember 2030: 10 Sel, 11 Rab, 12 Kam
D10 = date(2030, 12, 10)
D11 = date(2030, 12, 11)
D12 = date(2030, 12, 12)
D13 = date(2030, 12, 13)


class TestDetailAvailability(TransactionCase):
    """Detail Availability: sisa stok per tipe kamar per tanggal,
    kolom dinamis, sel 0 ditandai."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.RoomType = cls.env['hotel.room.type']
        cls.Room = cls.env['hotel.room']
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Tamu Avail'})

        # SPT: 2 kamar, D... salah satu Perbaikan -> stok jual 1
        cls.spt = cls.RoomType.create({
            'name': 'Superior Twin Av', 'code': 'ASPT',
            'base_occupancy': 2, 'max_occupancy': 2, 'base_rate': 450000,
        })
        cls.env['hotel.room'].create({
            'name': 'AS101', 'floor': 1, 'room_type_id': cls.spt.id})
        cls.env['hotel.room'].create({
            'name': 'AS102', 'floor': 1, 'room_type_id': cls.spt.id,
            'room_status': 'maintenance'})
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only ASPT', 'room_type_id': cls.spt.id,
            'base_rate': 450000, 'is_default': True,
        })

        # SPD: 1 kamar, stok jual 1 (tipe baru: muncul di kanan)
        cls.spd = cls.RoomType.create({
            'name': 'Superior Double Av', 'code': 'ASPD',
            'base_occupancy': 2, 'max_occupancy': 2, 'base_rate': 450000,
        })
        cls.env['hotel.room'].create({
            'name': 'ASD201', 'floor': 2, 'room_type_id': cls.spd.id})
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only ASPD', 'room_type_id': cls.spd.id,
            'base_rate': 450000, 'is_default': True,
        })

    def _plan(self, start):
        return self.RoomType.get_detail_availability(
            start_date=fields.Date.to_string(start))

    def _cell(self, plan, date_iso, code):
        row = next(r for r in plan['rows'] if r['date'] == date_iso)
        return next(c for c in row['cells'] if c['code'] == code)

    def test_tipe_muncul_dinamis_urut_kanan(self):
        """Semua tipe terdaftar menjadi kolom, urut id (tipe baru di kanan)."""
        plan = self._plan(D10)
        codes = [t['code'] for t in plan['types']]
        self.assertLess(codes.index('ASPT'), codes.index('ASPD'))

    def test_stok_kurang_oleh_reservasi_dan_perbaikan(self):
        """SPT stok jual 1 (1 kamar Perbaikan); Confirmed 10-12
        menghabiskan stok malam 10 & 11 -> sel 0; malam 12 kembali 1."""
        self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.spt.id,
            'check_in': D10,
            'check_out': D12,
            'adults': 2,
        })
        plan = self._plan(D10)
        self.assertEqual(self._cell(plan, '2030-12-10', 'ASPT')['available'], 0)
        self.assertEqual(self._cell(plan, '2030-12-11', 'ASPT')['available'], 0)
        self.assertEqual(self._cell(plan, '2030-12-12', 'ASPT')['available'], 1)

    def test_kamar_perbaikan_bukan_stok(self):
        """SPT 2 kamar: stok yang tampil 1, bukan 2, karena satu Perbaikan."""
        plan = self._plan(D10)
        self.assertEqual(self._cell(plan, '2030-12-10', 'ASPT')['available'], 1)

    def test_total_kolom_jumlah_semua_tipe(self):
        self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.spt.id,
            'check_in': D10,
            'check_out': D11,
            'adults': 2,
        })
        plan = self._plan(D10)
        # total baris = jumlah semua sel yang punya nilai (dinamis: termasuk
        # tipe lain di database); verifikasi identitas, bukan angka patokan
        for row in plan['rows']:
            expected = sum(
                c['available'] for c in row['cells']
                if c['available'] is not None)
            self.assertEqual(row['total'], expected)
        # baris pertama: SPT habis (1-1) sehingga hanya kontribusi tipe lain
        self.assertEqual(self._cell(plan, '2030-12-10', 'ASPT')['available'], 0)

    def test_tipe_tanpa_kamar_tampil_strip(self):
        """Tipe tanpa kamar terdaftar: sel None (ditampilkan '-'), tidak
        ikut menghitung total."""
        self.RoomType.create({
            'name': 'Suite Av', 'code': 'ASUI',
            'base_occupancy': 3, 'max_occupancy': 5, 'base_rate': 1200000,
        })
        plan = self._plan(D10)
        cell = self._cell(plan, '2030-12-10', 'ASUI')
        self.assertIsNone(cell['available'])
        # sel None tidak menyumbang total
        for row in plan['rows']:
            expected = sum(
                c['available'] for c in row['cells']
                if c['available'] is not None)
            self.assertEqual(row['total'], expected)
