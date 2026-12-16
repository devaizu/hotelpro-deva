from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

# Kalender Desember 2026: Kamis 10, Jumat 11, Sabtu 12, Minggu 13,
# Senin 14, Selasa 15, Rabu 16
D_KAMIS = date(2026, 12, 10)
D_JUMAT = date(2026, 12, 11)
D_SABTU = date(2026, 12, 12)
D_SENIN = date(2026, 12, 14)
D_RABU = date(2026, 12, 16)


@tagged('post_install', '-at_install')
class TestFolioInvoiceBase(TransactionCase):
    """Data dasar bersama untuk test folio, pajak "++", dan invoice."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.FolioLine = cls.env['hotel.folio.line']

        # Akun bawaan dari chart yang terpasang bersama modul account
        cls.acc_income = cls.env['account.account'].search(
            [('account_type', '=', 'income')], limit=1)
        cls.acc_income_other = cls.env['account.account'].create({
            'code': '41000020',
            'name': 'Pendapatan Lain (Test)',
            'account_type': 'income',
        })
        cls.acc_receivable = cls.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        cls.acc_hutang_sc = cls.env.ref('hotel.acc_hutang_service_charge')
        cls.acc_hutang_pbjt = cls.env.ref('hotel.acc_hutang_pbjt')

        # Pajak "++" dan versi nett (varian A)
        cls.tax_sc = cls.env.ref('hotel.tax_service_charge_10')
        cls.tax_pbjt = cls.env.ref('hotel.tax_pbjt_10')
        cls.tax_sc_incl = cls.env.ref('hotel.tax_service_charge_10_incl')
        cls.tax_pbjt_incl = cls.env.ref('hotel.tax_pbjt_10_incl')
        cls.taxes_plus = cls.tax_sc + cls.tax_pbjt
        cls.taxes_incl = cls.tax_sc_incl + cls.tax_pbjt_incl

        # Produk
        cls.product_room = cls.env['product.product'].create({
            'name': 'Kamar Deluxe (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income.id,
        })
        cls.product_laundry = cls.env['product.product'].create({
            'name': 'Laundry (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income_other.id,
            'taxes_id': [(6, 0, cls.taxes_plus.ids)],
        })
        cls.product_minibar = cls.env['product.product'].create({
            'name': 'Minibar (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income_other.id,
            'taxes_id': [(6, 0, cls.taxes_plus.ids)],
        })

        cls.partner = cls.env['res.partner'].create({
            'name': 'Tamu Uji Folio',
            'property_account_receivable_id': cls.acc_receivable.id,
        })
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Uji Folio', 'code': 'UFOL',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'product_id': cls.product_room.id,
        })
        # Rate plan "++": tarif belum termasuk pajak (default pajak)
        cls.plan_plus = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only ++',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        # Rate plan nett (varian A): Rp1.210.000 sudah termasuk SC + PBJT
        cls.plan_nett = cls.env['hotel.rate.plan'].create({
            'name': 'Nett Rp1.210.000',
            'room_type_id': cls.deluxe.id,
            'base_rate': 1210000,
            'is_net_price': True,
            'tax_ids': [(6, 0, cls.taxes_incl.ids)],
        })

    @classmethod
    def _create_reservation(cls, plan, check_in, check_out):
        return cls.Reservation.create({
            'partner_id': cls.partner.id,
            'room_type_id': cls.deluxe.id,
            'rate_plan_id': plan.id,
            'check_in': check_in,
            'check_out': check_out,
            'adults': 2,
        })

    @classmethod
    def _add_folio(cls, reservation, product, quantity, price_unit,
                   category='other'):
        return cls.FolioLine.create({
            'reservation_id': reservation.id,
            'category': category,
            'product_id': product.id,
            'quantity': quantity,
            'price_unit': price_unit,
        })


@tagged('post_install', '-at_install')
class TestTaxSummaryPlus(TestFolioInvoiceBase):
    """Ringkasan "++" mengikuti contoh bacaan Pertemuan 4 bagian 4:
    2 malam (600.000 + 720.000) + laundry 50.000 + minibar 2x25.000
    = DPP 1.420.000, SC 142.000, PBJT 156.200, Total 1.718.200."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Musim akhir pekan +20% (Jumat & Sabtu) pada rate plan "++"
        cls.env['hotel.rate.season'].create({
            'name': 'Akhir Pekan',
            'rate_plan_id': cls.plan_plus.id,
            'date_start': date(2026, 12, 1),
            'date_end': date(2026, 12, 31),
            'adjustment_type': 'percent',
            'percent_value': 20,
            'friday': True,
            'saturday': True,
        })
        cls.res = cls._create_reservation(cls.plan_plus, D_KAMIS, D_SABTU)
        cls._add_folio(cls.res, cls.product_laundry, 1, 50000, 'laundry')
        cls._add_folio(cls.res, cls.product_minibar, 2, 25000, 'minibar')

    def test_ringkasan_cocok_hitungan_manual(self):
        """R41: pungutan 21% (1,1 x 1,1), bukan 20%."""
        self.assertEqual(len(self.res.night_ids), 2)
        self.assertEqual(self.res.room_subtotal, 1320000)  # 600k + 720k
        self.assertEqual(self.res.amount_untaxed, 1420000)
        self.assertEqual(self.res.service_charge_amount, 142000)
        self.assertEqual(self.res.pbjt_amount, 156200)
        self.assertEqual(self.res.grand_total, 1718200)

    def test_pbjt_dasar_sudah_termasuk_service(self):
        """Bila PBJT dihitung dari harga sebelum service, hasilnya 20% =
        142.000 x 2 = 284.000; yang benar 156.200 + 142.000 = 298.200."""
        self.assertEqual(
            self.res.service_charge_amount + self.res.pbjt_amount,
            298200)


@tagged('post_install', '-at_install')
class TestTaxSummaryNett(TestFolioInvoiceBase):
    """Varian A (R45): contoh angka PRD bagian 9.4 — 2 malam nett
    Rp1.210.000 + laundry + minibar = DPP 2.100.000, SC 210.000,
    PBJT 231.000, Total 2.541.000."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.res = cls._create_reservation(cls.plan_nett, D_SENIN, D_RABU)
        cls._add_folio(cls.res, cls.product_laundry, 1, 50000, 'laundry')
        cls._add_folio(cls.res, cls.product_minibar, 2, 25000, 'minibar')

    def test_nett_pecah_mundur_jadi_dpp_service_pbjt(self):
        """1.210.000 / 1,21 = DPP 1.000.000 + SC 100.000 + PBJT 110.000
        per malam; total ditagih tetap 2.420.000 untuk 2 malam."""
        self.assertEqual(self.res.room_subtotal, 2420000)
        self.assertEqual(self.res.amount_untaxed, 2100000)
        self.assertEqual(self.res.service_charge_amount, 210000)
        self.assertEqual(self.res.pbjt_amount, 231000)
        self.assertEqual(self.res.grand_total, 2541000)

    def test_rate_plan_nett_wajib_pajak_termasuk_harga(self):
        """R45: rate plan nett dengan pajak "++" biasa ditolak."""
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env['hotel.rate.plan'].create({
                'name': 'Nett Salah Pajak',
                'room_type_id': self.deluxe.id,
                'base_rate': 1100000,
                'is_net_price': True,
            })


@tagged('post_install', '-at_install')
class TestCreateInvoiceStates(TestFolioInvoiceBase):
    """R42: Buat Invoice menolak Pending, Dibatalkan, No-show."""

    def test_pending_ditolak(self):
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            res.action_create_invoice()

    def test_dibatalkan_ditolak(self):
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        res.action_cancel()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            res.action_create_invoice()

    def test_no_show_ditolak(self):
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        res.action_no_show()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            res.action_create_invoice()

    def test_confirmed_dilanjutkan(self):
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        res.action_confirm()
        res.action_create_invoice()
        self.assertTrue(res.invoice_ids)

    def test_tanpa_baris_baru_ditolak(self):
        """Semua baris sudah ditagih -> tombol kedua tanpa charge susulan
        ditolak, bukan menghasilkan invoice kosong."""
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        res.action_confirm()
        res.action_create_invoice()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            res.action_create_invoice()


@tagged('post_install', '-at_install')
class TestInvoiceAndJournal(TestFolioInvoiceBase):
    """R43-R44: isi invoice dan jurnal posting — contoh varian A PRD
    bagian 9.4 (jurnal seimbang 2.541.000)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.res = cls._create_reservation(cls.plan_nett, D_SENIN, D_RABU)
        cls._add_folio(cls.res, cls.product_laundry, 1, 50000, 'laundry')
        cls._add_folio(cls.res, cls.product_minibar, 2, 25000, 'minibar')
        cls.res.action_confirm()
        cls.move = cls.res.action_create_invoice()
        cls.invoice = cls.res.invoice_ids

    def _account_credit(self, account):
        lines = self.invoice.line_ids.filtered(
            lambda l: l.account_id == account)
        return sum(lines.mapped('credit')) - sum(lines.mapped('debit'))

    def _account_debit(self, account):
        lines = self.invoice.line_ids.filtered(
            lambda l: l.account_id == account)
        return sum(lines.mapped('debit')) - sum(lines.mapped('credit'))

    def test_invoice_out_dengan_total_benar(self):
        self.assertEqual(self.invoice.move_type, 'out_invoice')
        self.assertEqual(self.invoice.amount_total, 2541000)
        # Satu baris per malam + laundry + minibar (tanpa diskon/extra)
        self.assertEqual(len(self.invoice.invoice_line_ids), 4)

    def test_jurnal_seimbang(self):
        debit = sum(self.invoice.line_ids.mapped('debit'))
        credit = sum(self.invoice.line_ids.mapped('credit'))
        self.assertEqual(debit, credit)
        self.assertEqual(debit, 2541000)

    def test_jurnal_piutang_debit_pendapatan_kredit(self):
        """R44: debit Piutang; kredit Pendapatan kamar 2.000.000,
        Pendapatan lain 100.000, Hutang SC 210.000, Hutang PBJT 231.000."""
        self.assertEqual(self._account_debit(self.acc_receivable), 2541000)
        self.assertEqual(self._account_credit(self.acc_income), 2000000)
        self.assertEqual(
            self._account_credit(self.acc_income_other), 100000)
        self.assertEqual(self._account_credit(self.acc_hutang_sc), 210000)
        self.assertEqual(self._account_credit(self.acc_hutang_pbjt), 231000)

    def test_baris_ditandai_invoiced(self):
        self.assertTrue(all(n.invoiced for n in self.res.night_ids))
        self.assertTrue(all(l.invoiced for l in self.res.folio_line_ids))

    def test_malam_sudah_ditagih_beku(self):
        """R38 untuk baris malam: tarif tidak bisa diubah setelah ditagih."""
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.res.night_ids[0].rate = 999999


@tagged('post_install', '-at_install')
class TestNoDoubleBilling(TestFolioInvoiceBase):
    """R43: invoice kedua hanya berisi charge yang belum ditagih."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.res = cls._create_reservation(cls.plan_plus, D_KAMIS, D_SABTU)
        cls.res.action_confirm()
        cls.invoice1 = cls.env['account.move']
        cls.res.action_create_invoice()
        cls.invoice1 = cls.res.invoice_ids
        # Tamu menambah minibar SETELAH invoice pertama
        cls.minibar_susulan = cls._add_folio(
            cls.res, cls.product_minibar, 2, 25000, 'minibar')
        cls.res.action_create_invoice()
        cls.invoice2 = cls.res.invoice_ids - cls.invoice1

    def test_invoice_kedua_hanya_charge_baru(self):
        invoice2 = self.invoice2
        self.assertEqual(len(invoice2), 1)
        self.assertEqual(len(invoice2.invoice_line_ids), 1)
        self.assertEqual(
            invoice2.invoice_line_ids.product_id,
            self.product_minibar)
        # 50.000 + SC 5.000 + PBJT 5.500
        self.assertEqual(invoice2.amount_total, 60500)

    def test_invoice_pertama_tidak_berubah(self):
        """2 malam x 600.000 = DPP 1.200.000 + SC 120.000 + PBJT 132.000."""
        self.assertEqual(self.invoice1.amount_total, 1452000)


@tagged('post_install', '-at_install')
class TestFolioRules(TestFolioInvoiceBase):
    """R37 (charge hanya reservasi terbuka), R38 (baris ditagih tetap),
    R39 (hapus charge = Manager saja)."""

    def test_charge_di_reservasi_dibatalkan_ditolak(self):
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        res.action_cancel()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._add_folio(res, self.product_laundry, 1, 50000)

    def test_charge_di_reservasi_no_show_ditolak(self):
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        res.action_no_show()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._add_folio(res, self.product_laundry, 1, 50000)

    def _invoiced_reservation(self):
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        folio = self._add_folio(res, self.product_laundry, 1, 50000)
        res.action_confirm()
        res.action_create_invoice()
        return res, folio

    def test_baris_ditagih_tidak_bisa_diubah(self):
        _, folio = self._invoiced_reservation()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            folio.price_unit = 100000

    def test_baris_ditagih_tidak_bisa_dihapus(self):
        _, folio = self._invoiced_reservation()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            folio.unlink()

    def test_hapus_charge_hanya_manager(self):
        """R39: pengguna resepsionis tidak bisa menghapus charge yang
        belum ditagih; Manager bisa."""
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        folio = self._add_folio(res, self.product_laundry, 1, 50000)
        group_manager = self.env.ref('hotel.group_manager')
        group_reception = self.env.ref('hotel.group_reception')

        resepsionis = self.env['res.users'].create({
            'name': 'Resepsionis Uji',
            'login': 'resepsionis_uji_folio',
            'groups_id': [(6, 0, [group_reception.id,
                                  self.env.ref('base.group_user').id])],
        })
        manager = self.env['res.users'].create({
            'name': 'Manajer Uji',
            'login': 'manajer_uji_folio',
            'groups_id': [(6, 0, [group_manager.id])],
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            folio.with_user(resepsionis).unlink()
        folio.with_user(manager).unlink()
        self.assertFalse(folio.exists())

    def test_pajak_folio_dari_produk(self):
        """R40: pajak baris folio selalu ikut produk, bukan diketik."""
        res = self._create_reservation(self.plan_plus, D_KAMIS, D_JUMAT)
        folio = self._add_folio(res, self.product_laundry, 1, 50000)
        self.assertEqual(folio.tax_ids, self.taxes_plus)
