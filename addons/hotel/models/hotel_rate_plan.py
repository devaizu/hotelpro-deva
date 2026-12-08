from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HotelRatePlan(models.Model):
    _name = 'hotel.rate.plan'
    _description = 'Rate Plan'
    _inherit = ['hotel.currency.mixin']
    _order = 'room_type_id, name'

    name = fields.Char(string='Nama', required=True)
    room_type_id = fields.Many2one(
        'hotel.room.type',
        string='Tipe Kamar',
        required=True,
        ondelete='restrict',
    )
    meal_package = fields.Selection(
        selection=[
            ('none', 'Tanpa Makan'),
            ('breakfast', 'Dengan Sarapan'),
            ('half_board', 'Half Board'),
            ('full_board', 'Full Board'),
        ],
        string='Paket Makan',
        required=True,
        default='none',
    )
    base_rate = fields.Monetary(string='Tarif Dasar', required=True)
    is_default = fields.Boolean(string='Default')

    season_ids = fields.One2many(
        'hotel.rate.season', 'rate_plan_id', string='Musim Tarif')
    override_ids = fields.One2many(
        'hotel.rate.override', 'rate_plan_id', string='Override per Tanggal')

    @api.constrains('room_type_id', 'is_default')
    def _check_single_default(self):
        for plan in self:
            if not plan.is_default:
                continue
            other_default = self.search_count([
                ('room_type_id', '=', plan.room_type_id.id),
                ('is_default', '=', True),
                ('id', '!=', plan.id),
            ])
            if other_default:
                raise ValidationError(
                    'Hanya boleh satu rate plan default per tipe kamar. '
                    'Matikan penanda default di rate plan lain terlebih dahulu.'
                )
