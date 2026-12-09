from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

# Kalender Desember 2026: Jumat 11, Sabtu 12, Minggu 13
D_JUMAT = date(2026, 12, 11)
D_MINGGU = date(2026, 12, 13)


class TestVariantBTarifAnakUmur(TransactionCase):
    """Varian B: anak di bawah 6 tahun gratis; 6-12 tahun kena biaya
    tambahan anak; di atas 12 tahun dihitung dewasa."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Tamu Varian B'})
        # Deluxe: base 2, max 4, dasar 600.000, tambahan dewasa 150rb /
        # anak 75rb. Weekend: 720.000 per malam.
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe VarB', 'code': 'VBD',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'extra_adult_charge': 150000,
            'extra_child_charge': 75000,
        })
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only VarB',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        cls.env['hotel.rate.season'].create({
            'rate_plan_id': cls.env['hotel.rate.plan'].search(
                [('room_type_id', '=', cls.deluxe.id)], limit=1).id,
            'name': 'Akhir Pekan VarB',
            'date_start': date(2026, 1, 1),
            'date_end': date(2027, 1, 31),
            'friday': True, 'saturday': True,
            'adjustment_type': 'percent', 'percent_value': 20,
            'priority': 10,
        })

    def _create(self, adults=2, children=0, children_below_6=0):
        return self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': D_JUMAT,
            'check_out': D_MINGGU,
            'adults': adults,
            'children': children,
            'children_below_6': children_below_6,
        })

    def test_anak_bawah_6_gratis(self):
        """2 dewasa + 2 anak (semua di bawah 6): tidak ada biaya tambahan.
        Total = 2 x 720.000 saja."""
        res = self._create(children=2, children_below_6=2)
        self.assertEqual(res.total_amount, 1440000)

    def test_anak_6_12_kena_biaya_anak(self):
        """2 dewasa + 2 anak 6-12 tahun: keduanya berbayar.
        Total = 2 x 720.000 + 2 malam x (2 x 75.000)."""
        res = self._create(children=2, children_below_6=0)
        self.assertEqual(res.total_amount, 1740000)

    def test_campuran_umur_anak(self):
        """2 dewasa + 2 anak: 1 di bawah 6 (gratis), 1 berusia 8 tahun
        (berbayar). Total = 1.440.000 + 2 x 75.000."""
        res = self._create(children=2, children_below_6=1)
        self.assertEqual(res.total_amount, 1590000)

    def test_below_6_tidak_mengisi_kapasitas_bawaan_sebelum_dewasa(self):
        """Dewasa mengisi kapasitas bawaan lebih dulu; anak gratis tidak
        pernah berbayar walau melewati base."""
        # 1 dewasa + 1 anak (bawah 6): base 2 terisi keduanya, tidak ada
        # biaya tambahan walau komposisinya beda.
        res = self._create(adults=1, children=1, children_below_6=1)
        self.assertEqual(res.total_amount, 1440000)

    def test_below_6_lebih_dari_total_anak_ditolak(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create(children=2, children_below_6=3)

    def test_below_6_negatif_ditolak(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._create(children=1, children_below_6=-1)

    def test_anak_di_atas_12_input_sebagai_dewasa(self):
        """Aturan: di atas 12 tahun dihitung dewasa — tamu ke-3 diinput
        sebagai dewasa dan kena biaya dewasa tambahan."""
        res = self._create(adults=3)
        # 2 x 720.000 + 2 malam x 150.000 (1 dewasa tambahan)
        self.assertEqual(res.total_amount, 1740000)
