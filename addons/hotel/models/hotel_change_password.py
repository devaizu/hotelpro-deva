from odoo import fields, models
from odoo.exceptions import AccessError, ValidationError


class HotelChangePasswordWizard(models.TransientModel):
    _name = 'hotel.change.password.wizard'
    _description = 'Ganti Password Pengguna (Manajer Hotel)'

    user_id = fields.Many2one(
        'res.users', string='Pengguna', required=True,
        default=lambda self: self.env.user)
    new_password = fields.Char(string='Password Baru', required=True)

    def action_change_password(self):
        """Manajer Hotel mengganti password user mana pun. Pengecekan
        hak di method (aturan project); penulisan password memakai sudo
        karena hak bawaan Odoo membatasi penulisan password user lain
        hanya untuk administrator."""
        self.ensure_one()
        if not self.env.user.has_group('hotel.group_manager'):
            raise AccessError(
                'Hanya Manajer Hotel yang dapat mengganti password '
                'pengguna lain.')
        if not self.new_password or len(self.new_password) < 4:
            raise ValidationError(
                'Password baru wajib diisi minimal 4 karakter.')
        self.user_id.sudo().write({'password': self.new_password})
        return {'type': 'ir.actions.act_window_close'}
