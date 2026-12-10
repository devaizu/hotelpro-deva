from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HotelRoomClosure(models.Model):
    _name = 'hotel.room.closure'
    _description = 'Penutupan Kamar'
    _order = 'date_from, id'

    room_id = fields.Many2one(
        'hotel.room',
        string='Kamar',
        required=True,
        ondelete='cascade',
        index=True,
    )
    date_from = fields.Date(string='Mulai Ditutup', required=True)
    date_to = fields.Date(
        string='Selesai Ditutup',
        required=True,
        help='Tanggal terakhir kamar ditutup — malam dengan tanggal ini '
             'tetap tertutup.',
    )
    reason = fields.Char(string='Alasan')

    @api.depends('room_id.name', 'date_from', 'date_to')
    def _compute_display_name(self):
        for closure in self:
            closure.display_name = '%s: %s s/d %s' % (
                closure.room_id.name or '?',
                closure.date_from or '?',
                closure.date_to or '?',
            )

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for closure in self:
            if closure.date_to < closure.date_from:
                raise ValidationError(
                    'Tanggal selesai penutupan tidak boleh sebelum '
                    'tanggal mulainya.')

    # ---------------------------------------------------------------
    # R31: kamar yang ditutup pada tanggal itu tidak dihitung stok
    # ---------------------------------------------------------------

    def _closed_count(self, sellable_room_ids, night):
        """Jumlah kamar (dari daftar kamar layak jual) yang sedang
        ditutup pada malam `night`. Penutupan atas kamar yang memang
        tidak dijual (Perbaikan/Diblokir) tidak dihitung dua kali."""
        if not sellable_room_ids:
            return 0
        return self.search_count([
            ('room_id', 'in', list(sellable_room_ids)),
            ('date_from', '<=', night),
            ('date_to', '>=', night),
        ])
