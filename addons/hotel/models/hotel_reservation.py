import math
import datetime
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HotelReservation(models.Model):
    _name = 'hotel.reservation'
    _description = 'Reservasi Kamar'
    _inherit = ['mail.thread', 'hotel.currency.mixin']
    _order = 'check_in desc, id desc'

    company_id = fields.Many2one(
        'res.company', string='Hotel', required=True,
        default=lambda self: self.env.company)

    name = fields.Char(
        string='Nomor Reservasi',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('hotel.reservation'),
    )
    partner_id = fields.Many2one(
        'res.partner', string='Tamu', required=True, ondelete='restrict')
    corporate_id = fields.Many2one(
        'res.partner', string='Perusahaan',
        ondelete='restrict',
        help='Tamu korporat: karyawan yang menginap atas biaya '
             'perusahaan. Bila diisi, pihak yang ditagih dan pemegang '
             'piutang adalah perusahaan ini, bukan tamu (Pertemuan 5).')
    invoice_partner_id = fields.Many2one(
        'res.partner', string='Pihak yang Ditagih',
        compute='_compute_invoice_partner_id',
        store=True,
        help='Perusahaan bila reservasi korporat, selain itu tamu '
             'reservasi. Invoice dan pembayaran mengikuti pihak ini.')
    room_type_id = fields.Many2one(
        'hotel.room.type', string='Tipe Kamar', required=True, ondelete='restrict')
    rate_plan_id = fields.Many2one(
        'hotel.rate.plan', string='Rate Plan', required=True, ondelete='restrict')
    room_id = fields.Many2one(
        'hotel.room', string='Kamar Fisik', ondelete='restrict',
        help='Boleh kosong sampai check-in. Wajib sudah ditetapkan '
             'paling lambat saat check-in.')
    check_in = fields.Date(
        string='Check-in', required=True, tracking=True,
        default=lambda self: self._default_check_in_date())
    check_out = fields.Date(
        string='Check-out', required=True, tracking=True)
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
        tracking=True,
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
        store=True,
        help='Pra-pajak: Subtotal Kamar - Diskon + Biaya Tamu Tambahan.')
    folio_line_ids = fields.One2many(
        'hotel.folio.line', 'reservation_id', string='Baris Folio')
    amount_untaxed = fields.Monetary(
        string='Subtotal (DPP)',
        compute='_compute_tax_summary',
        store=True,
        help='Dasar Pengenaan Pajak seluruh tagihan: tarif kamar setelah '
             'diskon, biaya tamu tambahan, dan baris folio. Untuk rate plan '
             'nett, DPP hasil pemecahan mundur dari harga jual (R45).')
    service_charge_amount = fields.Monetary(
        string='Service Charge',
        compute='_compute_tax_summary',
        store=True,
        help='Pungutan service charge (kewajiban ke karyawan), dipisahkan '
             'lewat penanda hotel_is_service_charge pada account.tax.')
    pbjt_amount = fields.Monetary(
        string='PBJT',
        compute='_compute_tax_summary',
        store=True,
        help='Pajak Barang dan Jasa Tertentu atas jasa perhotelan '
             '(kewajiban ke pemda). Dihitung dari DPP + service charge '
             'oleh mesin pajak Odoo (R41).')
    grand_total = fields.Monetary(
        string='Total Ditagih',
        compute='_compute_tax_summary',
        store=True,
        help='DPP + Service Charge + PBJT + baris folio — jumlah yang '
             'masuk invoice.')

    # ---------------------------------------------------------------
    # Default hari bisnis
    # ---------------------------------------------------------------

    @api.model
    def _default_check_in_date(self):
        """Hari bisnis aktif: audit terakhir + 1 hari. Bila belum ada
        night audit sama sekali, pakai hari kalender hari ini."""
        return self.env.company.hotel_business_date()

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
    # Ringkasan pajak "++" (R40-R45): mesin pajak Odoo yang menghitung
    # ---------------------------------------------------------------

    def _tax_breakdown(self, amount, taxes):
        """DPP + service + PBJT dari satu kelompok baris, via
        taxes.compute_all() milik Odoo. Service dipisahkan dari PBJT
        dengan penanda hotel_is_service_charge — bukan nama/tarif."""
        self.ensure_one()
        result = taxes.compute_all(
            amount,
            currency=self.currency_id,
            handle_price_include=True,
        )
        service = pbjt = 0.0
        for tax_line in result['taxes']:
            tax = self.env['account.tax'].browse(tax_line['id'])
            if tax.hotel_is_service_charge:
                service += tax_line['amount']
            else:
                pbjt += tax_line['amount']
        return result['total_excluded'], service, pbjt

    @api.depends('room_subtotal', 'discount_amount', 'extra_charge_amount',
                 'rate_plan_id', 'rate_plan_id.tax_ids',
                 'folio_line_ids', 'folio_line_ids.amount',
                 'folio_line_ids.tax_ids')
    def _compute_tax_summary(self):
        """Subtotal (DPP), Service, PBJT, dan Total Ditagih.

        Kelompok baris yang dihitung:
        - kamar: tarif semua malam dikurangi diskon (diskon mengurangi DPP
          SEBELUM pajak), dikenakan pajak rate plan;
        - biaya tamu tambahan: dikenakan pajak rate plan yang sama;
        - tiap baris folio: dikenakan pajak produknya masing-masing (R40).
        """
        for reservation in self:
            plan_taxes = reservation.rate_plan_id.tax_ids
            untaxed = service = pbjt = 0.0
            if plan_taxes:
                room_base, svc, pj = reservation._tax_breakdown(
                    reservation.room_subtotal - reservation.discount_amount,
                    plan_taxes)
                untaxed += room_base
                service += svc
                pbjt += pj
                extra_base, svc, pj = reservation._tax_breakdown(
                    reservation.extra_charge_amount, plan_taxes)
                untaxed += extra_base
                service += svc
                pbjt += pj
            for line in reservation.folio_line_ids:
                if not line.tax_ids:
                    untaxed += line.amount
                    continue
                line_base, svc, pj = reservation._tax_breakdown(
                    line.amount, line.tax_ids)
                untaxed += line_base
                service += svc
                pbjt += pj
            reservation.amount_untaxed = reservation.currency_id.round(untaxed)
            reservation.service_charge_amount = reservation.currency_id.round(
                service)
            reservation.pbjt_amount = reservation.currency_id.round(pbjt)
            reservation.grand_total = reservation.currency_id.round(
                reservation.amount_untaxed
                + reservation.service_charge_amount
                + reservation.pbjt_amount)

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
        self.write({
            'state': 'check_in',
            'checkin_uid': self.env.user.id,
            'checkin_date': fields.Datetime.now(),
        })
        self.mapped('room_id').write({
            'room_status': 'occupied',
        })

    def action_check_out(self, checkout_now=None):
        """Check-out: Check-in -> Check-out. Kamar menjadi Kotor (R19).
        Check-out dengan sisa tagihan diIZINKAN — tamu korporat memang
        bisa pulang sebelum perusahaannya membayar — tetapi dicatat di
        riwayat dan muncul sebagai pengecualian di night audit.

        Varian A (LIK-04): check-out lewat jam check-out perusahaan
        dikenakan denda otomatis — sampai 3 jam 50% tarif malam
        terakhir, lebih dari 3 jam 100%. Denda masuk folio dengan
        kategori Late Check-out dan ikut pajak produknya ("++").

        :param checkout_now: momen check-out (datetime) — untuk uji
            deterministik; bawaan waktu saat ini."""
        self._assert_state(('check_in',), 'Check-out')
        # Varian A: denda late check-out dibuat SEBELUM status pindah ke
        # checked_out — R37 hanya mengizinkan charge di reservasi terbuka.
        for reservation in self:
            reservation._apply_late_checkout_charge(checkout_now)
        self.write({
            'state': 'checked_out',
            'checkout_uid': self.env.user.id,
            'checkout_date': fields.Datetime.now(),
        })
        self.mapped('room_id').write({
            'housekeeping_status': 'dirty',
        })
        for reservation in self:
            if reservation.amount_due > 0:
                reservation.message_post(
                    body='Check-out dengan sisa tagihan %s (%s belum '
                         'lunas).' % (
                             reservation.currency_id.format(
                                 reservation.amount_due),
                             reservation.invoice_partner_id.display_name))

    def action_reset_to_check_in(self):
        """Batalkan Check-out: Check-out -> Check-in (kembali menginap).

        Tolak bila:
        - reservasi sudah punya invoice (tagihan harus dibatalkan dulu
          di Akuntansi agar tidak ada piutang yatim), atau
        - kamar fisiknya sudah dihuni/dipesan reservasi lain yang
          tumpang tindih pada rentang tanggal menginap.

        Denda late check-out yang sudah masuk folio TIDAK dihapus
        otomatis — petugas menghapus baris folio manual bila perlu.
        """
        self._assert_state(('checked_out',), 'Batalkan Check-out')
        for reservation in self:
            if reservation.invoice_ids.filtered(
                    lambda m: m.state != 'cancel'):
                raise ValidationError(
                    'Tidak bisa membatalkan check-out: reservasi ini '
                    'sudah punya invoice. Batalkan dulu invoice di '
                    'menu Akuntansi, lalu ulangi.')
            # Kamar sudah dihuni reservasi lain yang tumpang tindih?
            # (pengaman data anomali; alur normal sudah dicegah R34)
            if reservation.room_id:
                overlaps = self.search([
                    ('id', '!=', reservation.id),
                    ('room_id', '=', reservation.room_id.id),
                    ('state', 'in', ['confirmed', 'check_in']),
                    ('check_in', '<', reservation.check_out),
                    ('check_out', '>', reservation.check_in),
                ], limit=1)
                if overlaps:
                    raise ValidationError(
                        'Tidak bisa membatalkan check-out: kamar %s sudah '
                        'dipakai reservasi %s.' % (
                            reservation.room_id.display_name,
                            ', '.join(overlaps.mapped('display_name'))))
        self.write({
            'state': 'check_in',
            'checkout_uid': False,
            'checkout_date': False,
        })
        self.mapped('room_id').write({'room_status': 'occupied'})
        for reservation in self:
            reservation.message_post(
                body='Check-out dibatalkan oleh %s — reservasi kembali '
                     'ke status Check-in.' % self.env.user.name)

    def _late_checkout_info(self, checkout_now=None):
        """Hitung denda late check-out: (persen, tarif malam terakhir)
        atau None bila tidak telat. Telat dihitung dari momen check-out
        seharusnya — tanggal check_out pada jam check-out hotel."""
        self.ensure_one()
        if checkout_now is None:
            checkout_now = fields.Datetime.now()
        # Jam check-out perusahaan adalah jam hotel (lokal). Waktu
        # server UTC dikonversi ke zona waktu user dulu, lalu
        # dibandingkan dengan momen check-out seharusnya — tanpa ini,
        # tamu yang checkout 15:08 WIB (= 08:08 UTC) tidak dianggap
        # telat terhadap jam batas 12.00.
        checkout_hour = self.company_id.hotel_checkout_hour or 12.0
        check_out_date = fields.Date.to_date(self.check_out)
        due_moment = datetime.datetime.combine(
            check_out_date,
            datetime.time(int(checkout_hour),
                          int(round((checkout_hour % 1) * 60))))
        now_local = fields.Datetime.context_timestamp(
            self, checkout_now).replace(tzinfo=None)
        late = now_local - due_moment
        if late.total_seconds() <= 0:
            return None
        hours = late.total_seconds() / 3600.0
        percent = 50.0 if hours <= 3.0 else 100.0
        last_night = max(self.night_ids, key=lambda n: n.date)
        return percent, last_night

    def _apply_late_checkout_charge(self, checkout_now=None):
        """Varian A: buat charge folio late check-out bila tamu pulang
        lewat jam. Charge memakai produk denda perusahaan sehingga
        pajaknya dari produk (R40), bukan diketik manual."""
        self.ensure_one()
        info = self._late_checkout_info(checkout_now)
        if not info:
            return None
        percent, last_night = info
        product = self.company_id.hotel_late_checkout_product_id
        if not product:
            raise ValidationError(
                'Produk Denda Late Check-out belum diisi di konfigurasi '
                'hotel — wajib diisi agar denda berpajak dengan benar.')
        price = self.currency_id.round(last_night.rate * percent / 100.0)
        folio = self.env['hotel.folio.line'].create({
            'reservation_id': self.id,
            'date': fields.Date.context_today(self),
            'category': 'late_checkout',
            'product_id': product.id,
            'quantity': 1,
            'price_unit': price,
        })
        self.message_post(
            body='Denda late check-out %s%% dari tarif malam terakhir '
                 '(%s): %s.' % (int(percent), last_night.date.strftime(
                     '%d %b %Y'),
                                self.currency_id.format(price)))
        return folio

    def _apply_no_show_charge(self):
        """R56: charge 1 malam saat reservasi ditandai No-show oleh
        night audit. Besaran = tarif malam pertama reservasi (baris
        hotel.reservation.night tanggal check-in — ikut override/musim
        dan rate plan nett). Pajak dari produk denda perusahaan (R40).
        Dipanggil SEBELUM action_no_show() agar R37 lolos; dipanggil
        hanya untuk reservasi yang saat audit baru berubah menjadi
        No-show — no-show manual sebelum audit tidak di-charge ulang."""
        self.ensure_one()
        product = self.company_id.hotel_no_show_product_id
        if not product:
            raise ValidationError(
                'Produk Denda No-show belum diisi di konfigurasi hotel '
                '— wajib diisi agar denda berpajak dengan benar.')
        if not self.night_ids:
            return None
        first_night = min(self.night_ids, key=lambda n: n.date)
        price = self.currency_id.round(first_night.rate)
        folio = self.env['hotel.folio.line'].create({
            'reservation_id': self.id,
            'date': fields.Date.context_today(self),
            'category': 'no_show',
            'product_id': product.id,
            'quantity': 1,
            'price_unit': price,
        })
        self.message_post(
            body='Denda no-show 1 malam (%s): %s.' % (
                first_night.date.strftime('%d %b %Y'),
                self.currency_id.format(price)))
        return folio

    def action_cancel(self):
        """Batal: hanya dari Pending atau Confirmed, sebelum check-in."""
        self._assert_state(('pending', 'confirmed'), 'Pembatalan')
        self.write({'state': 'cancelled'})

    def action_no_show(self):
        """No-show: hanya dari Pending atau Confirmed."""
        self._assert_state(('pending', 'confirmed'), 'No-show')
        self.write({'state': 'no_show'})

    # ---------------------------------------------------------------
    # Folio -> Invoice -> Jurnal (R42-R44, Pertemuan 4)
    # ---------------------------------------------------------------

    invoice_ids = fields.Many2many(
        'account.move',
        relation='hotel_reservation_invoice_rel',
        string='Invoice',
        copy=False,
        help='Invoice yang dibuat dari folio reservasi ini.')

    # Riwayat transaksi (data change history)
    checkin_uid = fields.Many2one(
        'res.users', string='Diproses Check-in oleh',
        readonly=True, copy=False,
        help='User yang menekan tombol Check-in.')
    checkin_date = fields.Datetime(
        string='Waktu Check-in', readonly=True, copy=False)
    checkout_uid = fields.Many2one(
        'res.users', string='Diproses Check-out oleh',
        readonly=True, copy=False,
        help='User yang menekan tombol Check-out.')
    checkout_date = fields.Datetime(
        string='Waktu Check-out', readonly=True, copy=False)

    # ---------------------------------------------------------------
    # DP, pembayaran & rekonsiliasi (Pertemuan 5, fase 1)
    # ---------------------------------------------------------------

    payment_ids = fields.One2many(
        'account.payment', 'hotel_reservation_id', string='Pembayaran',
        help='Pembayaran tamu untuk reservasi ini. DP bukan pendapatan — '
             'tercatat kredit ke akun Piutang tamu (outstanding credit).')
    amount_paid = fields.Monetary(
        string='Sudah Dibayar',
        compute='_compute_payment_summary',
        store=True,
        currency_field='currency_id',
        help='Jumlah pembayaran yang sudah diposting. Refund dicatat '
             'sebagai pembayaran keluar (outbound) dan mengurangi jumlah '
             'ini.')
    amount_due = fields.Monetary(
        string='Sisa Tagihan',
        compute='_compute_payment_summary',
        store=True,
        currency_field='currency_id',
        help='Grand total dikurangi yang sudah dibayar.')
    payment_state = fields.Selection(
        selection=[
            ('belum', 'Belum Bayar'),
            ('sebagian', 'Sebagian Dibayar'),
            ('lunas', 'Lunas'),
        ],
        string='Status Bayar',
        compute='_compute_payment_summary',
        store=True,
        help='Dihitung dari pembayaran yang sudah diposting — bukan '
             'diinput manual.')
    dp_amount = fields.Monetary(
        string='DP',
        compute='_compute_dp_amount',
        store=True,
        currency_field='currency_id',
        help='Down payment yang diminta: hotel_dp_percent% dari grand '
             'total, dibulatkan ke atas ke ribuan terdekat, maksimal '
             'sebesar grand total.')
    dp_due = fields.Monetary(
        string='DP Belum Dibayar',
        compute='_compute_dp_amount',
        store=True,
        currency_field='currency_id',
        help='DP yang belum dibayar: dp_amount dikurangi jumlah yang '
             'sudah dibayar (minimal 0).')

    @api.depends('corporate_id', 'partner_id')
    def _compute_invoice_partner_id(self):
        for reservation in self:
            reservation.invoice_partner_id = (
                reservation.corporate_id or reservation.partner_id)

    @api.constrains('corporate_id')
    def _check_corporate(self):
        """Perusahaan penagih harus benar-benar kontak perusahaan dan
        bukan orang tamu itu sendiri."""
        for reservation in self:
            corporate = reservation.corporate_id
            if not corporate:
                continue
            if not corporate.is_company:
                raise ValidationError(
                    'Perusahaan penagih %s harus kontak bertipe '
                    'Perusahaan, bukan perorangan.' % corporate.display_name)
            if corporate == reservation.partner_id:
                raise ValidationError(
                    'Perusahaan penagih tidak boleh sama dengan tamu '
                    'reservasi. Isi Perusahaan hanya bila tamu menginap '
                    'atas biaya perusahaan.')

    # Status pembayaran yang dianggap sudah dicatat. Odoo 18: jurnal
    # diposting = 'in_process'; setelah dijodohkan dengan invoice =
    # 'paid'. ('posted' dipertahankan demi versi lama.)
    PAYMENT_POSTED_STATES = ['posted', 'in_process', 'paid']

    @api.depends('payment_ids', 'payment_ids.state', 'payment_ids.amount',
                 'payment_ids.payment_type', 'grand_total')
    def _compute_payment_summary(self):
        for reservation in self:
            posted = reservation.payment_ids.filtered(
                lambda p: p.state in self.PAYMENT_POSTED_STATES)
            paid = sum(posted.filtered(
                lambda p: p.payment_type == 'inbound').mapped('amount'))
            paid -= sum(posted.filtered(
                lambda p: p.payment_type == 'outbound').mapped('amount'))
            paid = reservation.currency_id.round(paid)
            reservation.amount_paid = paid
            reservation.amount_due = max(
                reservation.grand_total - paid, 0.0)
            if paid <= 0:
                reservation.payment_state = 'belum'
            elif reservation.amount_due <= 0:
                reservation.payment_state = 'lunas'
            else:
                reservation.payment_state = 'sebagian'

    @api.depends('grand_total', 'company_id.hotel_dp_percent',
                 'amount_paid')
    def _compute_dp_amount(self):
        for reservation in self:
            percent = reservation.company_id.hotel_dp_percent or 0.0
            total = reservation.grand_total
            dp = math.ceil(
                total * percent / 100.0 / 1000.0) * 1000.0
            dp = min(dp, total)
            reservation.dp_amount = reservation.currency_id.round(dp)
            reservation.dp_due = max(
                reservation.dp_amount - reservation.amount_paid, 0.0)

    def _reconcile_payments(self):
        """Menjodohkan pembayaran reservasi ini dengan invoice yang
        sudah terposting (bacaan Pertemuan 5: rekonsiliasi DP ke
        invoice). Mencari baris kredit piutang dari pembayaran yang
        belum dijodohkan, lalu memanggil js_assign_outstanding_line.
        Rekonsiliasi tanpa jurnal baru — hanya menghubungkan dua baris
        piutang yang sudah ada."""
        PaymentLine = self.env['account.move.line']
        for reservation in self:
            invoices = reservation.invoice_ids.filtered(
                lambda m: m.state == 'posted')
            if not invoices:
                continue
            # Baris kredit piutang dari pembayaran reservasi yang
            # belum dijodohkan dengan invoice mana pun.
            payment_lines = PaymentLine.search([
                ('move_id', 'in', reservation.payment_ids.mapped(
                    'move_id').ids),
                ('parent_state', '=', 'posted'),
                ('reconciled', '=', False),
                ('credit', '>', 0),
                ('account_id.account_type', '=', 'asset_receivable'),
            ])
            if not payment_lines:
                continue
            for invoice in invoices:
                lines = payment_lines.filtered(
                    lambda l: l.account_id == invoice.partner_id
                    .property_account_receivable_id)
                for line in lines.filtered(lambda l: not l.reconciled):
                    invoice.js_assign_outstanding_line(line.id)

    def _product_income_account(self, product):
        """Akun pendapatan untuk satu produk pada invoice."""
        self.ensure_one()
        accounts = product._get_product_accounts()
        account = accounts.get('income')
        if not account:
            raise ValidationError(
                'Produk %s belum memiliki akun pendapatan. Isi akun '
                'pendapatan pada produk atau kategorinya.' % product.display_name)
        return account

    def _invoice_line_vals(self, product, taxes, quantity, price_unit,
                           description):
        """Satu baris invoice: produk menentukan akun pendapatan, pajak
        dari parameter (rate plan untuk malam/diskon/biaya tamu, produk
        untuk baris folio) — mesin pajak Odoo yang menghitung (R40)."""
        self.ensure_one()
        return {
            'product_id': product.id,
            'name': description,
            'quantity': quantity,
            'price_unit': price_unit,
            'account_id': self._product_income_account(product).id,
            'tax_ids': [(6, 0, taxes.ids)],
        }

    def action_create_invoice(self):
        """Tombol Buat Invoice (bacaan Pertemuan 4 bagian 6):

        1. R42: tolak Pending, Dibatalkan, No-show.
        2. Susun baris dari malam + folio yang BELUM ditagih (R43):
           satu baris per malam, satu baris diskon negatif, satu baris
           biaya tamu tambahan, satu baris per charge folio.
        3. Buat account.move out_invoice (pihak ditagih; tamu korporat
           menyusul di Pertemuan 5 — untuk sekarang tamu reservasi).
        4. R43: tandai semua baris yang ditagih invoiced = True supaya
           tombol berikutnya hanya mengambil baris baru.
        5. Posting invoice — jurnal terbentuk (R44).
        6. Rekonsiliasi: DP/pembayaran yang belum dijodohkan langsung
           dijodohkan dengan invoice ini (Pertemuan 5).
        """
        self._assert_state(
            ('confirmed', 'check_in', 'checked_out'), 'Buat Invoice')
        created = self.env['account.move']
        for reservation in self:
            nights = reservation.night_ids.filtered(lambda n: not n.invoiced)
            folio_lines = reservation.folio_line_ids.filtered(
                lambda l: not l.invoiced)
            if not nights and not folio_lines:
                raise ValidationError(
                    'Semua baris %s sudah ditagih. Tidak ada baris baru '
                    'untuk diinvoice.' % reservation.name)
            product = reservation.room_type_id.product_id
            if not product:
                raise ValidationError(
                    'Tipe kamar %s belum memiliki produk kamar — wajib '
                    'diisi sebelum Buat Invoice.'
                    % reservation.room_type_id.name)
            plan_taxes = reservation.rate_plan_id.tax_ids

            line_vals = []
            for night in nights:
                line_vals.append(reservation._invoice_line_vals(
                    product, plan_taxes, 1, night.rate,
                    '%s — malam %s' % (
                        reservation.room_type_id.name,
                        night.date.strftime('%d %b %Y'))))
            if reservation.discount_amount:
                line_vals.append(reservation._invoice_line_vals(
                    product, plan_taxes, 1,
                    -reservation.discount_amount,
                    'Diskon menginap panjang %s%%' % reservation.discount_percent))
            if reservation.extra_charge_amount:
                line_vals.append(reservation._invoice_line_vals(
                    product, plan_taxes, 1,
                    reservation.extra_charge_amount,
                    'Biaya tamu tambahan (%s malam)' % len(reservation.night_ids)))
            for folio in folio_lines:
                line_vals.append(reservation._invoice_line_vals(
                    folio.product_id, folio.tax_ids, folio.quantity,
                    folio.price_unit, folio.product_id.display_name))

            # Langkah 3: invoice ke pihak yang ditagih — perusahaan
            # bila reservasi korporat, selain itu tamu (Pertemuan 5)
            move = self.env['account.move'].create({
                'move_type': 'out_invoice',
                'partner_id': reservation.invoice_partner_id.id,
                'invoice_date': fields.Date.context_today(self),
                'ref': reservation.name,
                'invoice_line_ids': [(0, 0, vals) for vals in line_vals],
            })
            # Langkah 5: posting — jurnal terbentuk (R44)
            move.action_post()
            # Langkah 4: tandai baris yang sudah masuk invoice (R43).
            # sudo(): penandaan ini operasi sistem dari tombol, bukan
            # editan pengguna — baris malam memang hanya-baca di UI
            # (pola sama dengan _sync_nights). Penjaga R38 tetap
            # berlaku karena tetap melewati write() model.
            nights.sudo().write({'invoiced': True})
            folio_lines.sudo().write({'invoiced': True})
            reservation.invoice_ids = [(4, move.id)]
            created |= move
        # Langkah 6: rekonsiliasi pembayaran (DP) yang belum terpakai
        self._reconcile_payments()
        # Buka invoice terakhir yang dibuat
        return {
            'type': 'ir.actions.act_window',
            'name': 'Invoice',
            'res_model': 'account.move',
            'res_id': created[:1].id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_register_payment(self):
        """Buka form pembayaran baru yang sudah terisi untuk reservasi
        ini. Nilai bawaan: sisa DP bila belum lunas DP, selain itu sisa
        tagihan. Validasi (partner, jumlah, posting) tetap di model
        account.payment — tombol ini hanya pintu masuk."""
        self.ensure_one()
        default_amount = self.dp_due if self.dp_due > 0 else self.amount_due
        return {
            'type': 'ir.actions.act_window',
            'name': 'Catat Pembayaran',
            'res_model': 'account.payment',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_partner_id': self.invoice_partner_id.id,
                'default_payment_type': 'inbound',
                'default_partner_type': 'customer',
                'default_amount': default_amount,
                'default_currency_id': self.currency_id.id,
                'default_hotel_reservation_id': self.id,
                'default_company_id': self.company_id.id,
            },
        }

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
    invoiced = fields.Boolean(
        string='Sudah Ditagih',
        default=False,
        copy=False,
        help='Diisi True oleh tombol Buat Invoice. Malam yang sudah '
             'ditagih tidak boleh diubah atau dihapus (aturan R38).')

    def write(self, vals):
        """R38 untuk baris malam: yang sudah ditagih bersifat tetap;
        satu-satunya field yang boleh berubah adalah penanda invoiced
        (diisi action_create_invoice)."""
        if self.filtered('invoiced') and set(vals) != {'invoiced'}:
            raise ValidationError(
                'Baris malam yang sudah ditagih tidak boleh diubah.')
        return super().write(vals)

    def unlink(self):
        """R38 untuk baris malam: yang sudah ditagih tidak boleh dihapus.
        Baris belum ditagih dikelola _sync_nights (sinkronisasi tanggal)."""
        if self.filtered('invoiced'):
            raise ValidationError(
                'Baris malam yang sudah ditagih tidak boleh dihapus.')
        return super().unlink()

    _sql_constraints = [
        (
            'date_uniq_per_reservation',
            'unique(reservation_id, date)',
            'Sudah ada baris malam untuk tanggal ini pada reservasi tersebut.',
        ),
    ]
