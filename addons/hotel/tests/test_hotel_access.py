from datetime import date

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase


class TestHotelAccess(TransactionCase):
    """Test hak akses dengan user non-admin sesuai matriks di
    docs/system/02-user-role-permission.md."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.Room = cls.env['hotel.room']
        cls.RoomType = cls.env['hotel.room.type']
        cls.RatePlan = cls.env['hotel.rate.plan']

        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe', 'code': 'DLA',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only', 'room_type_id': cls.deluxe.id,
            'base_rate': 600000, 'is_default': True,
        })
        cls.partner = cls.env['res.partner'].create({'name': 'Tamu Akses'})

        Groups = cls.env['res.groups']
        cls.user_reception = cls._user('resepsionis', [
            Groups.browse(cls.env.ref('hotel.group_reception').id)])
        cls.user_housekeeping = cls._user('housekeeping', [
            Groups.browse(cls.env.ref('hotel.group_housekeeping').id)])
        cls.user_manager = cls._user('manajer', [
            Groups.browse(cls.env.ref('hotel.group_manager').id)])
        cls.user_account = cls._user('akuntansi', [
            Groups.browse(cls.env.ref('hotel.group_account').id)])

        cls.room = cls.env['hotel.room'].create({
            'name': 'D301', 'floor': 3,
            'room_type_id': cls.deluxe.id,
        })

    @classmethod
    def _user(cls, name, groups):
        """User test selalu memakai grup Pengguna Internal bawaan Odoo,
        seperti user nyata â€” tanpa itu akses dasar (mata uang, perusahaan)
        ikut hilang."""
        group_ids = [cls.env.ref('base.group_user').id]
        group_ids += [g.id for g in groups]
        return cls.env['res.users'].create({
            'name': name.title(),
            'login': '%s_test' % name,
            'groups_id': [(6, 0, group_ids)],
        })

    # -----------------------------------------------------------
    # Resepsionis
    # -----------------------------------------------------------

    def test_resepsionis_bisa_buat_reservasi(self):
        """Resepsionis membuat reservasi; baris malam dibuat via sudo
        meski hak akses night-nya read-only."""
        res = self.Reservation.with_user(self.user_reception).create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': date(2026, 12, 11),
            'check_out': date(2026, 12, 13),
            'adults': 2,
        })
        self.assertEqual(len(res.night_ids), 2)
        self.assertEqual(res.state, 'pending')

    def test_resepsionis_tidak_bisa_ubah_tarif(self):
        """Matriks: resepsionis read-only untuk tarif."""
        plan = self.RatePlan.with_user(self.user_reception).search(
            [('room_type_id', '=', self.deluxe.id)], limit=1)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            plan.base_rate = 700000

    def test_resepsionis_tidak_bisa_hapus_kamar(self):
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.room.with_user(self.user_reception).unlink()

    def test_resepsionis_bisa_ubah_status_kamar(self):
        self.room.with_user(self.user_reception).room_status = 'blocked'
        self.assertEqual(self.room.room_status, 'blocked')

    # -----------------------------------------------------------
    # Housekeeping
    # -----------------------------------------------------------

    def test_housekeeping_bisa_ubah_status_kebersihan(self):
        self.room.with_user(self.user_housekeeping).housekeeping_status = 'cleaning'
        self.assertEqual(self.room.housekeeping_status, 'cleaning')

    def test_housekeeping_hanya_status_kebersihan(self):
        """Housekeeping tidak boleh menyentuh kolom lain di kamar â€”
        dicek di method, bukan hanya di tampilan."""
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.room.with_user(self.user_housekeeping).room_status = 'blocked'

    def test_housekeeping_tidak_bisa_ubah_nomor_kamar(self):
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.room.with_user(self.user_housekeeping).name = '999'

    def test_housekeeping_bisa_baca_reservasi_tapi_tidak_ubah(self):
        """Room Plan menampilkan nama tamu, jadi housekeeping boleh
        MEMBACA reservasi (read-only) — menulis tetap ditolak."""
        res = self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': date(2026, 12, 11),
            'check_out': date(2026, 12, 13),
            'adults': 2,
        })
        res_read = self.Reservation.with_user(self.user_housekeeping).browse(res.id)
        self.assertEqual(res_read.partner_id.name, 'Tamu Akses')
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            res_read.adults = 3

    # -----------------------------------------------------------
    # Akuntansi
    # -----------------------------------------------------------

    def test_akuntansi_bisa_baca_reservasi(self):
        res = self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': date(2026, 12, 11),
            'check_out': date(2026, 12, 13),
            'adults': 2,
        })
        res_read = self.Reservation.with_user(self.user_account).browse(res.id)
        self.assertEqual(res_read.total_amount, 1200000)

    def test_akuntansi_tidak_bisa_ubah_reservasi(self):
        res = self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': date(2026, 12, 11),
            'check_out': date(2026, 12, 13),
            'adults': 2,
        })
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            res.with_user(self.user_account).adults = 3

    # -----------------------------------------------------------
    # Manajer
    # -----------------------------------------------------------

    def test_manajer_bisa_ubah_tarif(self):
        plan = self.RatePlan.with_user(self.user_manager).search(
            [('room_type_id', '=', self.deluxe.id)], limit=1)
        plan.base_rate = 650000
        self.assertEqual(plan.base_rate, 650000)

    def test_manajer_bisa_buat_tipe_kamar(self):
        room_type = self.RoomType.with_user(self.user_manager).create({
            'name': 'Suite', 'code': 'SUI',
            'base_occupancy': 3, 'max_occupancy': 5,
            'base_rate': 1200000,
        })
        self.assertEqual(room_type.code, 'SUI')

    def test_manajer_mewarisi_grup_bawah(self):
        """Manajer ber-implied_ids reception & housekeeping, jadi lolos
        pembatasan housekeeping."""
        self.assertTrue(self.user_manager.has_group('hotel.group_reception'))
        self.assertTrue(self.user_manager.has_group('hotel.group_housekeeping'))
        self.room.with_user(self.user_manager).room_status = 'maintenance'
        self.assertEqual(self.room.room_status, 'maintenance')
