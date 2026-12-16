from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    hotel_dp_percent = fields.Float(
        string='Persentase DP Reservasi (%)',
        default=30.0,
        help='Besar DP (down payment) yang diminta saat reservasi, '
             'dihitung dari total tagihan (grand total) dan dibulatkan '
             'ke atas ke ribuan terdekat. Bawaan 30% (bacaan Pertemuan 5).')
