from datetime import date

from odoo import fields
from odoo.tests import TransactionCase

# Kalender Desember 2026: Jumat 11, Sabtu 12, Minggu 13
D_JUMAT = date(2026, 12, 11)
D_SABTU = date(2026, 12, 12)
D_MINGGU = date(2026, 12, 13)


class TestRoomPlanGrid(TransactionCase):
    """Grid Room Plan: get_room_plan mengembalikan kamar x 7 tanggal,
    sel berisi reservasi yang malamnya mencakup tanggal itu (R1:
    check-out tidak mengisi sel)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Room = cls.env['hotel.room']
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Grid Tamu'})
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Grid', 'code': 'GRD',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only Grid',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        cls.room = cls.Room.create({
            'name': 'G201', 'floor': 2,
            'room_type_id': cls.deluxe.id,
        })
        cls.ooo_room = cls.Room.create({
            'name': 'G202', 'floor': 2,
            'room_type_id': cls.deluxe.id,
            'room_status': 'maintenance',
        })

    def _plan(self, start):
        return self.Room.get_room_plan(
            start_date=fields.Date.to_string(start))

    def _room_line(self, plan, room_id):
        return next(r for r in plan['rooms'] if r['id'] == room_id)

    def test_grid_selalu_tujuh_tanggal(self):
        plan = self._plan(D_JUMAT)
        self.assertEqual(len(plan['dates']), 7)
        self.assertEqual(plan['dates'][0], '2026-12-11')
        self.assertEqual(plan['dates'][6], '2026-12-17')

    def test_sel_berisi_reservasi_dan_check_out_kosong(self):
        """Reservasi Jumat-Minggu (2 malam): sel Jumat & Sabtu berisi
        tamu, sel Minggu (tanggal check-out) kosong."""
        self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'room_id': self.room.id,
            'check_in': D_JUMAT,
            'check_out': D_MINGGU,
            'adults': 2,
        })
        plan = self._plan(D_JUMAT)
        by_date = {c['date']: c for c in self._room_line(plan, self.room.id)['cells']}
        self.assertEqual(by_date['2026-12-11']['guest'], 'Grid Tamu')
        self.assertEqual(by_date['2026-12-12']['guest'], 'Grid Tamu')
        self.assertEqual(by_date['2026-12-11']['state'], 'pending')
        self.assertFalse(by_date['2026-12-13']['reservation_id'])

    def test_kamar_perbaikan_ditandai_out_of_order(self):
        plan = self._plan(D_JUMAT)
        ooo = self._room_line(plan, self.ooo_room.id)
        self.assertTrue(ooo['out_of_order'])
        self.assertEqual(ooo['room_status_label'], 'Perbaikan')

    def test_mulai_dari_tanggal_lain_bergeser(self):
        """Mulai Sabtu: reservasi Jumat-Minggu hanya mengisi sel Sabtu."""
        self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'room_id': self.room.id,
            'check_in': D_JUMAT,
            'check_out': D_MINGGU,
            'adults': 2,
        })
        plan = self._plan(D_SABTU)
        by_date = {c['date']: c for c in self._room_line(plan, self.room.id)['cells']}
        self.assertTrue(by_date['2026-12-12']['reservation_id'])
        self.assertEqual(by_date['2026-12-12']['guest'], 'Grid Tamu')
        # Jumat 11 ada di luar grid karena grid mulai Sabtu
        self.assertNotIn('2026-12-11', by_date)
        self.assertFalse(by_date['2026-12-14']['guest'])

    def test_reservasi_menginap_tampil_dengan_state_check_in(self):
        res = self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'room_id': self.room.id,
            'check_in': D_JUMAT,
            'check_out': D_MINGGU,
            'adults': 2,
        })
        res.action_confirm()
        res.action_check_in()
        plan = self._plan(D_JUMAT)
        by_date = {c['date']: c for c in self._room_line(plan, self.room.id)['cells']}
        self.assertEqual(by_date['2026-12-11']['state'], 'check_in')
