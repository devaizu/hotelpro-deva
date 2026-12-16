from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

# Kalender Desember 2026: Senin 14, Rabu 16
D_SENIN = date(2026, 12, 14)
D_RABU = date(2026, 12, 16)

# Momen check-out uji: 16 Des jam 10.00 - sebelum jam check-out 12.00,
# sehingga test lama tidak terdampak denda late check-out (varian A).
import datetime as _dt
CHECKOUT_JAM_10 = _dt.datetime(2026, 12, 16, 10, 0, 0)


@tagged('post_install', '-at_install')
class TestCorporateBase(TransactionCase):
    """Data dasar: tamu korporat Pak Andi atas biaya PT Maju Jaya."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']

        cls.acc_receivable = cls.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        cls.acc_income = cls.env['account.account'].search(
            [('account_type', '=', 'income')], limit=1)

        cls.tamu = cls.env['res.partner'].create({
            'name': 'Pak Andi (Tamu Korporat)',
            'property_account_receivable_id': cls.acc_receivable.id,
        })
        cls.pt = cls.env['res.partner'].create({
            'name': 'PT Maju Jaya',
            'is_company': True,
            'property_account_receivable_id': cls.acc_receivable.id,
        })
        cls.perorangan = cls.env['res.partner'].create({
            'name': 'Bukan Perusahaan',
        })

        cls.company = cls.env.company
        cls.product_room = cls.env['product.product'].create({
            'name': 'Kamar Deluxe Korporat (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income.id,
        })
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Uji Korporat', 'code': 'UKOR',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'product_id': cls.product_room.id,
        })
        cls.plan = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only Korporat',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        cls.kamar = cls.env['hotel.room'].create({
            'name': 'KOR-01',
            'floor': 1,
            'room_type_id': cls.deluxe.id,
        })
        cls.res = cls.Reservation.create({
            'partner_id': cls.tamu.id,
            'corporate_id': cls.pt.id,
            'room_type_id': cls.deluxe.id,
            'rate_plan_id': cls.plan.id,
            'check_in': D_SENIN,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': cls.company.id,
        })
        cls.journal = cls.env['account.journal'].search(
            [('type', '=', 'bank'),
             ('company_id', '=', cls.company.id)], limit=1)


@tagged('post_install', '-at_install')
class TestInvoicePartner(TestCorporateBase):
    """Pihak ditagih: perusahaan bila reservasi korporat."""

    def test_pihak_ditagih_perusahaan(self):
        """corporate_id diisi -> invoice_partner_id = perusahaan."""
        self.assertEqual(self.res.invoice_partner_id, self.pt)

    def test_pihak_ditagih_tamu_tanpa_korporat(self):
        res1 = self.Reservation.create({
            'partner_id': self.tamu.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': date(2026, 12, 17),
            'check_out': date(2026, 12, 19),
            'adults': 1,
            'company_id': self.company.id,
        })
        self.assertEqual(res1.invoice_partner_id, self.tamu)

    def test_invoice_atas_nama_perusahaan(self):
        """Diketahui reservasi korporat PT Maju Jaya. Ketika invoice
        dibuat. Maka partner invoice adalah PT Maju Jaya."""
        self.res.action_confirm()
        self.res.action_create_invoice()
        invoice = self.res.invoice_ids
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.partner_id, self.pt)
        self.assertNotEqual(invoice.partner_id, self.tamu)

    def test_corporate_bukan_perusahaan_ditolak(self):
        """Penagih harus kontak bertipe perusahaan, bukan perorangan."""
        with self.assertRaises(ValidationError):
            self.Reservation.create({
                'partner_id': self.tamu.id,
                'corporate_id': self.perorangan.id,
                'room_type_id': self.deluxe.id,
                'rate_plan_id': self.plan.id,
                'check_in': D_SENIN,
                'check_out': D_RABU,
                'adults': 1,
                'company_id': self.company.id,
            })

    def test_corporate_sama_dengan_tamu_ditolak(self):
        """Perusahaan penagih tidak boleh sama dengan tamu."""
        with self.assertRaises(ValidationError):
            self.Reservation.create({
                'partner_id': self.pt.id,
                'corporate_id': self.pt.id,
                'room_type_id': self.deluxe.id,
                'rate_plan_id': self.plan.id,
                'check_in': D_SENIN,
                'check_out': D_RABU,
                'adults': 1,
                'company_id': self.company.id,
            })


@tagged('post_install', '-at_install')
class TestCheckoutSisaTagihan(TestCorporateBase):
    """Check-out dengan sisa tagihan: diizinkan (korporat), dicatat di
    riwayat."""

    @classmethod
    def _pay(cls, reservation, amount, partner=None, payment_type='inbound'):
        payment = cls.env['account.payment'].create({
            'partner_id': (partner or reservation.invoice_partner_id).id,
            'partner_type': 'customer',
            'payment_type': payment_type,
            'amount': amount,
            'journal_id': cls.journal.id,
            'hotel_reservation_id': reservation.id,
            'company_id': reservation.company_id.id,
        })
        payment.action_post()
        return payment

    def test_checkout_dengan_sisa_diizinkan_dan_dicatat(self):
        """Tamu korporat pulang dengan sisa tagihan penuh: wajar, tetapi
        tercatat di riwayat reservasi."""
        self.res.action_confirm()
        self.res.write({'room_id': self.kamar.id})
        self.res.action_check_in()
        self.res.action_check_out(CHECKOUT_JAM_10)
        self.assertEqual(self.res.state, 'checked_out')
        messages = self.res.message_ids.mapped('body')
        self.assertTrue(any('sisa tagihan' in m for m in messages),
                        'Riwayat harus mencatat check-out dengan sisa '
                        'tagihan.')

    def test_checkout_lunas_tanpa_catatan_sisa(self):
        self._pay(self.res, self.res.grand_total)
        if self.res.state == 'pending':
            self.res.action_confirm()
        self.res.write({'room_id': self.kamar.id})
        self.res.action_check_in()
        self.res.action_check_out(CHECKOUT_JAM_10)
        messages = self.res.message_ids.mapped('body')
        self.assertFalse(any('sisa tagihan' in m for m in messages))

    def test_pembayaran_korporat_ke_perusahaan(self):
        """Pembayaran reservasi korporat atas nama perusahaan diterima;
        atas nama tamu ditolak — piutang dipegang perusahaan."""
        self._pay(self.res, 100000, partner=self.pt)
        self.assertEqual(self.res.payment_state, 'sebagian')
        with self.assertRaises(ValidationError):
            self._pay(self.res, 100000, partner=self.tamu)

    def test_invoice_dan_piutang_perusahaan_setelah_checkout(self):
        """Alur korporat penuh: check-out dengan sisa penuh -> invoice
        atas nama PT -> sisa invoice penuh (tanpa DP)."""
        self.res.write({'room_id': self.kamar.id})
        self.res.action_confirm()
        self.res.write({'room_id': self.kamar.id})
        self.res.action_check_in()
        self.res.action_check_out(CHECKOUT_JAM_10)
        self.res.action_create_invoice()
        invoice = self.res.invoice_ids[:1]
        self.assertEqual(invoice.partner_id, self.pt)
        self.assertEqual(invoice.amount_residual, self.res.grand_total)
