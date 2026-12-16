from datetime import timedelta

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    hotel_dp_percent = fields.Float(
        string='Persentase DP Reservasi (%)',
        default=30.0,
        help='Besar DP (down payment) yang diminta saat reservasi, '
             'dihitung dari total tagihan (grand total) dan dibulatkan '
             'ke atas ke ribuan terdekat. Bawaan 30% (bacaan Pertemuan 5).')
    hotel_checkout_hour = fields.Float(
        string='Jam Check-out Hotel',
        default=12.0,
        help='Jam batas check-out pada tanggal check-out (jam hotel, '
             'bukan UTC). Melewati jam ini tamu dianggap late check-out '
             'dan dikenakan denda (varian A, LIK-04).')
    hotel_late_checkout_product_id = fields.Many2one(
        'product.product', string='Produk Denda Late Check-out',
        default=lambda self: self.env.ref(
            'hotel.product_late_checkout', raise_if_not_found=False),
        help='Produk untuk charge denda late check-out — pajaknya '
             'menentukan pajak denda (harus pajak "++" hotel).')
    hotel_no_show_product_id = fields.Many2one(
        'product.product', string='Produk Denda No-show',
        default=lambda self: self.env.ref(
            'hotel.product_no_show', raise_if_not_found=False),
        help='Produk untuk charge denda no-show saat night audit — '
             'pajaknya menentukan pajak denda (pajak "++" hotel).')


    def hotel_business_date(self):
        """Hari bisnis aktif perusahaan: audit terakhir + 1 hari.
        Bila belum ada night audit sama sekali, hari kalender hari ini
        (zona waktu user, bukan UTC server)."""
        self.ensure_one()
        audit = self.sudo().hotel_audit_date
        if audit:
            return audit + timedelta(days=1)
        return fields.Date.context_today(self)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    hotel_dp_percent = fields.Float(
        related='company_id.hotel_dp_percent', readonly=False)
    hotel_checkout_hour = fields.Float(
        related='company_id.hotel_checkout_hour', readonly=False)
    hotel_late_checkout_product_id = fields.Many2one(
        related='company_id.hotel_late_checkout_product_id', readonly=False)
    hotel_no_show_product_id = fields.Many2one(
        related='company_id.hotel_no_show_product_id', readonly=False)
