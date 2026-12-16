from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    hotel_reservation_id = fields.Many2one(
        'hotel.reservation', string='Reservasi Hotel',
        ondelete='restrict', index=True, copy=False,
        help='Reservasi yang dibayar oleh pembayaran ini. Reservasi '
             'Pending otomatis menjadi Confirmed saat pembayaran '
             'pertama diposting (bacaan Pertemuan 5).')

    @api.constrains('hotel_reservation_id', 'partner_id')
    def _check_partner_matches_reservation(self):
        """Pembayaran reservasi harus atas nama pihak yang ditagih —
        tamu reservasi biasa, atau perusahaan untuk reservasi korporat
        (piutangnya memang dipegang perusahaan)."""
        for payment in self:
            reservation = payment.hotel_reservation_id
            if (reservation and payment.partner_id
                    and payment.partner_id != reservation.invoice_partner_id):
                raise ValidationError(
                    'Pembayaran atas nama %s tidak cocok dengan pihak '
                    'yang ditagih reservasi %s (%s).' % (
                        payment.partner_id.display_name,
                        reservation.name,
                        reservation.invoice_partner_id.display_name))

    def action_post(self):
        """Posting pembayaran reservasi:
        1. Reservasi Pending otomatis menjadi Confirmed saat pembayaran
           pertama diposting (bacaan Pertemuan 5 bagian 1).
        2. Pembayaran yang dicatat SETELAH invoice terbit langsung
           dijodohkan dengan invoice saat diposting."""
        posted = super().action_post()
        for payment in self.filtered('hotel_reservation_id'):
            reservation = payment.hotel_reservation_id
            if reservation.state == 'pending':
                reservation.action_confirm()
            reservation._reconcile_payments()
        return posted

    @api.ondelete(at_uninstall=False)
    def _unlink_except_linked_reservation_posted(self):
        """Pembayaran yang sudah diposting dan terikat reservasi tidak
        boleh dihapus begitu saja — saldo bayar tamu harus punya jejak."""
        for payment in self:
            if (payment.hotel_reservation_id
                    and payment.state in ('posted', 'in_process', 'paid')
                    and not self.env.su):
                raise ValidationError(
                    'Pembayaran yang sudah diposting dan terikat '
                    'reservasi %s tidak boleh dihapus. Gunakan refund.'
                    % payment.hotel_reservation_id.name)
