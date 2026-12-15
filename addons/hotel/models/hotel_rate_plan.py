from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HotelRatePlan(models.Model):
    _name = 'hotel.rate.plan'
    _description = 'Rate Plan'
    _inherit = ['hotel.currency.mixin']
    _order = 'room_type_id, name'

    name = fields.Char(string='Nama', required=True)
    room_type_id = fields.Many2one(
        'hotel.room.type',
        string='Tipe Kamar',
        required=True,
        ondelete='restrict',
    )
    meal_package = fields.Selection(
        selection=[
            ('none', 'Tanpa Makan'),
            ('breakfast', 'Dengan Sarapan'),
            ('half_board', 'Half Board'),
            ('full_board', 'Full Board'),
        ],
        string='Paket Makan',
        required=True,
        default='none',
    )
    base_rate = fields.Monetary(string='Tarif Dasar', required=True)
    is_default = fields.Boolean(string='Default')
    is_net_price = fields.Boolean(
        string='Harga Nett',
        help='Varian A (LIK-03): tarif rate plan ini SUDAH termasuk '
             'service charge dan PBJT (mis. Rp1.210.000 nett). Sistem '
             'memecah mundur: DPP = tarif ÷ (1 + tarif pajak gabungan). '
             'Wajib memakai pajak versi "Termasuk Harga".')
    tax_ids = fields.Many2many(
        'account.tax',
        relation='hotel_rate_plan_tax_rel',
        string='Pajak Malam',
        domain=[('type_tax_use', '=', 'sale')],
        default=lambda self: self._default_tax_ids(),
        help='Pajak yang dikenakan pada tarif malam, dihitung mesin pajak '
             'Odoo (account.tax). Urutan service charge (memengaruhi dasar '
             'pajak berikutnya) dulu, baru PBJT — total pungutan 21%, '
             'bukan 20%. Tarif tidak ditulis di kode (R40-R41).')

    @api.model
    def _default_tax_ids(self):
        taxes = self.env['account.tax']
        for xmlid in ('hotel.tax_service_charge_10', 'hotel.tax_pbjt_10'):
            taxes |= self.env.ref(xmlid, raise_if_not_found=False)
        return taxes

    season_ids = fields.One2many(
        'hotel.rate.season', 'rate_plan_id', string='Musim Tarif')
    override_ids = fields.One2many(
        'hotel.rate.override', 'rate_plan_id', string='Override per Tanggal')

    @api.constrains('room_type_id', 'is_default')
    def _check_single_default(self):
        for plan in self:
            if not plan.is_default:
                continue
            other_default = self.search_count([
                ('room_type_id', '=', plan.room_type_id.id),
                ('is_default', '=', True),
                ('id', '!=', plan.id),
            ])
            if other_default:
                raise ValidationError(
                    'Hanya boleh satu rate plan default per tipe kamar. '
                    'Matikan penanda default di rate plan lain terlebih dahulu.'
                )

    @api.constrains('is_net_price', 'tax_ids')
    def _check_net_price_taxes(self):
        """R45: rate plan nett wajib memakai pajak versi "Termasuk Harga"
        (price_include), supaya DPP, service, dan PBJT dipecah mundur
        dari harga jual — bukan ditambahkan di atasnya."""
        for plan in self:
            if not plan.is_net_price:
                continue
            wrong = plan.tax_ids.filtered(lambda t: not t.price_include)
            if wrong:
                raise ValidationError(
                    'Rate plan nett harus memakai pajak versi "Termasuk '
                    'Harga". Pajak berikut masih memungut di atas tarif: '
                    '%s.' % ', '.join(wrong.mapped('name')))

    # ---------------------------------------------------------------
    # Copy sebagai rate plan baru
    # ---------------------------------------------------------------

    def copy(self, default=None):
        """Salin rate plan beserta seluruh musim dan override-nya.

        Salinan selalu non-default dan dinamai '(Salinan)' supaya
        constraint satu-default-per-tipe tidak terpicu. Pemakaian:
        salin BAR RO lalu ganti tipe kamarnya (mis. SPD -> DLD) atau
        paket makannya (Room Only -> Dengan Sarapan).
        """
        self.ensure_one()
        default = dict(default or {})
        default.setdefault('name', '%s (Salinan)' % self.name)
        default.setdefault('is_default', False)
        new_plan = super().copy(default)
        for season in self.season_ids:
            season.copy({'rate_plan_id': new_plan.id})
        for override in self.override_ids:
            override.copy({'rate_plan_id': new_plan.id})
        return new_plan

    def action_copy_as_new(self):
        """Tombol 'Copy sebagai Rate Plan Baru': buat salinan lalu buka
        dalam mode edit untuk diganti tipe kamar / paket makannya."""
        self.ensure_one()
        new_plan = self.copy()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Rate Plan (Salinan)',
            'res_model': 'hotel.rate.plan',
            'res_id': new_plan.id,
            'view_mode': 'form',
            'target': 'current',
        }
