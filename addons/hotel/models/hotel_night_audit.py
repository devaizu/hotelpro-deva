from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    hotel_audit_date = fields.Date(
        string='Hari Bisnis Terakhir (Night Audit)',
        help='Tanggal hari bisnis terakhir yang sudah ditutup night '
             'audit. Folio bertanggal pada hari itu atau sebelumnya '
             'terkunci (Pertemuan 5).')


class HotelNightAudit(models.Model):
    _name = 'hotel.night.audit'
    _description = 'Night Audit (Tutup Hari Bisnis)'
    _order = 'audit_date desc'
    _rec_name = 'audit_date'

    audit_date = fields.Date(
        string='Tanggal Hari Bisnis', required=True, index=True,
        help='Hari bisnis yang ditutup. Hari bisnis tidak selalu sama '
             'dengan tanggal di jam dinding: audit 17 Des bisa '
             'dikerjakan pukul 01.00 tanggal 18.')
    company_id = fields.Many2one(
        'res.company', string='Hotel', required=True,
        default=lambda self: self.env.company)
    closed_at = fields.Datetime(
        string='Ditutup Pada', readonly=True,
        help='Waktu dinding saat hari bisnis ini ditutup.')
    no_show_marked = fields.Integer(
        string='No-show Ditandai', readonly=True,
        help='Jumlah reservasi yang otomatis menjadi No-show saat hari '
             'ini ditutup.')

    # Snapshot statistik hari itu (Pertemuan 5 bagian 5)
    available_rooms = fields.Integer(
        string='Kamar Tersedia', readonly=True,
        help='Kamar aktif yang bukan Perbaikan atau Diblokir.')
    occupied_nights = fields.Integer(
        string='Kamar Terisi', readonly=True,
        help='Jumlah malam pada tanggal ini dari reservasi Check-in '
             'atau Check-out.')
    room_revenue = fields.Monetary(
        string='Pendapatan Kamar', readonly=True,
        currency_field='currency_id',
        help='Jumlah tarif malam tanggal ini, sebelum service dan PBJT.')
    occupancy_rate = fields.Float(
        string='Okupansi (%)', readonly=True,
        help='Kamar terisi dibagi kamar tersedia, dikali 100.')
    adr = fields.Monetary(
        string='ADR', readonly=True, currency_field='currency_id',
        help='Average Daily Rate: pendapatan kamar dibagi kamar terisi.')
    revpar = fields.Monetary(
        string='RevPAR', readonly=True, currency_field='currency_id',
        help='Revenue per Available Room: pendapatan kamar dibagi '
             'kamar tersedia.')
    currency_id = fields.Many2one(
        'res.currency', string='Mata Uang', required=True,
        default=lambda self: self.env.company.currency_id)

    # Pengecualian (dihitung saat dibaca, bukan disimpan)
    exception_no_show_count = fields.Integer(
        string='Calon No-show', compute='_compute_exceptions')
    exception_not_out_count = fields.Integer(
        string='Belum Check-out', compute='_compute_exceptions')
    exception_unpaid_count = fields.Integer(
        string='Check-out Belum Lunas', compute='_compute_exceptions')
    exception_dirty_count = fields.Integer(
        string='Kamar Kotor', compute='_compute_exceptions')

    _sql_constraints = [
        ('audit_date_company_uniq', 'unique(audit_date, company_id)',
         'Satu hari bisnis hanya bisa ditutup satu kali.'),
    ]

    def unlink(self):
        """Night audit yang sudah ditutup tidak boleh dihapus: snapshot
        statistik dan kunci folio adalah laporan yang sudah final.
        Kehilangan record audit membuat laporan hari itu tidak bisa
        diaudit ulang (kejadian nyata: record 16 Des terhapus dan
        snapshot asli hilang)."""
        if self.filtered('closed_at'):
            raise ValidationError(
                'Night audit yang sudah ditutup tidak boleh dihapus — '
                'laporan hari bisnis bersifat final dan menjadi dasar '
                'kunci folio.')
        return super().unlink()

    # ---------------------------------------------------------------
    # Pengecualian sebelum menutup hari (Pertemuan 5 bagian 4)
    # ---------------------------------------------------------------

    def _exception_no_show(self, audit_date=None, company=None):
        """Calon no-show: reservasi Pending/Confirmed dengan tanggal
        check-in hari itu atau sebelumnya yang belum check-in."""
        self.ensure_one()
        return self.env['hotel.reservation'].search([
            ('company_id', '=',
             (company or self.company_id).id),
            ('state', 'in', ('pending', 'confirmed')),
            ('check_in', '<=', audit_date or self.audit_date),
        ])

    def _exception_not_checked_out(self, audit_date=None, company=None):
        """Belum check-out: tamu yang seharusnya sudah pulang (tanggal
        check-out hari itu atau sebelumnya) tetapi masih berstatus
        Check-in. Tamu dengan check-out keesokan hari masih menginap
        malam ini — itu normal."""
        self.ensure_one()
        return self.env['hotel.reservation'].search([
            ('company_id', '=',
             (company or self.company_id).id),
            ('state', '=', 'check_in'),
            ('check_out', '<=', audit_date or self.audit_date),
        ])

    def _exception_checkout_unpaid(self):
        """Check-out belum lunas: tamu yang pulang hari itu dengan sisa
        tagihan."""
        self.ensure_one()
        return self.env['hotel.reservation'].search([
            ('company_id', '=', self.company_id.id),
            ('state', '=', 'checked_out'),
            ('check_out', '=', self.audit_date),
            ('amount_due', '>', 0),
        ])

    def _exception_dirty_rooms(self):
        """Kamar kotor: kamar siap jual yang belum dibersihkan."""
        self.ensure_one()
        return self.env['hotel.room'].search([
            ('room_status', '=', 'available'),
            ('housekeeping_status', 'in',
             ('dirty', 'cleaning', 'inspection')),
        ])

    @api.depends('audit_date', 'company_id')
    def _compute_exceptions(self):
        for audit in self:
            audit.exception_no_show_count = len(
                audit._exception_no_show())
            audit.exception_not_out_count = len(
                audit._exception_not_checked_out())
            audit.exception_unpaid_count = len(
                audit._exception_checkout_unpaid())
            audit.exception_dirty_count = len(
                audit._exception_dirty_rooms())

    # ---------------------------------------------------------------
    # Statistik hari itu (Pertemuan 5 bagian 5)
    # ---------------------------------------------------------------

    def _day_stats(self):
        """Okupansi, ADR, dan RevPAR untuk satu tanggal (dipakai
        snapshot dan laporan):
        - kamar tersedia = kamar aktif yang bukan Perbaikan/Diblokir;
        - kamar terisi = jumlah malam pada tanggal itu dari reservasi
          Check-in atau Check-out;
        - pendapatan kamar = jumlah tarif malam tersebut, sebelum
          service dan PBJT."""
        self.ensure_one()
        rooms = self.env['hotel.room'].search([
            ('room_type_id.company_id', '=', self.company_id.id),
            ('room_status', 'not in', ('maintenance', 'blocked')),
        ])
        nights = self.env['hotel.reservation.night'].search([
            ('date', '=', self.audit_date),
            ('reservation_id.company_id', '=', self.company_id.id),
            ('reservation_id.state', 'in', ('check_in', 'checked_out')),
        ])
        available = len(rooms)
        occupied = len(nights)
        revenue = sum(nights.mapped('rate'))
        return {
            'available_rooms': available,
            'occupied_nights': occupied,
            'room_revenue': revenue,
            'occupancy_rate': (occupied / available * 100.0)
                              if available else 0.0,
            'adr': (revenue / occupied) if occupied else 0.0,
            'revpar': (revenue / available) if available else 0.0,
        }

    # ---------------------------------------------------------------
    # Tutup hari: action_close (Pertemuan 5 bagian 4)
    # ---------------------------------------------------------------

    def action_close(self):
        """Menutup satu hari bisnis (tombol Tutup Hari):
        1. Menolak tanggal yang belum terjadi.
        2. Menolak kalau tanggalnya tidak berurutan: hari berikutnya
           yang boleh ditutup hanya tanggal audit terakhir + 1.
        3. Menolak kalau masih ada tamu belum check-out.
        4. Menandai semua calon no-show menjadi No-show (stok lepas).
        5. Mengambil snapshot statistik hari itu dan menyimpannya.
        6. Menyimpan tanggal itu sebagai hotel_audit_date - folio
           bertanggal hari itu atau sebelumnya terkunci."""
        self.ensure_one()
        company = self.company_id
        audit_date = self.audit_date
        today = fields.Date.context_today(self)
        if audit_date > today:
            raise ValidationError(
                'Tanggal %s belum terjadi. Night audit hanya bisa '
                'menutup hari yang sudah berlalu atau hari ini.'
                % audit_date)
        last = company.hotel_audit_date
        if last:
            expected = last + timedelta(days=1)
            if audit_date != expected:
                raise ValidationError(
                    'Hari bisnis harus ditutup berurutan. Audit '
                    'terakhir %s; hari berikutnya yang boleh ditutup '
                    'hanya %s.' % (last, expected))

        # Langkah 3: tamu belum check-out menghalangi penutupan
        not_out = self._exception_not_checked_out()
        if not_out:
            raise ValidationError(
                'Masih ada tamu belum check-out: %s. Check-out-kan atau '
                'perpanjang dulu sebelum menutup hari %s.' % (
                    ', '.join(not_out.mapped('name')), audit_date))

        # Langkah 4: calon no-show menjadi No-show - stoknya lepas.
        # R56: hotel berhak charge 1 malam - charge dibuat SEBELUM
        # status berubah (R37 hanya mengizinkan charge di reservasi
        # terbuka), memakai tarif malam pertama reservasi. Reservasi
        # yang sudah No-show manual sebelum audit tidak di-charge ulang.
        no_shows = self._exception_no_show()
        for reservation in no_shows:
            reservation._apply_no_show_charge()
        no_shows.action_no_show()

        # Langkah 5: snapshot statistik + penutupan
        self.write({
            'closed_at': fields.Datetime.now(),
            'no_show_marked': len(no_shows),
            **self._day_stats(),
        })

        # Langkah 6: kunci folio mulai tanggal ini. sudo(): penunjuk
        # hari bisnis di perusahaan adalah operasi sistem dari tombol
        # Tutup Hari — pengguna biasa tidak punya hak write res.company
        # (pola sama dengan penanda invoiced di Buat Invoice).
        company.sudo().hotel_audit_date = audit_date
        return {
            'type': 'ir.actions.act_window',
            'name': 'Night Audit',
            'res_model': 'hotel.night.audit',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
