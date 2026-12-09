from datetime import date

from odoo.tests import TransactionCase

# Kalender Desember 2026: Senin 7 s/d Senin 14 (7 malam), Jumat 11 dan
# Sabtu 12 adalah akhir pekan musim.
D_SENIN7 = date(2026, 12, 7)
D_SENIN14 = date(2026, 12, 14)
D_MINGGU13 = date(2026, 12, 13)


class TestVariantCDiskonMenginapPanjang(TransactionCase):
    """Varian C: menginap 7 malam atau lebih mendapat diskon 10% dari
    tarif kamar; biaya tamu tambahan tidak didiskon."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Tamu Varian C'})
        # Deluxe: base 2, max 4, dasar 600.000, tambahan dewasa 150rb
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe VarC', 'code': 'VCD',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'extra_adult_charge': 150000,
        })
        plan = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only VarC',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        cls.env['hotel.rate.season'].create({
            'rate_plan_id': plan.id,
            'name': 'Akhir Pekan VarC',
            'date_start': date(2026, 1, 1),
            'date_end': date(2027, 1, 31),
            'friday': True, 'saturday': True,
            'adjustment_type': 'percent', 'percent_value': 20,
            'priority': 10,
        })

    def _create(self, check_out, **kw):
        vals = {
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': D_SENIN7,
            'check_out': check_out,
            'adults': 2,
        }
        vals.update(kw)
        return self.Reservation.create(vals)

    def test_tujuh_malam_dapat_diskon_sepuluh_persen(self):
        """7 malam (Senin 7 s/d Senin 14): 5 x 600.000 + 2 x 720.000
        (Jumat dan Sabtu) = 4.440.000. Diskon 10% = 444.000."""
        res = self._create(D_SENIN14)
        self.assertEqual(len(res.night_ids), 7)
        self.assertEqual(res.discount_amount, 444000)
        self.assertEqual(res.total_amount, 3996000)

    def test_enam_malam_tanpa_diskon(self):
        """6 malam (Senin s/d Minggu): 4 x 600.000 + 2 x 720.000 =
        3.840.000 tanpa diskon."""
        res = self._create(D_MINGGU13)
        self.assertEqual(len(res.night_ids), 6)
        self.assertEqual(res.discount_amount, 0.0)
        self.assertEqual(res.total_amount, 3840000)

    def test_diskon_tidak_mengenai_biaya_tamu_tambahan(self):
        """7 malam + 1 dewasa tambahan: biaya 150.000 x 7 = 1.050.000
        penuh tanpa diskon. Total = (4.440.000 - 444.000) + 1.050.000."""
        res = self._create(D_SENIN14, adults=3)
        self.assertEqual(res.discount_amount, 444000)
        self.assertEqual(res.total_amount, 5046000)

    def test_interaksi_varian_b_dan_c(self):
        """7 malam + 1 anak di bawah 6 (gratis): tidak ada biaya tambahan,
        total = tarif kamar setelah diskon saja."""
        res = self._create(D_SENIN14, children=1, children_below_6=1)
        self.assertEqual(res.discount_amount, 444000)
        self.assertEqual(res.total_amount, 3996000)

    def test_interaksi_varian_a_dan_c(self):
        """7 malam yang mencakup malam Sabtu memenuhi varian A secara
        otomatis dan tetap dapat diskon varian C."""
        res = self._create(D_SENIN14)
        self.assertEqual(res.state, 'pending')  # lolos constraint varian A
        self.assertEqual(res.discount_amount, 444000)
