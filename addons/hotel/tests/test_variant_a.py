from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

# Kalender Desember 2026: Kamis 10, Jumat 11, Sabtu 12, Minggu 13
D_KAMIS = date(2026, 12, 10)
D_JUMAT = date(2026, 12, 11)
D_SABTU = date(2026, 12, 12)
D_MINGGU = date(2026, 12, 13)
D_SENIN = date(2026, 12, 14)


class TestVariantAMinStaySaturday(TransactionCase):
    """Varian A: reservasi yang mencakup malam Sabtu wajib minimal
    2 malam."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Tamu Varian A'})
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe VarA', 'code': 'VAD',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only VarA',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })

    def _create(self, check_in, check_out):
        return self.Reservation.create({
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': check_in,
            'check_out': check_out,
            'adults': 2,
        })

    def test_sabtu_satu_malam_ditolak(self):
        """Sabtu-Minggu = hanya malam Sabtu → ditolak."""
        with self.assertRaises(ValidationError) as ctx, self.env.cr.savepoint():
            self._create(D_SABTU, D_MINGGU)
        self.assertIn('minimal menginap 2 malam', str(ctx.exception))

    def test_jumat_minggu_dua_malam_lolos(self):
        """Jumat-Sabtu = 2 malam (termasuk malam Sabtu) → lolos."""
        res = self._create(D_JUMAT, D_MINGGU)
        self.assertEqual(len(res.night_ids), 2)

    def test_sabtu_senin_dua_malam_lolos(self):
        """Sabtu-Minggu-Sabtu... Sabtu s/d Senin = malam Sabtu + Minggu → lolos."""
        res = self._create(D_SABTU, D_SENIN)
        self.assertEqual(len(res.night_ids), 2)

    def test_kamis_jumat_satu_malam_lolos(self):
        """Kamis-Jumat = 1 malam tapi tidak menyentuh malam Sabtu → lolos."""
        res = self._create(D_KAMIS, D_JUMAT)
        self.assertEqual(len(res.night_ids), 1)

    def test_ubah_tanggal_menjadi_sabtu_satu_malam_ditolak(self):
        """Constraint juga bekerja saat reservasi diedit, bukan hanya saat
        dibuat: Sabtu-Minggu-Sabtu (2 malam, sah) dipendekkan menjadi
        malam Sabtu saja → ditolak."""
        res = self._create(D_SABTU, D_SENIN)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            res.check_out = D_MINGGU
