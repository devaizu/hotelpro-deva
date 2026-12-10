from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HotelReservation(models.Model):
    _name = 'hotel.reservation'
    _description = 'Reservasi Kamar'
    _inherit = ['hotel.currency.mixin']
    _order = 'check_in desc, id desc'

    name = fields.Char(
        string='Nomor Reservasi',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('hotel.reservation'),
    )
    partner_id = fields.Many2one(
        'res.partner', string='Tamu', required=True, ondelete='restrict')
    room_type_id = fields.Many2one(
        'hotel.room.type', string='Tipe Kamar', required=True, ondelete='restrict')
    rate_plan_id = fields.Many2one(
        'hotel.rate.plan', string='Rate Plan', required=True, ondelete='restrict')
    room_id = fields.Many2one(
        'hotel.room', string='Kamar Fisik', ondelete='restrict',
        help='Boleh kosong sampai check-in. Wajib sudah ditetapkan '
             'paling lambat saat check-in.')
    check_in = fields.Date(string='Check-in', required=True)
    check_out = fields.Date(string='Check-out', required=True)
    adults = fields.Integer(string='Dewasa', required=True, default=1)
    children = fields.Integer(string='Anak', default=0)
    children_below_6 = fields.Integer(
        string='Anak di Bawah 6 Tahun',
        default=0,
        help='Varian B: anak di bawah 6 tahun gratis dan tidak dikenakan '
             'biaya tambahan. Anak 6-12 tahun dikenakan biaya tambahan '
             'anak. Di atas 12 tahun input sebagai dewasa.')
    state = fields.Selection(
        selection=[
            ('pending', 'Pending'),
            ('confirmed', 'Confirmed'),
            ('check_in', 'Check-in'),
            ('checked_out', 'Check-out'),
            ('cancelled', 'Dibatalkan'),
            ('no_show', 'No-show'),
        ],
        string='Status',
        required=True,
        default='pending',
        copy=False,
    )
    night_ids = fields.One2many(
        'hotel.reservation.night', 'reservation_id', string='Rincian Malam')
    available_room_ids = fields.Many2many(
        'hotel.room',
        string='Kamar Tersedia',
        compute='_compute_available_room_ids',
        help='Kamar milik tipe reservasi yang layak jual dan tidak '
             'dipakai reservasi lain pada rentang tanggal ini — untuk '
             'memfilter dropdown pemilihan kamar di form.',
    )
    room_subtotal = fields.Monetary(
        string='Subtotal Kamar',
        compute='_compute_room_subtotal',
        store=True,
        help='Jumlah tarif semua malam. Tarif per malam sudah memuat '
             'efek override dan musim (rincian di tab Rincian Malam).')
    discount_amount = fields.Monetary(
        string='Diskon Menginap Panjang',
        compute='_compute_discount_amount',
        store=True,
        help='Varian C: menginap 7 malam atau lebih mendapat diskon 10% '
             'dari tarif kamar. Biaya tamu tambahan tidak didiskon.')
    discount_percent = fields.Float(
        string='Persentase Diskon (%)',
        compute='_compute_discount_amount',
        store=True,
        help='10% bila menginap 7 malam atau lebih, selain itu 0.')
    extra_charge_amount = fields.Monetary(
        string='Biaya Tamu Tambahan',
        compute='_compute_extra_charge_amount',
        store=True,
        help='Total biaya tamu di atas kapasitas bawaan (dewasa dan '
             'anak 6-12 tahun) untuk seluruh malam. Tidak didiskon.')
    total_amount = fields.Monetary(
        string='Grand Total',
        compute='_compute_total_amount',
        store=True)

    # ---------------------------------------------------------------
    # Hitungan tarif
    # ---------------------------------------------------------------

    def _get_night_rate(self, night_date):
        """Tarif satu malam + asalnya. Urutan: override > musim prioritas
        tertinggi > tarif dasar rate plan (aturan R3-R5)."""
        self.ensure_one()
        override = self.env['hotel.rate.override'].search([
            ('rate_plan_id', '=', self.rate_plan_id.id),
            ('date', '=', night_date),
        ], limit=1)
        if override:
            return override.fixed_rate, 'override'
        seasons = self.rate_plan_id.season_ids.filtered(
            lambda s: s.matches_day(night_date)
        ).sorted('priority', reverse=True)
        if seasons:
            season = seasons[0]
            if season.adjustment_type == 'fixed':
                return season.fixed_rate, 'season'
            rate = self.rate_plan_id.base_rate * (1 + season.percent_value / 100.0)
            return self.currency_id.round(rate), 'season'
        return self.rate_plan_id.base_rate, 'base'

    def _extra_guests(self):
        """Jumlah tamu di atas kapasitas bawaan: (dewasa, anak berbayar).

        Varian B: anak di bawah 6 tahun gratis dan tidak dihitung sebagai
        tamu tambahan berbayar; hanya anak 6-12 tahun yang berbayar.
        Kapasitas bawaan diisi dewasa lebih dulu, sisanya anak 6-12;
        kelebihan setelah itu dihitung sebagai tamu tambahan (R7).
        """
        self.ensure_one()
        base = self.room_type_id.base_occupancy
        paid_children = self.children - self.children_below_6
        extra_total = max(0, (self.adults + paid_children) - base)
        extra_adults = min(extra_total, max(0, self.adults - base))
        extra_children = extra_total - extra_adults
        return extra_adults, extra_children

    @api.depends('night_ids', 'night_ids.rate')
    def _compute_room_subtotal(self):
        """Subtotal kamar = jumlah tarif semua malam (R6)."""
        for reservation in self:
            reservation.room_subtotal = reservation.currency_id.round(
                sum(reservation.night_ids.mapped('rate')))

    @api.depends('night_ids', 'night_ids.rate')
    def _compute_discount_amount(self):
        """Varian C: diskon 10% dari tarif kamar untuk menginap >= 7 malam.
        Hanya atas tarif kamar — biaya tamu tambahan tidak didiskon."""
        for reservation in self:
            nights_total = sum(reservation.night_ids.mapped('rate'))
            if len(reservation.night_ids) >= 7:
                reservation.discount_percent = 10.0
                reservation.discount_amount = reservation.currency_id.round(
                    nights_total * 0.10)
            else:
                reservation.discount_percent = 0.0
                reservation.discount_amount = 0.0

    @api.depends('adults', 'children', 'children_below_6',
                 'room_type_id.base_occupancy',
                 'room_type_id.extra_adult_charge',
                 'room_type_id.extra_child_charge', 'night_ids')
    def _compute_extra_charge_amount(self):
        """Biaya tamu tambahan untuk seluruh malam (R7), tanpa diskon."""
        for reservation in self:
            extra_adults, extra_children = reservation._extra_guests()
            extra_per_night = (
                extra_adults * reservation.room_type_id.extra_adult_charge
                + extra_children * reservation.room_type_id.extra_child_charge
            )
            reservation.extra_charge_amount = reservation.currency_id.round(
                extra_per_night * len(reservation.night_ids))

    @api.depends('room_subtotal', 'discount_amount', 'extra_charge_amount')
    def _compute_total_amount(self):
        """Grand Total = Subtotal Kamar - Diskon + Biaya Tamu Tambahan."""
        for reservation in self:
            reservation.total_amount = reservation.currency_id.round(
                reservation.room_subtotal
                - reservation.discount_amount
                + reservation.extra_charge_amount)

    # ---------------------------------------------------------------
    # Sinkronisasi baris malam
    # ---------------------------------------------------------------

    def _sync_nights(self):
        """Samakan baris malam dengan rentang tanggal.

        Malam = tanggal check-in s/d sehari sebelum check-out (R1-R2).
        Baris yang sudah ada dipertahankan tarifnya (R5); hanya baris
        di luar rentang yang dihapus dan tanggal baru yang dibuat.
        """
        Night = self.env['hotel.reservation.night'].sudo()
        for reservation in self:
            if not (reservation.check_in and reservation.check_out):
                continue
            expected = []
            day = reservation.check_in
            while day < reservation.check_out:
                expected.append(day)
                day += timedelta(days=1)
            existing = {night.date: night for night in reservation.night_ids}
            expected_set = set(expected)
            reservation.night_ids.filtered(
                lambda n: n.date not in expected_set
            ).sudo().unlink()
            for day in expected:
                if day not in existing:
                    rate, source = reservation._get_night_rate(day)
                    Night.create({
                        'reservation_id': reservation.id,
                        'date': day,
                        'rate': rate,
                        'rate_source': source,
                    })

    def _recompute_all_night_rates(self):
        """Hitung ulang tarif SEMUA malam — hanya saat tipe kamar atau
        rate plan diganti (aturan R5)."""
        for reservation in self:
            for night in reservation.night_ids:
                rate, source = reservation._get_night_rate(night.date)
                night.sudo().write({'rate': rate, 'rate_source': source})

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # Rate plan default terisi otomatis dari tipe kamar
            if not vals.get('rate_plan_id') and vals.get('room_type_id'):
                default_plan = self.env['hotel.rate.plan'].search([
                    ('room_type_id', '=', vals['room_type_id']),
                    ('is_default', '=', True),
                ], limit=1)
                vals['rate_plan_id'] = default_plan.id
        reservations = super().create(vals_list)
        reservations._sync_nights()
        # Anti double booking: cek stok saat reservasi lahir (R29-R33)
        reservations._check_availability_with_lock()
        return reservations

    # Field yang tidak boleh berubah setelah reservasi Check-out:
    # malamnya sudah tertagih (aturan R19/R21).
    FROZEN_FIELDS = {'check_in', 'check_out', 'room_type_id', 'rate_plan_id'}

    def write(self, vals):
        for reservation in self:
            if reservation.state == 'checked_out' \
                    and self.FROZEN_FIELDS & set(vals):
                raise ValidationError(
                    'Reservasi yang sudah Check-out tidak boleh mengubah '
                    'tanggal, tipe kamar, atau rate plan karena malamnya '
                    'sudah ditagihkan.')
        res = super().write(vals)
        sync_fields = {'check_in', 'check_out', 'room_type_id', 'rate_plan_id'}
        if sync_fields & set(vals):
            for reservation in self:
                reservation._sync_nights()
            if {'room_type_id', 'rate_plan_id'} & set(vals):
                for reservation in self:
                    reservation._recompute_all_night_rates()
        # Anti double booking: aksi ubah dicek seperti buat baru (R34):
        # tanggal, tipe kamar, maupun penugasan kamar fisik.
        if (sync_fields | {'room_id'}) & set(vals):
            self._check_availability_with_lock()
        return res

    def unlink(self):
        # Aturan R22: reservasi tidak boleh dihapus; gunakan Batal/No-show.
        raise ValidationError(
            'Reservasi tidak boleh dihapus. Gunakan aksi Batal atau No-show.')

    # ---------------------------------------------------------------
    # Aksi siklus status (Kelompok 4, R16-R20)
    # ---------------------------------------------------------------

    STATE_LABELS = dict([
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('check_in', 'Check-in'),
        ('checked_out', 'Check-out'),
        ('cancelled', 'Dibatalkan'),
        ('no_show', 'No-show'),
    ])

    def _assert_state(self, expected_states, action_label):
        """Pengecekan status di METHOD, bukan di tampilan (R17).
        Panggilan lewat API sama ditolaknya dengan panggilan dari tombol."""
        for reservation in self:
            if reservation.state not in expected_states:
                allowed = ' atau '.join(
                    self.STATE_LABELS[s] for s in expected_states)
                raise ValidationError(
                    '%s hanya boleh dilakukan pada reservasi berstatus %s. '
                    'Status saat ini: %s.'
                    % (action_label, allowed, self.STATE_LABELS[reservation.state]))

    def action_confirm(self):
        """Konfirmasi: Pending -> Confirmed."""
        self._assert_state(('pending',), 'Konfirmasi')
        self.write({'state': 'confirmed'})

    def action_check_in(self):
        """Check-in: Confirmed -> Check-in. Kamar fisik wajib sudah
        ditetapkan (R18)."""
        for reservation in self:
            reservation._assert_state(('confirmed',), 'Check-in')
            if not reservation.room_id:
                raise ValidationError(
                    'Kamar fisik wajib ditetapkan sebelum check-in.')
        self.write({'state': 'check_in'})
        self.mapped('room_id').write({
            'room_status': 'occupied',
        })

    def action_check_out(self):
        """Check-out: Check-in -> Check-out. Kamar menjadi Kotor (R19)."""
        self._assert_state(('check_in',), 'Check-out')
        self.write({'state': 'checked_out'})
        self.mapped('room_id').write({
            'housekeeping_status': 'dirty',
        })

    def action_cancel(self):
        """Batal: hanya dari Pending atau Confirmed, sebelum check-in."""
        self._assert_state(('pending', 'confirmed'), 'Pembatalan')
        self.write({'state': 'cancelled'})

    def action_no_show(self):
        """No-show: hanya dari Pending atau Confirmed."""
        self._assert_state(('pending', 'confirmed'), 'No-show')
        self.write({'state': 'no_show'})

    # ---------------------------------------------------------------
    # Ketersediaan / anti double booking (Kelompok 7, R29-R36)
    # ---------------------------------------------------------------

    # Status yang memegang stok. Pending dianggap menahan stok (hold
    # aktif); Dibatalkan dan No-show melepas stok (R32). Kedaluwarsa
    # hold = fase berikutnya.
    STOCK_STATES = ['pending', 'confirmed', 'check_in', 'checked_out']

    def _nights(self):
        """Daftar tanggal malam: check-in s/d sehari sebelum check-out."""
        self.ensure_one()
        nights = []
        day = self.check_in
        while day < self.check_out:
            nights.append(day)
            day += timedelta(days=1)
        return nights

    def _lock_for_booking(self):
        """Kunci baris tipe kamar (SELECT ... FOR UPDATE) agar dua
        booking bersamaan tidak sama-sama lolos cek stok (R35).
        Hanya server yang bisa mengunci database — inilah alasan
        pengecekan wajib di model, bukan di form/onchange."""
        if self.ids:
            self.env.cr.execute(
                'SELECT id FROM hotel_room_type WHERE id IN %s FOR UPDATE',
                [tuple(self.room_type_id.ids)])

    def _check_availability(self):
        """Cek stok per tipe kamar per malam + pemakaian kamar ganda
        (R29-R31, R33-R34). Panggil setelah _lock_for_booking.
        Hanya record lain yang dihitung (id != self) supaya reservasi
        tidak bentrok dengan dirinya sendiri saat diubah (R34)."""
        for reservation in self:
            if not (reservation.check_in and reservation.check_out):
                continue
            room_type = reservation.room_type_id
            Closure = self.env['hotel.room.closure']
            sellable_rooms = self.env['hotel.room'].search([
                ('room_type_id', '=', room_type.id),
                ('room_status', 'not in', ['maintenance', 'blocked']),
            ])
            if not sellable_rooms:
                # Tipe belum punya kamar fisik layak jual yang terdaftar:
                # cek stok tidak berlaku (modul baru belum dikonfigurasi).
                continue
            for night in reservation._nights():
                # Kamar yang ditutup (closure) pada malam itu tidak
                # dihitung sebagai stok (R31).
                closed = Closure._closed_count(sellable_rooms.ids, night)
                sellable = len(sellable_rooms) - closed
                holders = self.search_count([
                    ('id', '!=', reservation.id),
                    ('room_type_id', '=', room_type.id),
                    ('state', 'in', reservation.STOCK_STATES),
                    ('check_in', '<', night + timedelta(days=1)),
                    ('check_out', '>', night),
                ])
                if holders >= sellable:
                    if closed and not sellable:
                        raise ValidationError(
                            'Tipe kamar %s penuh pada %s (semua %s kamar '
                            'yang bisa dijual sedang ditutup).'
                            % (room_type.name,
                               night.strftime('%d %b %Y'), closed))
                    if closed:
                        raise ValidationError(
                            'Tipe kamar %s penuh pada %s (terpakai %s dari '
                            '%s kamar yang bisa dijual; %s kamar ditutup).'
                            % (room_type.name,
                               night.strftime('%d %b %Y'), holders, sellable,
                               closed))
                    raise ValidationError(
                        'Tipe kamar %s penuh pada %s (terpakai %s dari %s '
                        'kamar yang bisa dijual).'
                        % (room_type.name,
                           night.strftime('%d %b %Y'), holders, sellable))
            if reservation.room_id:
                overlap = self.search_count([
                    ('id', '!=', reservation.id),
                    ('room_id', '=', reservation.room_id.id),
                    ('state', 'in', reservation.STOCK_STATES),
                    ('check_in', '<', reservation.check_out),
                    ('check_out', '>', reservation.check_in),
                ])
                if overlap:
                    raise ValidationError(
                        'Kamar %s sudah dipakai reservasi lain pada tanggal '
                        'yang beririsan.' % reservation.room_id.name)

    def _check_availability_with_lock(self):
        self._lock_for_booking()
        self._check_availability()

    @api.depends('room_type_id', 'check_in', 'check_out')
    def _compute_available_room_ids(self):
        """Kamar yang bebas untuk rentang tanggal reservasi ini: milik
        tipe yang sama, tidak Perbaikan/Diblokir, dan tidak ditetapkan
        ke reservasi pemegang stok lain yang malamnya beririsan (R30).
        Kombinasi check-out/check-in menempel tetap dianggap bebas
        (batas <, R33). Kamar RUSAK tidak ditawarkan untuk reservasi
        yang check-in-nya hari ini atau sudah lewat; reservasi masa
        depan masih boleh (asumsi perbaikan selesai sebelum datang).
        Dipakai hanya untuk memfilter dropdown — penjaga sesungguhnya
        tetap _check_availability di backend."""
        today = fields.Date.context_today(self)
        for reservation in self:
            if not (reservation.room_type_id and reservation.check_in
                    and reservation.check_out):
                reservation.available_room_ids = self.env['hotel.room']
                continue
            taken_rooms = self.env['hotel.reservation'].sudo().search([
                ('id', '!=', reservation.id),
                ('room_id', '!=', False),
                ('state', 'in', self.STOCK_STATES),
                ('check_in', '<', reservation.check_out),
                ('check_out', '>', reservation.check_in),
            ]).room_id
            # Kamar yang ditutup (closure) pada salah satu malam
            # reservasi ini tidak ditawarkan (R31).
            closed_rooms = self.env['hotel.room.closure'].search([
                ('room_id.room_type_id', '=', reservation.room_type_id.id),
                ('date_from', '<', reservation.check_out),
                ('date_to', '>=', reservation.check_in),
            ]).room_id
            room_domain = [
                ('room_type_id', '=', reservation.room_type_id.id),
                ('room_status', 'not in', ['maintenance', 'blocked']),
                ('id', 'not in', taken_rooms.ids + closed_rooms.ids),
            ]
            if reservation.check_in <= today:
                room_domain.append(('housekeeping_status', '!=', 'broken'))
            reservation.available_room_ids = self.env['hotel.room'].search(
                room_domain)

    # ---------------------------------------------------------------
    # Constraint: aturan yang dicek database (Kelompok 3)
    # ---------------------------------------------------------------

    @api.constrains('check_in', 'check_out')
    def _check_dates(self):
        for reservation in self:
            if reservation.check_out <= reservation.check_in:
                raise ValidationError(
                    'Tanggal check-out harus setelah check-in '
                    '(minimal menginap 1 malam).')

    @api.constrains('check_in', 'check_out')
    def _check_min_stay_saturday(self):
        """Varian A: reservasi yang mencakup malam Sabtu wajib minimal
        2 malam. Malam = check-in s/d sehari sebelum check-out."""
        for reservation in self:
            if not (reservation.check_in and reservation.check_out):
                continue
            nights = (reservation.check_out - reservation.check_in).days
            day = reservation.check_in
            has_saturday = False
            while day < reservation.check_out:
                if day.weekday() == 5:  # Sabtu
                    has_saturday = True
                    break
                day += timedelta(days=1)
            if has_saturday and nights < 2:
                raise ValidationError(
                    'Reservasi yang mencakup malam Sabtu wajib '
                    'minimal menginap 2 malam.')

    @api.constrains('adults')
    def _check_adults(self):
        for reservation in self:
            if reservation.adults < 1:
                raise ValidationError('Jumlah dewasa minimal 1 tamu.')

    @api.constrains('adults', 'children', 'room_type_id')
    def _check_capacity(self):
        for reservation in self:
            max_capacity = reservation.room_type_id.max_occupancy
            total_guests = reservation.adults + reservation.children
            if total_guests > max_capacity:
                raise ValidationError(
                    'Jumlah tamu melebihi kapasitas maksimal tipe kamar '
                    '(%s tamu).' % max_capacity)

    @api.constrains('children', 'children_below_6')
    def _check_children_ages(self):
        """Varian B: konsistensi jumlah anak berdasarkan umur."""
        for reservation in self:
            if reservation.children_below_6 < 0:
                raise ValidationError(
                    'Jumlah anak di bawah 6 tahun tidak boleh negatif.')
            if reservation.children_below_6 > reservation.children:
                raise ValidationError(
                    'Jumlah anak di bawah 6 tahun tidak boleh lebih banyak '
                    'dari total anak.')

    @api.constrains('rate_plan_id', 'room_type_id')
    def _check_rate_plan_type(self):
        for reservation in self:
            if (reservation.rate_plan_id
                    and reservation.rate_plan_id.room_type_id
                    != reservation.room_type_id):
                raise ValidationError(
                    'Rate plan harus milik tipe kamar reservasi.')

    @api.constrains('room_id', 'room_type_id')
    def _check_room(self):
        for reservation in self:
            room = reservation.room_id
            if not room:
                continue
            if room.room_type_id != reservation.room_type_id:
                raise ValidationError(
                    'Kamar fisik yang dipilih harus milik tipe kamar reservasi.')
            if room.room_status in ('maintenance', 'blocked'):
                raise ValidationError(
                    'Kamar dalam perbaikan atau diblokir tidak boleh dijual.')
            if room.housekeeping_status == 'broken' \
                    and reservation.check_in \
                    and reservation.check_in <= fields.Date.context_today(room):
                raise ValidationError(
                    'Kamar %s berstatus Rusak: tidak boleh ditetapkan untuk '
                    'reservasi yang check-in-nya hari ini atau sudah lewat. '
                    'Reservasi masa depan masih boleh.' % room.name)


class HotelReservationNight(models.Model):
    _name = 'hotel.reservation.night'
    _description = 'Malam Reservasi'
    _inherit = ['hotel.currency.mixin']
    _order = 'date'

    reservation_id = fields.Many2one(
        'hotel.reservation', string='Reservasi',
        required=True, ondelete='restrict')
    date = fields.Date(string='Tanggal Malam', required=True)
    rate = fields.Monetary(string='Tarif Malam', required=True)
    rate_source = fields.Selection(
        selection=[
            ('override', 'Override'),
            ('season', 'Musim'),
            ('base', 'Tarif Dasar'),
        ],
        string='Asal Tarif',
        required=True,
        default='base',
        help='Dari mana tarif malam ini berasal — untuk menjelaskan '
             'rincian harga ke tamu.',
    )

    _sql_constraints = [
        (
            'date_uniq_per_reservation',
            'unique(reservation_id, date)',
            'Sudah ada baris malam untuk tanggal ini pada reservasi tersebut.',
        ),
    ]
