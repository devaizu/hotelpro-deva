from odoo import fields, models
from odoo.exceptions import AccessError


class HotelRoom(models.Model):
    _name = 'hotel.room'
    _description = 'Kamar Fisik'
    _order = 'name'

    name = fields.Char(string='Nomor Kamar', required=True)
    floor = fields.Integer(string='Lantai', default=1)
    room_type_id = fields.Many2one(
        'hotel.room.type',
        string='Tipe Kamar',
        required=True,
        ondelete='restrict',
    )
    room_status = fields.Selection(
        selection=[
            ('available', 'Tersedia'),
            ('occupied', 'Terisi'),
            ('maintenance', 'Perbaikan'),
            ('blocked', 'Diblokir'),
        ],
        string='Status Kamar',
        required=True,
        default='available',
    )
    housekeeping_status = fields.Selection(
        selection=[
            ('clean', 'Bersih'),
            ('dirty', 'Kotor'),
            ('cleaning', 'Sedang Dibersihkan'),
            ('inspection', 'Inspeksi'),
            ('broken', 'Rusak'),
        ],
        string='Status Housekeeping',
        required=True,
        default='clean',
    )

    _sql_constraints = [
        (
            'name_uniq',
            'unique(name)',
            'Nomor kamar harus unik.',
        ),
    ]

    def write(self, vals):
        # Pembatasan field untuk grup Housekeeping (dokumen 02,
        # matriks hotel.room): hanya boleh mengubah status kebersihan.
        # Dicek di model, bukan di view, supaya panggilan API ikut terkunci.
        user = self.env.user
        is_housekeeping_only = (
            user.has_group('hotel.group_housekeeping')
            and not user.has_group('hotel.group_reception')
        )
        if is_housekeeping_only:
            forbidden = set(vals) - {'housekeeping_status'}
            if forbidden:
                raise AccessError(
                    'Housekeeping hanya boleh mengubah status kebersihan '
                    'kamar.')
        return super().write(vals)
