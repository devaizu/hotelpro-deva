from psycopg2 import IntegrityError

from odoo.tests import TransactionCase


class TestHotelRoom(TransactionCase):
    """Test kamar fisik: relasi tipe kamar, nilai default status."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.RoomType = cls.env['hotel.room.type']
        cls.Room = cls.env['hotel.room']
        cls.room_type = cls.RoomType.create({
            'name': 'Superior',
            'code': 'SPT',
            'base_occupancy': 2,
            'max_occupancy': 2,
            'base_rate': 450000,
        })

    def _room_vals(self, name):
        return {
            'name': name,
            'floor': 1,
            'room_type_id': self.room_type.id,
        }

    def test_default_status(self):
        """Kamar baru: Tersedia dan Bersih."""
        room = self.Room.create(self._room_vals('A101'))
        self.assertEqual(room.room_status, 'available')
        self.assertEqual(room.housekeeping_status, 'clean')

    def test_nomor_kamar_unik(self):
        """Nomor kamar tidak boleh duplikat."""
        self.Room.create(self._room_vals('A101'))
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.Room.create(self._room_vals('A101'))

    def test_kamar_wajib_punya_tipe(self):
        """Kamar fisik wajib milik satu tipe kamar."""
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.Room.create({'name': '999'})

    def test_status_housekeeping_semua_pilihan(self):
        """Lima status housekeeping tersedia sesuai spesifikasi."""
        pilihan = [c[0] for c in self.Room._fields['housekeeping_status'].selection]
        self.assertEqual(
            pilihan,
            ['clean', 'dirty', 'cleaning', 'inspection', 'broken'],
        )
