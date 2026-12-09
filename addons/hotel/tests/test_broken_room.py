from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase


class TestBrokenRoom(TransactionCase):
    """Kamar Rusak: baris Room Plan merah selama status rusak; tidak
    bisa dipilih untuk reservasi yang check-in hari ini/terlambat;
    reservasi masa depan masih boleh."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Room = cls.env['hotel.room']
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Tamu Rusak'})
        cls.dlx = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Rusak', 'code': 'DRK',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.room_ok = cls.Room.create({
            'name': 'RK201', 'floor': 2, 'room_type_id': cls.dlx.id})
        cls.room_broken = cls.Room.create({
            'name': 'RK207', 'floor': 2, 'room_type_id': cls.dlx.id,
            'housekeeping_status': 'broken'})
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only DRK', 'room_type_id': cls.dlx.id,
            'base_rate': 600000, 'is_default': True,
        })
        cls.today = fields.Date.context_today(cls.Room)

    def test_grid_merah_selama_status_rusak(self):
        plan = self.Room.get_room_plan()
        lines = {r['id']: r for r in plan['rooms']}
        self.assertTrue(lines[self.room_broken.id]['out_of_order'])
        self.assertFalse(lines[self.room_ok.id]['out_of_order'])

    def test_grid_normal_setelah_status_diganti(self):
        self.room_broken.housekeeping_status = 'clean'
        plan = self.Room.get_room_plan()
        lines = {r['id']: r for r in plan['rooms']}
        self.assertFalse(lines[self.room_broken.id]['out_of_order'])

    def test_dropdown_hari_ini_mengecualikan_rusak(self):
        draft = self.Reservation.new({
            'partner_id': self.partner.id,
            'room_type_id': self.dlx.id,
            'check_in': self.today,
            'check_out': self.today + timedelta(days=2),
            'adults': 2,
        })
        draft.room_type_id = self.dlx
        available = set(draft.available_room_ids.ids)
        self.assertIn(self.room_ok.id, available)
        self.assertNotIn(self.room_broken.id, available)

    def test_dropdown_reservasi_future_masih_tersedia(self):
        future = self.today + timedelta(days=30)
        draft = self.Reservation.new({
            'partner_id': self.partner.id,
            'room_type_id': self.dlx.id,
            'check_in': future,
            'check_out': future + timedelta(days=2),
            'adults': 2,
        })
        draft.room_type_id = self.dlx
        available = set(draft.available_room_ids.ids)
        self.assertIn(self.room_ok.id, available)
        self.assertIn(self.room_broken.id, available)

    def test_checkin_hari_ini_dengan_kamar_rusak_ditolak(self):
        with self.assertRaises(ValidationError) as ctx, self.env.cr.savepoint():
            self.Reservation.create({
                'partner_id': self.partner.id,
                'room_type_id': self.dlx.id,
                'room_id': self.room_broken.id,
                'check_in': self.today,
                'check_out': self.today + timedelta(days=2),
                'adults': 2,
            })
        self.assertIn('berstatus Rusak', str(ctx.exception))

    def test_checkin_future_dengan_kamar_rusak_lolos(self):
        future = self.today + timedelta(days=30)
        res = self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.dlx.id,
            'room_id': self.room_broken.id,
            'check_in': future,
            'check_out': future + timedelta(days=2),
            'adults': 2,
        })
        self.assertEqual(res.state, 'pending')
