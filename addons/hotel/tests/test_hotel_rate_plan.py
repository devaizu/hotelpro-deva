from datetime import date

from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase


class TestHotelRatePlan(TransactionCase):
    """Test rate plan (default tunggal), musim tarif, dan override."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.RoomType = cls.env['hotel.room.type']
        cls.RatePlan = cls.env['hotel.rate.plan']
        cls.Season = cls.env['hotel.rate.season']
        cls.Override = cls.env['hotel.rate.override']

        cls.deluxe = cls.RoomType.create({
            'name': 'Deluxe', 'code': 'DLP',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.suite = cls.RoomType.create({
            'name': 'Suite', 'code': 'SUI',
            'base_occupancy': 3, 'max_occupancy': 5,
            'base_rate': 1200000,
        })
        cls.plan = cls.RatePlan.create({
            'name': 'Room Only',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })

    def test_hanya_satu_default_per_tipe(self):
        """Rate plan default kedua pada tipe kamar yang sama ditolak."""
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.RatePlan.create({
                'name': 'Dengan Sarapan',
                'room_type_id': self.deluxe.id,
                'base_rate': 700000,
                'is_default': True,
            })

    def test_default_di_tipe_lain_boleh(self):
        """Rate plan default pada tipe kamar berbeda itu sah."""
        plan = self.RatePlan.create({
            'name': 'Room Only Suite',
            'room_type_id': self.suite.id,
            'base_rate': 1200000,
            'is_default': True,
        })
        self.assertTrue(plan.is_default)

    def test_matikan_default_lalu_buat_default_baru(self):
        """Setelah default lama dimatikan, default baru boleh dibuat."""
        self.plan.is_default = False
        plan = self.RatePlan.create({
            'name': 'Dengan Sarapan',
            'room_type_id': self.deluxe.id,
            'base_rate': 700000,
            'is_default': True,
        })
        self.assertTrue(plan.is_default)

    def test_musim_tanggal_selesai_tidak_boleh_sebelum_mulai(self):
        """Rentang tanggal musim harus valid."""
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Season.create({
                'rate_plan_id': self.plan.id,
                'name': 'Akhir Pekan',
                'date_start': date(2026, 12, 31),
                'date_end': date(2026, 12, 25),
                'adjustment_type': 'percent',
                'percent_value': 20,
            })

    def test_musim_persen_tidak_boleh_negatif(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Season.create({
                'rate_plan_id': self.plan.id,
                'name': 'Diskon Negatif',
                'date_start': date(2026, 7, 1),
                'date_end': date(2026, 7, 31),
                'adjustment_type': 'percent',
                'percent_value': -10,
            })

    def test_matches_day_dalam_rentang(self):
        """matches_day: berlaku di dalam rentang dan hari yang dicentang."""
        season = self.Season.create({
            'rate_plan_id': self.plan.id,
            'name': 'Akhir Pekan',
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'friday': True,
            'saturday': True,
            'adjustment_type': 'percent',
            'percent_value': 20,
        })
        jumat = date(2026, 12, 11)   # Jumat
        senin = date(2026, 12, 14)   # Senin
        self.assertTrue(season.matches_day(jumat))
        self.assertFalse(season.matches_day(senin))
        self.assertFalse(season.matches_day(date(2027, 1, 1)))  # di luar rentang

    def test_matches_day_tanpa_hari_berlaku_tiap_hari(self):
        """Musim tanpa hari terpilih berlaku setiap hari dalam rentang."""
        season = self.Season.create({
            'rate_plan_id': self.plan.id,
            'name': 'Natal-Tahun Baru',
            'date_start': date(2026, 12, 20),
            'date_end': date(2027, 1, 5),
            'adjustment_type': 'fixed',
            'fixed_rate': 900000,
        })
        self.assertTrue(season.matches_day(date(2026, 12, 20)))
        self.assertTrue(season.matches_day(date(2027, 1, 5)))   # batas inklusif
        self.assertFalse(season.matches_day(date(2027, 1, 6)))  # 1 hari setelahnya

    def test_override_unik_per_tanggal(self):
        """Satu rate plan tidak boleh punya dua override di tanggal yang sama."""
        self.Override.create({
            'rate_plan_id': self.plan.id,
            'date': date(2026, 12, 31),
            'fixed_rate': 1200000,
        })
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.Override.create({
                'rate_plan_id': self.plan.id,
                'date': date(2026, 12, 31),
                'fixed_rate': 1500000,
            })
