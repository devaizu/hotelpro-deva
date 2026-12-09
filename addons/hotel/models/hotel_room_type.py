from datetime import timedelta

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

    @api.model
    def get_detail_availability(self, start_date=None):
        """Data tabel Detail Availability: 7 tanggal, kolom dinamis per
        tipe kamar (tipe baru otomatis muncul di sisi kanan).

        Nilai sel = kamar yang bisa dijual - reservasi pemegang stok
        (R29-R31). None berarti tipe belum punya kamar terdaftar.
        Logika di model; view OWL hanya menggambar.
        """
        start = (fields.Date.to_date(start_date) if start_date
                 else fields.Date.context_today(self))
        dates = [start + timedelta(days=i) for i in range(7)]
        end_exclusive = dates[-1] + timedelta(days=1)
        Reservation = self.env['hotel.reservation']
        stock_states = Reservation.STOCK_STATES

        types = self.search([], order='id')
        type_lines = []
        for room_type in types:
            sellable = self.env['hotel.room'].search_count([
                ('room_type_id', '=', room_type.id),
                ('room_status', 'not in', ['maintenance', 'blocked']),
            ])
            holders_by_date = {}
            reservations = Reservation.sudo().search([
                ('room_type_id', '=', room_type.id),
                ('state', 'in', stock_states),
                ('check_in', '<', end_exclusive),
                ('check_out', '>', start),
            ])
            for res in reservations:
                day = res.check_in
                while day < res.check_out:
                    if start <= day < end_exclusive:
                        holders_by_date[day] = holders_by_date.get(day, 0) + 1
                    day += timedelta(days=1)
            type_lines.append({
                'id': room_type.id,
                'code': room_type.code,
                'name': room_type.name,
                'sellable': sellable,
                'holders_by_date': holders_by_date,
            })

        rows = []
        for day in dates:
            cells = []
            total = 0
            for line in type_lines:
                sellable = line['sellable']
                if not sellable:
                    cells.append({
                        'type_id': line['id'],
                        'code': line['code'],
                        'available': None,
                    })
                    continue
                available = sellable - line['holders_by_date'].get(day, 0)
                total += available
                cells.append({
                    'type_id': line['id'],
                    'code': line['code'],
                    'available': available,
                })
            rows.append({
                'date': fields.Date.to_string(day),
                'total': total,
                'cells': cells,
            })
        return {
            'start_date': fields.Date.to_string(start),
            'dates': [fields.Date.to_string(d) for d in dates],
            'types': [
                {'id': t['id'], 'code': t['code'], 'name': t['name']}
                for t in type_lines
            ],
            'rows': rows,
        }
