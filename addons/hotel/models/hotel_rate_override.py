from odoo import fields, models


class HotelRateOverride(models.Model):
    _name = 'hotel.rate.override'
    _description = 'Override Tarif per Tanggal'
    _inherit = ['hotel.currency.mixin']

    rate_plan_id = fields.Many2one(
        'hotel.rate.plan',
        string='Rate Plan',
        required=True,
        ondelete='cascade',
    )
    date = fields.Date(string='Tanggal', required=True)
    fixed_rate = fields.Monetary(string='Tarif Tetap', required=True)

    _sql_constraints = [
        (
            'date_uniq_per_plan',
            'unique(rate_plan_id, date)',
            'Sudah ada override untuk tanggal ini pada rate plan tersebut.',
        ),
    ]
