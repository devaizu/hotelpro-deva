from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

# Kalender Desember 2026: Senin 14, Rabu 16
D_SENIN = date(2026, 12, 14)
D_RABU = date(2026, 12, 16)


def datetime_for(y, m, d, hh, mm=0):
    import datetime as dt
    return dt.datetime(y, m, d, hh, mm)


# Jam hotel 12.00 pada tanggal check-out.
DUE_12 = datetime_for(2026, 12, 16, 12, 0)


@tagged('post_install', '-at_install')
class TestLateCheckoutBase(TransactionCase):
    """Varian A (LIK-04): denda late check-out.

    Rate plan tanpa musim, 2 malam @600.000 -> tarif malam terakhir
    Rp600.000. Jam check-out hotel 12.00."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.company = cls.env.company
        cls.company.hotel_checkout_hour = 12.0

        cls.acc_receivable = cls.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        cls.acc_income = cls.env['account.account'].search(
            [('account_type', '=', 'income')], limit=1)
        cls.tamu = cls.env['res.partner'].create({
            'name': 'Tamu Late Checkout',
            'property_account_receivable_id': cls.acc_receivable.id,
        })
        cls.product_room = cls.env['product.product'].create({
            'name': 'Kamar Late Checkout (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income.id,
        })
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Uji Late', 'code': 'ULCO',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'product_id': cls.product_room.id,
        })
        cls.plan = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only Late',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        cls.room = cls.env['hotel.room'].create({
            'name': 'LCO-01', 'floor': 1, 'room_type_id': cls.deluxe.id,
        })
        # Produk denda berpajak "++" (pajak hotel modul ini)
        cls.product_denda = cls.env['product.product'].create({
            'name': 'Denda Late (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income.id,
            'taxes_id': [(6, 0, [
                cls.env.ref('hotel.tax_service_charge_10').id,
                cls.env.ref('hotel.tax_pbjt_10').id,
            ])],
        })
        cls.company.hotel_late_checkout_product_id = cls.product_denda

        cls.res = cls.Reservation.create({
            'partner_id': cls.tamu.id,
            'room_type_id': cls.deluxe.id,
            'rate_plan_id': cls.plan.id,
            'check_in': D_SENIN,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': cls.company.id,
        })
        cls.res.action_confirm()
        cls.res.write({'room_id': cls.room.id})
        cls.res.action_check_in()

    @classmethod
    def _checkout(cls, when):
        # tz='UTC': momen uji dirancang dalam UTC sehingga konversi
        # zona waktu di _late_checkout_info tidak menggeser angka.
        cls.res.with_context(tz='UTC').action_check_out(when)
        return cls.res


@tagged('post_install', '-at_install')
class TestDendaLateCheckout(TestLateCheckoutBase):

    def test_sebelum_jam_checkout_tanpa_denda(self):
        """Check-out jam 11.00 (1 jam sebelum batas): tanpa denda."""
        self._checkout(datetime_for(2026, 12, 16, 11, 0))
        self.assertFalse(self.res.folio_line_ids.filtered(
            lambda l: l.category == 'late_checkout'))

    def test_tepat_jam_batas_tanpa_denda(self):
        """Kasus batas: check-out TEPAT jam 12.00 - bukan telat."""
        self._checkout(DUE_12)
        self.assertFalse(self.res.folio_line_ids.filtered(
            lambda l: l.category == 'late_checkout'))

    def test_tepat_3_jam_denda_50_persen(self):
        """Kasus batas bacaan: lewat TEPAT 3 jam (12.00 -> 15.00) -
        denda 50% tarif malam terakhir = Rp300.000, ikut pajak "++"
        dari produk."""
        self._checkout(datetime_for(2026, 12, 16, 15, 0))
        folio = self.res.folio_line_ids.filtered(
            lambda l: l.category == 'late_checkout')
        self.assertEqual(len(folio), 1)
        self.assertEqual(folio.price_unit, 300000)
        self.assertEqual(folio.product_id, self.product_denda)
        # Pajak dari produk (R40) - bukan diketik manual
        self.assertEqual(folio.tax_ids,
                         self.product_denda.taxes_id)
        self.assertIn(self.env.ref('hotel.tax_service_charge_10'),
                      folio.tax_ids)
        self.assertIn(self.env.ref('hotel.tax_pbjt_10'),
                      folio.tax_ids)

    def test_lebih_3_jam_denda_100_persen(self):
        """Lebih dari 3 jam (12.00 -> 15.01): denda 100% = Rp600.000."""
        self._checkout(datetime_for(2026, 12, 16, 15, 1))
        folio = self.res.folio_line_ids.filtered(
            lambda l: l.category == 'late_checkout')
        self.assertEqual(len(folio), 1)
        self.assertEqual(folio.price_unit, 600000)

    def test_checkout_esok_hari_denda_100_persen(self):
        """Pulang keesokan harinya (12.00 -> 09.00 besok = 21 jam):
        denda 100%."""
        self._checkout(datetime_for(2026, 12, 17, 9, 0))
        folio = self.res.folio_line_ids.filtered(
            lambda l: l.category == 'late_checkout')
        self.assertEqual(len(folio), 1)
        self.assertEqual(folio.price_unit, 600000)

    def test_denda_tercatat_di_riwayat(self):
        self._checkout(datetime_for(2026, 12, 16, 13, 0))
        messages = self.res.message_ids.mapped('body')
        self.assertTrue(any('late check-out' in m for m in messages))

    def test_denda_tanpa_produk_ditolak_dengan_pesan_jelas(self):
        """Produk denda wajib diisi di konfigurasi - kalau tidak,
        checkout ditolak (bukan denda tanpa pajak)."""
        self.company.hotel_late_checkout_product_id = False
        with self.assertRaises(ValidationError):
            self._checkout(datetime_for(2026, 12, 16, 13, 0))

    def test_denda_ikut_tagihan_invoice(self):
        """Denda otomatis masuk folio, lalu masuk invoice berikutnya
        bersama sisa baris yang belum ditagih."""
        self._checkout(datetime_for(2026, 12, 16, 15, 0))  # denda 300.000
        self.res.action_create_invoice()
        invoice = self.res.invoice_ids[:1]
        denda_lines = invoice.invoice_line_ids.filtered(
            lambda l: self.product_denda.id == l.product_id.id)
        self.assertEqual(len(denda_lines), 1)
        self.assertEqual(denda_lines.quantity, 1)
        # Pajak "++": denda 300.000 -> service 30.000, PBJT 33.000
        self.assertEqual(invoice.amount_total, self.res.grand_total)
