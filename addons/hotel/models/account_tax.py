from odoo import fields, models


class AccountTax(models.Model):
    _inherit = 'account.tax'

    hotel_is_service_charge = fields.Boolean(
        string='Service Charge Hotel',
        help='Tandai pajak service charge hotel. Ringkasan reservasi memakai '
             'penanda ini untuk memisahkan service charge dari PBJT, bukan '
             'dengan mencocokkan nama atau tarif pajak.',
    )
