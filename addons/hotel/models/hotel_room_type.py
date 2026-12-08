from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HotelRoomType(models.Model):
    _name = 'hotel.room.type'
    _description = 'Tipe Kamar'
    _inherit = ['hotel.currency.mixin']
    _order = 'name'

    name = fields.Char(string='Nama', required=True)
    code = fields.Char(string='Kode', required=True)
    base_occupancy = fields.Integer(
        string='Kapasitas Bawaan',
        required=True,
        default=2,
        help='Jumlah tamu yang sudah termasuk tarif dasar.',
    )
    max_occupancy = fields.Integer(
        string='Kapasitas Maksimal',
        required=True,
        default=2,
        help='Batas atas jumlah tamu. Tamu di atas kapasitas bawaan '
             'dikenakan biaya tambahan.',
    )
    base_rate = fields.Monetary(string='Tarif Dasar per Malam', required=True)
    extra_adult_charge = fields.Monetary(string='Biaya Tamu Tambahan (Dewasa)')
    extra_child_charge = fields.Monetary(string='Biaya Tamu Tambahan (Anak)')

    room_ids = fields.One2many('hotel.room', 'room_type_id', string='Daftar Kamar')
    rate_plan_ids = fields.One2many('hotel.rate.plan', 'room_type_id', string='Rate Plan')

    _sql_constraints = [
        (
            'code_uniq',
            'unique(code)',
            'Kode tipe kamar harus unik.',
        ),
    ]

    @api.constrains('base_occupancy', 'max_occupancy')
    def _check_capacity(self):
        for room_type in self:
            if room_type.base_occupancy < 1:
                raise ValidationError('Kapasitas bawaan minimal 1 tamu.')
            if room_type.max_occupancy < room_type.base_occupancy:
                raise ValidationError(
                    'Kapasitas maksimal tidak boleh lebih kecil '
                    'dari kapasitas bawaan.'
                )
