from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

# Momen check-out uji: jam 09.00 pada tanggal check-out + 1 hari? Tidak -
# uji lama memakai tanggal lalu; beri momen eksplisit sebelum jam 12.00
# agar deterministik dan bebas denda late check-out (varian A).
import datetime as _dt
CHECKOUT_MOMEN = _dt.datetime(2026, 12, 10, 9, 0, 0)



class TestHotelReservationState(TransactionCase):
    """Test siklus status: hanya perpindahan yang sah yang lolos (R16-R20).
    Skenario mengacu pada uji manual U3, U4, U10, U11."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.Room = cls.env['hotel.room']
        cls.partner = cls.env['res.partner'].create({'name': 'Citra Tamu'})
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe', 'code': 'DLS',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only', 'room_type_id': cls.deluxe.id,
            'base_rate': 600000, 'is_default': True,
        })
        cls.room = cls.Room.create({
            'name': 'C201', 'floor': 2,
            'room_type_id': cls.deluxe.id,
        })

    def _create(self, **kw):
        vals = {
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': date(2026, 12, 11),
            'check_out': date(2026, 12, 13),
            'adults': 2,
        }
        vals.update(kw)
        return self.Reservation.create(vals)

    def _confirmed(self):
        return self._create().action_confirm() or self._last()

    def _last(self):
        return self.Reservation.search([], limit=1, order='id desc')

    # -----------------------------------------------------------
    # Transisi sah
    # -----------------------------------------------------------

    def test_pending_ke_confirmed(self):
        res = self._create()
        res.action_confirm()
        self.assertEqual(res.state, 'confirmed')

    def test_confirmed_ke_check_in_dengan_kamar(self):
        res = self._create()
        res.room_id = self.room
        res.action_confirm()
        res.action_check_in()
        self.assertEqual(res.state, 'check_in')
        self.assertEqual(res.room_id.room_status, 'occupied')

    def test_check_in_ke_check_out_dan_kamar_kotor(self):
        res = self._create(room_id=self.room.id)
        res.action_confirm()
        res.action_check_in()
        res.action_check_out(CHECKOUT_MOMEN)
        self.assertEqual(res.state, 'checked_out')
        self.assertEqual(res.room_id.housekeeping_status, 'dirty')

    def test_batal_dari_pending(self):
        res = self._create()
        res.action_cancel()
        self.assertEqual(res.state, 'cancelled')

    def test_batal_dari_confirmed(self):
        res = self._create()
        res.action_confirm()
        res.action_cancel()
        self.assertEqual(res.state, 'cancelled')

    def test_no_show_dari_confirmed(self):
        res = self._create()
        res.action_confirm()
        res.action_no_show()
        self.assertEqual(res.state, 'no_show')

    # -----------------------------------------------------------
    # Transisi tidak sah -> ditolak pesan Bahasa Indonesia
    # -----------------------------------------------------------

    def test_check_in_dari_pending_ditolak(self):
        """U3."""
        res = self._create(room_id=self.room.id)
        with self.assertRaises(ValidationError) as ctx:
            res.action_check_in()
        self.assertIn('Confirmed', str(ctx.exception))

    def test_check_in_tanpa_kamar_ditolak(self):
        """U4."""
        res = self._create()
        res.action_confirm()
        with self.assertRaises(ValidationError) as ctx:
            res.action_check_in()
        self.assertIn('Kamar fisik', str(ctx.exception))

    def test_check_out_dari_pending_ditolak(self):
        """Bagian dari U11: tidak boleh melompati status."""
        res = self._create(room_id=self.room.id)
        with self.assertRaises(ValidationError):
            res.action_check_out(CHECKOUT_MOMEN)

    def test_check_out_dua_kali_ditolak(self):
        res = self._create(room_id=self.room.id)
        res.action_confirm()
        res.action_check_in()
        res.action_check_out(CHECKOUT_MOMEN)
        with self.assertRaises(ValidationError):
            res.action_check_out(CHECKOUT_MOMEN)

    def test_konfirmasi_setelah_batal_ditolak(self):
        """Status akhir tidak punya jalur keluar."""
        res = self._create()
        res.action_cancel()
        with self.assertRaises(ValidationError):
            res.action_confirm()

    def test_konfirmasi_setelah_no_show_ditolak(self):
        res = self._create()
        res.action_no_show()
        with self.assertRaises(ValidationError):
            res.action_confirm()

    def test_batal_setelah_check_in_ditolak(self):
        """Batal hanya sebelum check-in."""
        res = self._create(room_id=self.room.id)
        res.action_confirm()
        res.action_check_in()
        with self.assertRaises(ValidationError):
            res.action_cancel()

    def test_ubah_tanggal_setelah_check_out_ditolak(self):
        """U10: reservasi Check-out tidak boleh diubah tanggalnya."""
        res = self._create(room_id=self.room.id)
        res.action_confirm()
        res.action_check_in()
        res.action_check_out(CHECKOUT_MOMEN)
        with self.assertRaises(ValidationError) as ctx:
            res.check_in = date(2026, 12, 12)
        self.assertIn('sudah ditagihkan', str(ctx.exception))

    def test_ubah_rate_plan_setelah_check_out_ditolak(self):
        plan2 = self.env['hotel.rate.plan'].create({
            'name': 'Dengan Sarapan', 'room_type_id': self.deluxe.id,
            'base_rate': 700000,
        })
        res = self._create(room_id=self.room.id)
        res.action_confirm()
        res.action_check_in()
        res.action_check_out(CHECKOUT_MOMEN)
        with self.assertRaises(ValidationError):
            res.rate_plan_id = plan2
