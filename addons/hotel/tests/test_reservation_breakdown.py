from datetime import date

from odoo.tests import TransactionCase

# Kalender Desember 2026: Senin 7 s/d Senin 14 (7 malam; Jumat 11 dan
# Sabtu 12 adalah malam akhir pekan musim)
D_SENIN7 = date(2026, 12, 7)
D_SENIN14 = date(2026, 12, 14)
D_MINGGU13 = date(2026, 12, 13)


class TestReservationBreakdown(TransactionCase):
    """Rincian harga bertingkat di reservasi: Subtotal Kamar -> Diskon
    (persen) -> Biaya Tamu Tambahan -> Grand Total."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create(
            {'name': 'Tamu Rincian'})
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Rincian', 'code': 'RBD',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'extra_adult_charge': 150000,
            'extra_child_charge': 75000,
        })
        plan = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only Rincian',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        cls.env['hotel.rate.season'].create({
            'rate_plan_id': plan.id,
            'name': 'Akhir Pekan Rincian',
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

    def test_subtotal_kamar_sama_dengan_jumlah_tarif_malam(self):
        """7 malam: 5 x 600.000 + 2 x 720.000 (Jumat & Sabtu) = 4.440.000.
        Subtotal sudah memuat efek musim per malam."""
        res = self._create(D_SENIN14)
        self.assertEqual(res.room_subtotal, 4440000)

    def test_persen_dan_nominal_diskon_sejalan(self):
        """7 malam: persen 10, nominal 10% x subtotal = 444.000,
        grand total = subtotal - diskon."""
        res = self._create(D_SENIN14)
        self.assertEqual(res.discount_percent, 10.0)
        self.assertEqual(res.discount_amount, 444000)
        self.assertEqual(res.extra_charge_amount, 0)
        self.assertEqual(res.total_amount, 3996000)

    def test_tanpa_diskon_persen_nol(self):
        """6 malam: tidak ada diskon, persen 0, grand total = subtotal."""
        res = self._create(D_MINGGU13)
        self.assertEqual(res.discount_percent, 0.0)
        self.assertEqual(res.discount_amount, 0.0)
        self.assertEqual(res.total_amount, res.room_subtotal)

    def test_biaya_tamu_tambahan_terpisah_dan_tidak_didiskon(self):
        """7 malam + 1 dewasa tambahan: extra charge 1.050.000 penuh,
        grand total = subtotal - diskon + extra."""
        res = self._create(D_SENIN14, adults=3)
        self.assertEqual(res.room_subtotal, 4440000)
        self.assertEqual(res.discount_amount, 444000)
        self.assertEqual(res.extra_charge_amount, 1050000)
        self.assertEqual(res.total_amount, 5046000)

    def test_identitas_grand_total(self):
        """Grand Total = Subtotal - Diskon + Biaya Tambahan, berlaku di
        semua kasus."""
        res = self._create(D_SENIN14, adults=2, children=1,
                           children_below_6=0)
        self.assertEqual(
            res.total_amount,
            res.room_subtotal - res.discount_amount
            + res.extra_charge_amount,
        )
