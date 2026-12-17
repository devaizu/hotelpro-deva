from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

import datetime as _dt
CHECKOUT_MOMEN = _dt.datetime(2026, 12, 13, 9, 0, 0)


class TestBatalkanCheckout(TransactionCase):
    """Batalkan Check-out: Check-out -> Check-in. R baru LIK-04:
    salah tekan check-out harus bisa dipulihkan dengan pengaman."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Batik Tamu'})
        cls.acc_receivable = cls.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        cls.acc_income = cls.env['account.account'].search(
            [('account_type', '=', 'income')], limit=1)
        cls.product_room = cls.env['product.product'].create({
            'name': 'Kamar Batalkan (Test)', 'type': 'service',
            'property_account_income_id': cls.acc_income.id,
        })
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Batal', 'code': 'UBTL',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'product_id': cls.product_room.id,
        })
        cls.plan = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only Batal', 'room_type_id': cls.deluxe.id,
            'base_rate': 600000, 'is_default': True,
        })
        cls.room = cls.env['hotel.room'].create({
            'name': 'UBT-01', 'floor': 1, 'room_type_id': cls.deluxe.id,
        })
        cls.res = cls._buat_checked_out()

    @classmethod
    def _buat_checked_out(cls):
        res = cls.Reservation.create({
            'partner_id': cls.partner.id,
            'room_type_id': cls.deluxe.id,
            'rate_plan_id': cls.plan.id,
            'check_in': date(2026, 12, 11),
            'check_out': date(2026, 12, 13),
            'adults': 1,
            'room_id': cls.room.id,
        })
        res.action_confirm()
        res.action_check_in()
        res.with_context(tz='UTC').action_check_out(CHECKOUT_MOMEN)
        return res

    def test_checkout_kembali_ke_check_in(self):
        """Salah tekan check-out -> Batalkan Check-out: state kembali
        check_in, data checkout kosong, kamar occupied lagi."""
        self.res.action_reset_to_check_in()
        self.assertEqual(self.res.state, 'check_in')
        self.assertFalse(self.res.checkout_uid)
        self.assertFalse(self.res.checkout_date)
        self.assertEqual(self.res.room_id.room_status, 'occupied')

    def test_tolak_bukan_dari_checked_out(self):
        """Tolak bila reservasi belum check-out."""
        res = self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': date(2026, 12, 20),
            'check_out': date(2026, 12, 22),
            'adults': 1,
        })
        res.action_confirm()
        with self.assertRaises(ValidationError):
            res.action_reset_to_check_in()

    def test_tolak_bila_kamar_sudah_dihuni_tamu_lain(self):
        """Kamar ternyata sudah di-check-in-kan ke tamu lain (data
        anomali, misal dari import). Batalkan check-out ditolak agar
        tidak ada dua tamu pada satu kamar."""
        tamu2 = self.env['res.partner'].create({'name': 'Tamu Kedua'})
        res2 = self.Reservation.create({
            'partner_id': tamu2.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': date(2026, 12, 20),
            'check_out': date(2026, 12, 22),
            'adults': 1,
        })
        res2.action_confirm()
        # Paksa anomali: kamar yang sama dengan reservasi yang di-
        # check-out, tanggal tumpang tindih, status Check-in — lewat SQL
        # karena alur normal sudah mencegahnya (R34).
        self.env.cr.execute(
            'UPDATE hotel_reservation SET room_id = %s, state = %s, '
            'check_in = %s, check_out = %s, checkin_uid = %s, '
            'checkin_date = %s WHERE id = %s',
            [self.room.id, 'check_in', date(2026, 12, 12),
             date(2026, 12, 15), self.env.user.id,
             _dt.datetime(2026, 12, 12, 10, 0, 0), res2.id])
        self.env['hotel.reservation'].invalidate_recordset()
        with self.assertRaises(ValidationError):
            self.res.action_reset_to_check_in()

    def test_tolak_bila_sudah_ada_invoice(self):
        """Bila folio sudah dibuatkan invoice, pembatalan check-out
        ditolak — invoice harus dibatalkan dulu di Akuntansi."""
        res = self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': date(2026, 12, 25),
            'check_out': date(2026, 12, 26),
            'adults': 1,
            'room_id': self.room.id,
        })
        res.action_confirm()
        res.action_check_in()
        res.with_context(tz='UTC').action_check_out(
            _dt.datetime(2026, 12, 26, 9, 0, 0))
        res.action_create_invoice()
        self.assertTrue(res.invoice_ids)
        with self.assertRaises(ValidationError):
            res.action_reset_to_check_in()
