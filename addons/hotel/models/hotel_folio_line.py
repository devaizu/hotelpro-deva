from odoo import api, fields, models
from odoo.exceptions import ValidationError

# Status reservasi yang masih terbuka untuk charge baru (R37)
OPEN_STATES = ['pending', 'confirmed', 'check_in']


class HotelFolioLine(models.Model):
    _name = 'hotel.folio.line'
    _description = 'Baris Folio (Charge Tambahan)'
    _inherit = ['hotel.currency.mixin']
    _order = 'date, id'

    reservation_id = fields.Many2one(
        'hotel.reservation', string='Reservasi',
        required=True, ondelete='restrict')
    date = fields.Date(
        string='Tanggal',
        required=True,
        default=fields.Date.context_today,
        help='Tanggal charge terjadi. Charge tidak boleh bertanggal hari '
             'yang sudah ditutup night audit (berlaku penuh setelah '
             'Pertemuan 5).')
    category = fields.Selection(
        selection=[
            ('laundry', 'Laundry'),
            ('minibar', 'Minibar'),
            ('restaurant', 'Restoran'),
            ('early_checkin', 'Early Check-in'),
            ('late_checkout', 'Late Check-out'),
            ('no_show', 'Denda No-show'),
            ('damage', 'Kerusakan'),
            ('other', 'Lain-lain'),
        ],
        string='Kategori',
        required=True,
        default='other',
    )
    product_id = fields.Many2one(
        'product.product', string='Produk',
        required=True, ondelete='restrict',
        help='Produk menentukan akun pendapatan dan pajak baris ini.')
    quantity = fields.Float(
        string='Qty', required=True, default=1.0)
    price_unit = fields.Monetary(string='Harga Satuan', required=True)
    amount = fields.Monetary(
        string='Jumlah',
        compute='_compute_amount',
        store=True,
        help='Qty × Harga Satuan. Nilai dasar (DPP) sebelum pajak.')
    tax_ids = fields.Many2many(
        'account.tax',
        relation='hotel_folio_line_tax_rel',
        string='Pajak',
        compute='_compute_tax_ids',
        store=True,
        help='Diambil dari pajak penjualan produk — tidak diketik manual '
             '(aturan R40).')
    invoiced = fields.Boolean(
        string='Sudah Ditagih',
        default=False,
        copy=False,
        help='Diisi True oleh tombol Buat Invoice. Baris yang sudah '
             'ditagih tidak boleh diubah atau dihapus (aturan R38).')

    @api.depends('quantity', 'price_unit')
    def _compute_amount(self):
        for line in self:
            line.amount = line.currency_id.round(
                (line.quantity or 0.0) * (line.price_unit or 0.0))

    @api.depends('product_id', 'product_id.taxes_id')
    def _compute_tax_ids(self):
        """R40: pajak baris folio selalu ikut produk. Jika produk tidak
        dipajaki, baris ini tanpa pajak — bukan pajak diketik manual.
        Mengubah pajak produk juga memperbarui baris folio yang sudah
        ada (selama belum ditagih)."""
        for line in self:
            line.tax_ids = line.product_id.taxes_id

    # ---------------------------------------------------------------
    # Kunci folio setelah night audit (Pertemuan 5)
    # ---------------------------------------------------------------

    def _locked_by_audit(self):
        """True bila hari bisnis baris ini sudah ditutup night audit:
        tanggal baris pada atau sebelum hotel_audit_date perusahaan."""
        self.ensure_one()
        audit_date = self.reservation_id.company_id.hotel_audit_date
        return bool(audit_date and self.date and
                    self.date <= audit_date)

    # ---------------------------------------------------------------
    # Constraint aturan folio (R37-R40)
    # ---------------------------------------------------------------

    @api.constrains('reservation_id')
    def _check_reservation_open(self):
        """R37: charge hanya untuk reservasi terbuka."""
        for line in self:
            if line.reservation_id.state not in OPEN_STATES:
                raise ValidationError(
                    'Charge hanya boleh ditambahkan ke reservasi berstatus '
                    'Pending, Confirmed, atau Check-in. Status reservasi '
                    '%s: %s.' % (
                        line.reservation_id.name,
                        line.reservation_id.STATE_LABELS[
                            line.reservation_id.state]))

    @api.constrains('quantity', 'price_unit')
    def _check_amounts(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError('Qty baris folio harus lebih dari 0.')
            if line.price_unit < 0:
                raise ValidationError(
                    'Harga satuan baris folio tidak boleh negatif. '
                    'Koreksi/tagihan pembebasan dicatat lewat diskon atau '
                    'produk bernilai minus dari Manager.')

    # ---------------------------------------------------------------
    # Penjaga baris yang sudah ditagih (R38) dan hak hapus (R39)
    # ---------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        """Kunci folio: charge tidak boleh ditambahkan bertanggal hari
        bisnis yang sudah ditutup night audit. Charge yang terlambat
        dicatat dengan tanggal hari ini."""
        for vals in vals_list:
            line = self.new(vals)
            if line._locked_by_audit():
                raise ValidationError(
                    'Tanggal %s sudah ditutup night audit. Charge '
                    'terlambat dicatat dengan tanggal hari ini.'
                    % line.date)
        return super().create(vals_list)

    def write(self, vals):
        """R38: baris yang sudah masuk invoice bersifat tetap. Satu-satunya
        field yang boleh berubah adalah penanda invoiced itu sendiri
        (diisi oleh action_create_invoice).
        Kunci folio: baris bertanggal <= hari audit tidak boleh diubah —
        kecuali penanda invoiced oleh sistem."""
        if self.filtered('invoiced') and set(vals) != {'invoiced'}:
            raise ValidationError(
                'Baris folio yang sudah ditagih tidak boleh diubah.')
        if set(vals) != {'invoiced'} and \
                self.filtered(lambda l: l._locked_by_audit()):
            raise ValidationError(
                'Baris folio bertanggal hari bisnis yang sudah ditutup '
                'night audit tidak boleh diubah.')
        return super().write(vals)

    def unlink(self):
        """R38: baris yang sudah ditagih tidak boleh dihapus.
        R39: charge yang belum ditagih hanya boleh dihapus Manager.
        Kunci folio: baris bertanggal <= hari audit tidak boleh dihapus."""
        if self.filtered('invoiced'):
            raise ValidationError(
                'Baris folio yang sudah ditagih tidak boleh dihapus.')
        if self.filtered(lambda l: l._locked_by_audit()):
            raise ValidationError(
                'Baris folio bertanggal hari bisnis yang sudah ditutup '
                'night audit tidak boleh dihapus.')
        if not self.env.user.has_group('hotel.group_manager'):
            raise ValidationError(
                'Hanya Manager yang boleh menghapus charge folio.')
        return super().unlink()
