from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase


class TestHotelUserManagement(TransactionCase):
    """Master data pengguna + ganti password (manajer atas user mana
    pun; user lain memakai preferensi bawaan Odoo)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Wizard = cls.env['hotel.change.password.wizard']
        cls.user_manager = cls.env['res.users'].create({
            'name': 'Manajer Uji User',
            'login': 'mgr_user_test',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('hotel.group_manager').id,
                # CRUD user di Odoo mensyaratkan grup bawaan
                # "Akses Hak Akses" (base.group_erp_manager) dan
                # "Manajer Kontak" (membuat user membuat res.partner)
                cls.env.ref('base.group_erp_manager').id,
                cls.env.ref('base.group_partner_manager').id,
            ])],
        })
        cls.user_target = cls.env['res.users'].create({
            'name': 'Resepsionis Uji User',
            'login': 'rcp_user_test',
            'password': 'rahasia-lama',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('hotel.group_reception').id,
            ])],
        })

    def _stored_hash(self, user):
        """Field password adalah compute (ORM mengembalikan '' bagi
        pembaca biasa); verifikasi hash langsung dari kolom penyimpanan."""
        self.env.cr.execute(
            "SELECT password FROM res_users WHERE id = %s", [user.id])
        return self.env.cr.fetchone()[0]

    def test_manajer_bisa_ganti_password_user_lain(self):
        hash_lama = self._stored_hash(self.user_target)
        wizard = self.Wizard.with_user(self.user_manager).create({
            'user_id': self.user_target.id,
            'new_password': 'rahasia-baru',
        })
        wizard.action_change_password()
        hash_baru = self._stored_hash(self.user_target)
        # hash berubah, terisi, dan bukan plaintext
        self.assertTrue(hash_baru)
        self.assertNotEqual(hash_baru, hash_lama)
        self.assertNotEqual(hash_baru, 'rahasia-baru')

    def test_non_manajer_ditolak(self):
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.Wizard.with_user(self.user_target).create({
                'user_id': self.user_target.id,
                'new_password': 'apa-saja',
            }).action_change_password()

    def test_password_terlalu_pendek_ditolak(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Wizard.with_user(self.user_manager).create({
                'user_id': self.user_target.id,
                'new_password': 'abc',
            }).action_change_password()

    def test_crud_pengguna_lewat_orm_bawaan(self):
        """Create/update (nonaktifkan) user memakai ORM bawaan oleh
        manajer; hapus user yang belum pernah aktif juga bisa."""
        user = self.env['res.users'].with_user(self.user_manager).create({
            'name': 'Housekeeping Uji User',
            'login': 'hk_user_test',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hotel.group_housekeeping').id,
            ])],
        })
        user.with_user(self.user_manager).write({'active': False})
        self.assertFalse(user.active)
        user.with_user(self.user_manager).unlink()
        self.assertFalse(self.env['res.users'].search([('login', '=', 'hk_user_test')]))
