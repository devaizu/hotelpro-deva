from datetime import date

from odoo.tests import TransactionCase

# Momen check-out uji: jam 09.00 pada tanggal check-out + 1 hari? Tidak -
# uji lama memakai tanggal lalu; beri momen eksplisit sebelum jam 12.00
# agar deterministik dan bebas denda late check-out (varian A).
import datetime as _dt
CHECKOUT_MOMEN = _dt.datetime(2026, 12, 10, 9, 0, 0)



class TestRoomPlan(TransactionCase):
    """Room Plan: keterisian kamar saat ini untuk tampilan front office
    dan housekeeping."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Room = cls.env['hotel.room']
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Dewi RoomPlan'})
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe RP', 'code': 'RPD',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only RP',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        cls.room = cls.Room.create({
            'name': 'R101', 'floor': 1,
            'room_type_id': cls.deluxe.id,
        })

    def _create_reservation(self):
        return self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'room_id': self.room.id,
            'check_in': date(2026, 12, 11),
            'check_out': date(2026, 12, 13),
            'adults': 2,
        })

    def test_kamar_kosong_tanpa_reservasi_menginap(self):
        """Kamar tanpa reservasi Check-in: kosong."""
        self.assertFalse(self.room.current_reservation_id)
        self.assertFalse(self.room.current_guest_names)
        self.assertFalse(self.room.current_checkout)

    def test_kamar_terisi_saatcheck_in(self):
        """Saat check-in, Room Plan menampilkan tamu dan tanggal
        check-out-nya."""
        res = self._create_reservation()
        res.action_confirm()
        res.action_check_in()
        room = self.Room.browse(self.room.id)
        self.assertEqual(room.current_reservation_id, res)
        self.assertEqual(room.current_guest_names, 'Dewi RoomPlan')
        self.assertEqual(room.current_checkout, date(2026, 12, 13))
        self.assertEqual(room.room_status, 'occupied')

    def test_kamar_kembali_kosong_setelah_check_out(self):
        """Setelah check-out, kamar tidak lagi menampilkan tamu dan
        berstatus kebersihan Kotor."""
        res = self._create_reservation()
        res.action_confirm()
        res.action_check_in()
        res.action_check_out(CHECKOUT_MOMEN)
        room = self.Room.browse(self.room.id)
        self.assertFalse(room.current_reservation_id)
        self.assertFalse(room.current_guest_names)
        self.assertEqual(room.housekeeping_status, 'dirty')

    def test_housekeeping_membaca_room_plan(self):
        """User housekeeping bisa membaca Room Plan (nama tamu tampil)
        karena hak baca reservasi."""
        user_housekeeping = self.env['res.users'].create({
            'name': 'Hk Roomplan',
            'login': 'hk_roomplan_test',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hotel.group_housekeeping').id,
            ])],
        })
        res = self._create_reservation()
        res.action_confirm()
        res.action_check_in()
        room = self.Room.with_user(user_housekeeping).browse(self.room.id)
        self.assertEqual(room.current_guest_names, 'Dewi RoomPlan')
