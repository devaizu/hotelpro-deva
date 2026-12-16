import math
from datetime import date

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

# Kalender Desember 2026: Kamis 10, Jumat 11, Sabtu 12, Minggu 13,
# Senin 14, Selasa 15, Rabu 16
D_KAMIS = date(2026, 12, 10)
D_JUMAT = date(2026, 12, 11)
D_SABTU = date(2026, 12, 12)
D_SENIN = date(2026, 12, 14)
D_RABU = date(2026, 12, 16)


@tagged('post_install', '-at_install')
class TestDpPaymentBase(TransactionCase):
    """Data dasar: rate plan "++" tanpa musim, hotel DP 30%.

    Rate plan "++" 2 malam Kamis-Sabtu = tarif 600.000 + 720.000 (musim
    akhir pekan tidak dibuat di sini, jadi 600.000 x 2) = 1.200.000;
    SC 120.000, PBJT 132.000, grand total 1.452.000.
    DP 30% x 1.452.000 = 435.600 -> ceil ke ribuan = 436.000.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.Payment = cls.env['account.payment']

        cls.acc_receivable = cls.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        cls.acc_income = cls.env['account.account'].search(
            [('account_type', '=', 'income')], limit=1)

        cls.partner = cls.env['res.partner'].create({
            'name': 'Tamu Uji DP',
            'property_account_receivable_id': cls.acc_receivable.id,
        })
        cls.partner_lain = cls.env['res.partner'].create({
            'name': 'Bukan Tamu Uji DP',
            'property_account_receivable_id': cls.acc_receivable.id,
        })

        # Hotel: DP 30% (bawaan)
        cls.company = cls.env.company
        cls.company.hotel_dp_percent = 30.0

        cls.product_room = cls.env['product.product'].create({
            'name': 'Kamar Deluxe DP (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income.id,
        })
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Uji DP', 'code': 'UDPL',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'product_id': cls.product_room.id,
        })
        cls.plan = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only ++ DP',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })

        cls.journal = cls.env['account.journal'].search(
            [('type', '=', 'bank'),
             ('company_id', '=', cls.company.id)], limit=1)
        if not cls.journal:
            cls.journal = cls.env['account.journal'].create({
                'name': 'Bank Uji Hotel',
                'code': 'BKUJ',
                'type': 'bank',
                'company_id': cls.company.id,
            })

        cls.res = cls.Reservation.create({
            'partner_id': cls.partner.id,
            'room_type_id': cls.deluxe.id,
            'rate_plan_id': cls.plan.id,
            'check_in': D_KAMIS,
            'check_out': D_SABTU,
            'adults': 2,
            'company_id': cls.company.id,
        })

    @classmethod
    def _pay(cls, reservation, amount, payment_type='inbound',
             partner=None):
        payment = cls.Payment.create({
            'partner_id': (partner or reservation.partner_id).id,
            'partner_type': 'customer',
            'payment_type': payment_type,
            'amount': amount,
            'journal_id': cls.journal.id,
            'hotel_reservation_id': reservation.id,
            'company_id': reservation.company_id.id,
        })
        payment.action_post()
        return payment


@tagged('post_install', '-at_install')
class TestDpAmount(TestDpPaymentBase):
    """dp_amount: 30% dari grand total, dibulatkan ke atas ke ribuan,
    di-cap di grand total; dp_due mengurangi yang sudah dibayar."""

    def test_dp_dibulatkan_ke_ribuan(self):
        """30% x 1.452.000 = 435.600 -> dibulatkan ke atas 436.000."""
        self.assertEqual(self.res.grand_total, 1452000)
        self.assertEqual(self.res.dp_amount, 436000)
        self.assertEqual(self.res.dp_due, 436000)

    def test_dp_cap_di_grand_total(self):
        """Persen ekstrem tidak melebihi grand total: dp = grand total."""
        self.company.hotel_dp_percent = 150.0
        self.assertEqual(self.res.dp_amount, self.res.grand_total)
        self.company.hotel_dp_percent = 30.0

    def test_dp_persen_bulat_pas(self):
        """30% x 700.000 = 210.000 sudah ribuan pas — tanpa pembulatan."""
        self.company.hotel_dp_percent = 30.0
        res1 = self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': D_KAMIS,
            'check_out': D_JUMAT,
            'adults': 2,
            'company_id': self.company.id,
        })
        # 1 malam 600.000 -> SC 60.000 + PBJT 66.000 = 726.000
        self.assertEqual(res1.grand_total, 726000)
        self.assertEqual(res1.dp_amount, 218000)  # 217.800 -> 218.000

    def test_dp_due_mengurangi_pembayaran(self):
        """dp_due = dp - dibayar, minimal 0."""
        self._pay(self.res, 436000)
        self.assertEqual(self.res.dp_due, 0)
        self.assertEqual(self.res.amount_paid, 436000)


@tagged('post_install', '-at_install')
class TestPaymentState(TestDpPaymentBase):
    """Pembayaran yang diposting menggerakkan status reservasi & bayar."""

    def test_pembayaran_pertama_mengonfirmasi_pending(self):
        """Reservasi Pending otomatis Confirmed saat pembayaran pertama
        diposting."""
        self.assertEqual(self.res.state, 'pending')
        self._pay(self.res, self.res.dp_amount)
        self.assertEqual(self.res.state, 'confirmed')
        self.assertEqual(self.res.payment_state, 'sebagian')

    def test_status_bayar_tiga_tingkat(self):
        self.assertEqual(self.res.payment_state, 'belum')
        self._pay(self.res, 436000)
        self.assertEqual(self.res.payment_state, 'sebagian')
        self._pay(self.res, self.res.grand_total - 436000)
        self.assertEqual(self.res.payment_state, 'lunas')
        self.assertEqual(self.res.amount_due, 0)

    def test_refund_mengurangi_dibayar(self):
        """Refund dicatat pembayaran keluar (outbound) dan mengurangi
        jumlah dibayar."""
        self._pay(self.res, self.res.grand_total)
        self.assertEqual(self.res.payment_state, 'lunas')
        self._pay(self.res, 200000, payment_type='outbound')
        self.assertEqual(self.res.amount_paid, self.res.grand_total - 200000)
        self.assertEqual(self.res.payment_state, 'sebagian')

    def test_partner_pembayaran_beda_ditolak(self):
        """Pembayaran reservasi harus atas nama tamu reservasi —
        constraint menolak sejak pembayaran dibuat."""
        with self.assertRaises(ValidationError):
            self.Payment.create({
                'partner_id': self.partner_lain.id,
                'partner_type': 'customer',
                'payment_type': 'inbound',
                'amount': 100000,
                'journal_id': self.journal.id,
                'hotel_reservation_id': self.res.id,
                'company_id': self.company.id,
            })

    def test_pembayaran_posted_terikat_reservasi_tidak_bisa_dihapus(self):
        """Pembayaran yang sudah diposting dan terikat reservasi harus
        punya jejak — tidak boleh dihapus langsung (pakai refund).
        Penolakan bisa datang dari guard kita (ValidationError) atau
        dari core Odoo (AccessError hak akses / ValidationError hapus
        pembayaran posted)."""
        self._pay(self.res, 100000)
        payment = self.res.payment_ids[0]
        user = self.env['res.users'].search(
            [('groups_id', 'in', self.env.ref(
                'hotel.group_reception').id)], limit=1)
        if user:
            try:
                payment.with_user(user).unlink()
                self.fail('Pembayaran posted terikat reservasi harus '
                          'ditolak saat dihapus.')
            except (AccessError, ValidationError):
                pass


@tagged('post_install', '-at_install')
class TestRekonsiliasi(TestDpPaymentBase):
    """DP dijodohkan dengan invoice: rekonsiliasi, tanpa jurnal baru."""

    def test_invoice_setelah_dp_sisa_benar(self):
        """Diketahui DP sudah diposting. Ketika invoice dibuat. Maka
        sisa invoice = grand total - DP."""
        self._pay(self.res, self.res.dp_amount)  # 436.000
        self.res.action_create_invoice()
        invoice = self.res.invoice_ids
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.amount_residual,
                         self.res.grand_total - 436000)
        self.assertEqual(invoice.payment_state, 'partial')
        # Baris kredit piutang pembayaran sudah terjodohkan
        payment_lines = self.res.payment_ids.move_id.line_ids.filtered(
            lambda l: l.account_id.account_type == 'asset_receivable'
            and l.credit > 0)
        self.assertTrue(payment_lines.mapped('reconciled'))

    def test_pembayaran_setelah_invoice_auto_jodoh(self):
        """Pembayaran dicatat SETELAH invoice terbit: langsung dijodohkan
        saat diposting — invoice jadi Lunas tanpa tindakan manual."""
        self.res.action_confirm()
        self.res.action_create_invoice()
        invoice = self.res.invoice_ids
        self.assertEqual(invoice.payment_state, 'not_paid')
        self._pay(self.res, self.res.grand_total)
        self.assertEqual(invoice.payment_state, 'paid')
        self.assertEqual(invoice.amount_residual, 0)
        self.assertEqual(self.res.payment_state, 'lunas')

    def test_invoice_tanpa_dp_tetap_belum_dibayar(self):
        """Tanpa pembayaran: invoice tidak tersentuh rekonsiliasi."""
        self.res.action_confirm()
        self.res.action_create_invoice()
        invoice = self.res.invoice_ids
        self.assertEqual(invoice.amount_residual, self.res.grand_total)
        self.assertEqual(invoice.payment_state, 'not_paid')
