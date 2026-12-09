from datetime import date

from odoo.tests import TransactionCase

# Desember 2030: 10 Sel ... 14 SAB
D10 = date(2030, 12, 10)
D11 = date(2030, 12, 11)
D12 = date(2030, 12, 12)
D13 = date(2030, 12, 13)
D14 = date(2030, 12, 14)


class TestAvailableRooms(TransactionCase):
    """Dropdown pemilihan kamar: hanya kamar bebas untuk rentang
    tanggal reservasi yang ditampilkan (kenyamanan form); penjaga
    backend tetap _check_availability."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.Room = cls.env['hotel.room']
        cls.partner = cls.env['res.partner'].create({'name': 'Tamu Dropdown'})
        cls.dlx = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Dropdown', 'code': 'DDP',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.room_a = cls.Room.create({
            'name': 'DD201', 'floor': 2, 'room_type_id': cls.dlx.id})
        cls.room_b = cls.Room.create({
            'name': 'DD202', 'floor': 2, 'room_type_id': cls.dlx.id})
        cls.room_ooo = cls.Room.create({
            'name': 'DD203', 'floor': 2, 'room_type_id': cls.dlx.id,
            'room_status': 'maintenance'})
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only DDP', 'room_type_id': cls.dlx.id,
            'base_rate': 600000, 'is_default': True,
        })

    def _vals(self, check_in, check_out, room=None):
        return {
            'partner_id': self.partner.id,
            'room_type_id': self.dlx.id,
            'room_id': room.id if room else False,
            'check_in': check_in,
            'check_out': check_out,
            'adults': 2,
        }

    def _draft(self, check_in, check_out):
        """Record baru (belum disimpan) untuk mengevaluasi computed."""
        draft = self.Reservation.new(self._vals(check_in, check_out))
        draft.room_type_id = self.dlx
        draft.check_in = check_in
        draft.check_out = check_out
        return draft

    def test_kamar_dipakai_tidak_muncul_di_dropdown(self):
        """DD201 dipakai 10-12: dropdown reservasi 11-13 hanya menawarkan
        DD202 (DD203 Perbaikan, DD201 terpakai)."""
        res_a = self.Reservation.create(
            self._vals(D10, D12, room=self.room_a))
        res_a.action_confirm()
        draft = self._draft(D11, D13)
        available = set(draft.available_room_ids.ids)
        self.assertIn(self.room_b.id, available)
        self.assertNotIn(self.room_a.id, available)
        self.assertNotIn(self.room_ooo.id, available)

    def test_menempel_tetap_tersedia(self):
        """Check-out 12 vs check-in 12 tidak dianggap beririsan (batas <)."""
        res_a = self.Reservation.create(
            self._vals(D10, D12, room=self.room_a))
        res_a.action_confirm()
        draft = self._draft(D12, D14)
        available = set(draft.available_room_ids.ids)
        self.assertIn(self.room_a.id, available)
        self.assertIn(self.room_b.id, available)
        self.assertNotIn(self.room_ooo.id, available)

    def test_tanpa_tanggal_dropdown_kosong(self):
        draft = self.Reservation.new(self._vals(D10, D12))
        draft.room_type_id = self.dlx
        draft.check_in = False
        draft.check_out = False
        self.assertFalse(draft.available_room_ids.ids)
