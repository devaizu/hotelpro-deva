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
