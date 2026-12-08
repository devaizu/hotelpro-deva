from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase


class TestHotelRoomType(TransactionCase):
    """Test aturan bisnis tipe kamar: kapasitas dan kode unik."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.RoomType = cls.env['hotel.room.type']
        cls.vals = {
            'name': 'Deluxe',
            'code': 'DLT',  # beda dari kode demo supaya tidak bentrok
            'base_occupancy': 2,
            'max_occupancy': 4,
            'base_rate': 600000,
        }

    def test_create_minimal(self):
        """Tipe kamar bisa dibuat; mata uang default = mata uang perusahaan."""
        room_type = self.RoomType.create(self.vals)
        self.assertEqual(room_type.name, 'Deluxe')
        self.assertEqual(room_type.currency_id, self.env.company.currency_id)

    def test_base_occupancy_minimal_1(self):
        """Kapasitas bawaan minimal 1 tamu."""
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.RoomType.create(dict(self.vals, code='X1', base_occupancy=0))

    def test_max_occupancy_tidak_boleh_di_bawah_base(self):
        """Kapasitas maksimal >= kapasitas bawaan."""
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.RoomType.create(dict(self.vals, code='X2', max_occupancy=1))

    def test_maksimal_boleh_sama_dengan_base(self):
        """Kapasitas maksimal = kapasitas bawaan itu sah (max >= base)."""
        room_type = self.RoomType.create(
            dict(self.vals, code='X3', max_occupancy=2))

        self.assertEqual(room_type.max_occupancy, 2)

    def test_kode_harus_unik(self):
        """Kode tipe kamar tidak boleh duplikat."""
        self.RoomType.create(self.vals)
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.RoomType.create(dict(self.vals, name='Deluxe Lain'))
