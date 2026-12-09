from datetime import timedelta

from odoo import api, fields, models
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

    # ---------------------------------------------------------------
    # Room Plan: keterisian kamar saat ini
    # ---------------------------------------------------------------

    current_reservation_id = fields.Many2one(
        'hotel.reservation',
        string='Reservasi Menginap',
        compute='_compute_occupancy',
        search='_search_occupancy',
        help='Reservasi berstatus Check-in yang sedang menempati kamar ini.',
    )
    current_guest_names = fields.Char(
        string='Tamu Saat Ini',
        compute='_compute_occupancy',
        search='_search_guest',
        help='Nama tamu yang sedang menginap (untuk tampilan Room Plan).',
    )
    current_checkout = fields.Date(
        string='Check-out',
        compute='_compute_occupancy',
        help='Tanggal check-out tamu yang sedang menginap.',
    )

    def _compute_occupancy(self):
        """Keterisian kamar saat ini: reservasi berstatus Check-in.
        Non-stored: dihitung setiap dibaca supaya Room Plan selalu segar."""
        for room in self:
            reservation = self.env['hotel.reservation'].sudo().search([
                ('room_id', '=', room.id),
                ('state', '=', 'check_in'),
            ], limit=1)
            room.current_reservation_id = reservation
            room.current_guest_names = reservation.partner_id.name or False
            room.current_checkout = reservation.check_out or False

    def _search_occupancy(self, operator, value):
        """Filter Terisi/Kosong: kamar milik reservasi berstatus Check-in."""
        occupied_room_ids = self.env['hotel.reservation'].sudo().search([
            ('state', '=', 'check_in'),
        ]).room_id.ids
        want_occupied = (operator == '=' and value) or \
                        (operator == '!=' and not value)
        if want_occupied:
            return [('id', 'in', occupied_room_ids)]
        return [('id', 'not in', occupied_room_ids)]

    def _search_guest(self, operator, value):
        """Cari kamar berdasarkan nama tamu yang sedang menginap."""
        reservations = self.env['hotel.reservation'].sudo().search([
            ('state', '=', 'check_in'),
            ('partner_id.name', operator, value),
        ])
        return [('id', 'in', reservations.room_id.ids)]

    # ---------------------------------------------------------------
    # Room Plan grid: kamar x tanggal (dipakai view OWL)
    # ---------------------------------------------------------------

    @api.model
    def get_room_plan(self, start_date=None):
        """Data grid Room Plan: 7 kolom tanggal mulai `start_date`
        (default: hari ini). Sel berisi reservasi yang malamnya
        mencakup tanggal tersebut — check-out tidak mengisi sel (R1).

        Logika di model sesuai aturan project, view hanya menggambar.
        """
        start = (fields.Date.to_date(start_date) if start_date
                 else fields.Date.context_today(self))
        dates = [start + timedelta(days=i) for i in range(7)]
        end_exclusive = dates[-1] + timedelta(days=1)

        rooms = self.search([], order='floor, name')
        reservations = self.env['hotel.reservation'].sudo().search([
            ('room_id', 'in', rooms.ids),
            ('state', 'in', ['pending', 'confirmed', 'check_in']),
            ('check_in', '<', end_exclusive),
            ('check_out', '>', start),
        ])
        cell_map = {}
        for res in reservations:
            day = res.check_in
            while day < res.check_out:
                if start <= day < end_exclusive:
                    cell_map[(res.room_id.id, day)] = res
                day += timedelta(days=1)

        status_labels = dict(self._fields['room_status'].selection)
        room_lines = []
        for room in rooms:
            cells = []
            for day in dates:
                res = cell_map.get((room.id, day))
                cells.append({
                    'date': fields.Date.to_string(day),
                    'reservation_id': res.id if res else False,
                    'guest': res.partner_id.name or '' if res else '',
                    'state': res.state if res else False,
                    'nomor': res.name or '' if res else '',
                })
            room_lines.append({
                'id': room.id,
                'name': room.name,
                'floor': room.floor,
                'room_type_code': room.room_type_id.code or '',
                'room_status': room.room_status,
                'room_status_label': status_labels.get(room.room_status),
                # Baris merah selama kamar Perbaikan/Diblokir/RUSAK —
                # kembali normal begitu statusnya diganti
                'out_of_order': (
                    room.room_status in ('maintenance', 'blocked')
                    or room.housekeeping_status == 'broken'),
                'cells': cells,
            })
        return {
            'start_date': fields.Date.to_string(start),
            'dates': [fields.Date.to_string(d) for d in dates],
            'rooms': room_lines,
        }
