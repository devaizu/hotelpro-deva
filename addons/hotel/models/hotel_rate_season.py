from odoo import api, fields, models
from odoo.exceptions import ValidationError

DAYS = ['monday', 'tuesday', 'wednesday', 'thursday',
        'friday', 'saturday', 'sunday']


class HotelRateSeason(models.Model):
    _name = 'hotel.rate.season'
    _description = 'Musim Tarif'
    _inherit = ['hotel.currency.mixin']
    _order = 'priority desc, date_start'

    rate_plan_id = fields.Many2one(
        'hotel.rate.plan',
        string='Rate Plan',
        required=True,
        ondelete='cascade',
    )
    name = fields.Char(string='Nama', required=True)
    date_start = fields.Date(string='Mulai', required=True)
    date_end = fields.Date(string='Selesai', required=True)

    # Batasan hari dalam minggu. Tidak ada yang dicentang = berlaku tiap hari.
    monday = fields.Boolean(string='Senin')
    tuesday = fields.Boolean(string='Selasa')
    wednesday = fields.Boolean(string='Rabu')
    thursday = fields.Boolean(string='Kamis')
    friday = fields.Boolean(string='Jumat')
    saturday = fields.Boolean(string='Sabtu')
    sunday = fields.Boolean(string='Minggu')

    adjustment_type = fields.Selection(
        selection=[
            ('percent', 'Persen dari Tarif Dasar'),
            ('fixed', 'Tarif Tetap'),
        ],
        string='Jenis Penyesuaian',
        required=True,
        default='percent',
    )
    percent_value = fields.Float(string='Persen (%)')
    fixed_rate = fields.Monetary(string='Tarif Tetap')
    priority = fields.Integer(
        string='Prioritas',
        default=10,
        help='Bila lebih dari satu musim aktif pada satu tanggal, '
             'musim dengan prioritas tertinggi yang dipakai.',
    )

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for season in self:
            if season.date_end < season.date_start:
                raise ValidationError(
                    'Tanggal selesai musim tarif tidak boleh '
                    'sebelum tanggal mulai.'
                )

    @api.constrains('adjustment_type', 'percent_value', 'fixed_rate')
    def _check_adjustment(self):
        for season in self:
            if season.adjustment_type == 'percent' and season.percent_value < 0:
                raise ValidationError(
                    'Persen penyesuaian tarif tidak boleh negatif.')
            if season.adjustment_type == 'fixed' and season.fixed_rate < 0:
                raise ValidationError(
                    'Tarif tetap musim tidak boleh negatif.')

    def matches_day(self, date):
        """Apakah musim berlaku pada `date` (sebuah `datetime.date`)?

        Musim berlaku bila tanggal di dalam rentang DAN hari itu
        dicentang (atau tidak ada hari yang dicentang = tiap hari).
        """
        if not (self.date_start <= date <= self.date_end):
            return False
        day_field = DAYS[date.weekday()]
        selected = any(getattr(self, d) for d in DAYS)
        return not selected or getattr(self, day_field)
