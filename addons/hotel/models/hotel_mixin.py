from odoo import fields, models


class HotelCurrencyMixin(models.AbstractModel):
    """Mixin: field mata uang untuk semua model yang memakai Monetary.

    Semua uang di modul ini dalam Rupiah (IDR) dan memakai field Monetary
    sesuai aturan project (CLAUDE.md), bukan Float.
    """
    _name = 'hotel.currency.mixin'
    _description = 'Mixin Mata Uang Hotel'

    currency_id = fields.Many2one(
        'res.currency',
        string='Mata Uang',
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
