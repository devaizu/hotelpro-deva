from datetime import date

from odoo.tests import TransactionCase


class TestRatePlanCopy(TransactionCase):
    """Test fitur 'Copy sebagai Rate Plan Baru': musim dan override
    ikut tersalin, salinan selalu non-default."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.RatePlan = cls.env['hotel.rate.plan']
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe', 'code': 'CPX',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.superior = cls.env['hotel.room.type'].create({
            'name': 'Superior', 'code': 'CPS',
            'base_occupancy': 2, 'max_occupancy': 2,
            'base_rate': 450000,
        })
        cls.plan = cls.RatePlan.create({
            'name': 'BAR RO CPX',
            'room_type_id': cls.deluxe.id,
            'meal_package': 'none',
            'base_rate': 600000,
            'is_default': True,
        })
        cls.season = cls.env['hotel.rate.season'].create({
            'rate_plan_id': cls.plan.id,
            'name': 'Akhir Pekan',
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'friday': True, 'saturday': True,
            'adjustment_type': 'percent', 'percent_value': 20,
            'priority': 10,
        })
        cls.override = cls.env['hotel.rate.override'].create({
            'rate_plan_id': cls.plan.id,
            'date': date(2026, 12, 31),
            'fixed_rate': 1200000,
        })

    def test_copy_membuat_salinan_baru(self):
        copy = self.plan.copy()
        self.assertNotEqual(copy.id, self.plan.id)
        self.assertEqual(copy.name, 'BAR RO CPX (Salinan)')

    def test_salinan_tidak_pernah_default(self):
        """Menyalin rate plan default tidak boleh melanggar constraint
        satu-default-per-tipe."""
        copy = self.plan.copy()
        self.assertFalse(copy.is_default)
        # default tetap di rate plan asli
        self.assertTrue(self.plan.is_default)

    def test_musim_dan_override_ikut_tersalin(self):
        copy = self.plan.copy()
        self.assertEqual(len(copy.season_ids), 1)
        season_copy = copy.season_ids
        self.assertEqual(season_copy.name, 'Akhir Pekan')
        self.assertEqual(season_copy.percent_value, 20)
        self.assertEqual(season_copy.date_start, date(2026, 1, 1))
        self.assertTrue(season_copy.friday and season_copy.saturday)
        self.assertEqual(len(copy.override_ids), 1)
        self.assertEqual(copy.override_ids.date, date(2026, 12, 31))
        self.assertEqual(copy.override_ids.fixed_rate, 1200000)

    def test_rate_plan_asli_tidak_berubah(self):
        before_seasons = len(self.plan.season_ids)
        before_overrides = len(self.plan.override_ids)
        self.plan.copy()
        self.assertEqual(len(self.plan.season_ids), before_seasons)
        self.assertEqual(len(self.plan.override_ids), before_overrides)

    def test_salinan_langsung_pakai_ganti_tipe(self):
        """Kasus pemakaian nyata: salin BAR RO SPD lalu ganti tipe kamar
        menjadi Deluxe — seluruh struktur harga ikut."""
        copy = self.plan.copy({'room_type_id': self.superior.id})
        self.assertEqual(copy.room_type_id, self.superior)
        self.assertEqual(copy.base_rate, 600000)
        self.assertEqual(len(copy.season_ids), 1)
        self.assertEqual(len(copy.override_ids), 1)

    def test_salinan_bisa_jadi_default_setelah_asli_dimatikan(self):
        copy = self.plan.copy()
        self.plan.is_default = False
        copy.is_default = True
        self.assertTrue(copy.is_default)
