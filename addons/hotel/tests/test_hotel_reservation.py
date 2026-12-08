from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

# Kalender: 11 Des 2026 = Jumat, 12 Des = Sabtu,
# 25 Des 2026 = Jumat, 30 Des = Rabu, 31 Des = Kamis, 1 Jan 2027 = Jumat
D_JUMAT = date(2026, 12, 11)
D_SABTU = date(2026, 12, 12)
D_MINGGU = date(2026, 12, 13)
D_NATAL = date(2026, 12, 25)
D_DES30 = date(2026, 12, 30)
D_DES31 = date(2026, 12, 31)
D_JAN1 = date(2027, 1, 1)


class TestHotelReservation(TransactionCase):
    """Test reservasi: baris malam, urutan tarif, constraint, total."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.partner = cls.env['res.partner'].create({'name': 'Budi Tamu'})

        # Deluxe: base 2, max 4, dasar 600.000, tambahan dewasa 150rb / anak 75rb
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe', 'code': 'DLR',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'extra_adult_charge': 150000,
            'extra_child_charge': 75000,
        })
        cls.superior = cls.env['hotel.room.type'].create({
            'name': 'Superior', 'code': 'SPR',
            'base_occupancy': 2, 'max_occupancy': 2,
            'base_rate': 450000,
        })
        cls.plan = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only', 'room_type_id': cls.deluxe.id,
            'base_rate': 600000, 'is_default': True,
        })
        cls.plan_breakfast = cls.env['hotel.rate.plan'].create({
            'name': 'Dengan Sarapan', 'room_type_id': cls.deluxe.id,
            'base_rate': 700000,
        })
        # Musim akhir pekan sepanjang periode uji: Jumat & Sabtu +20%
        cls.env['hotel.rate.season'].create({
            'rate_plan_id': cls.plan.id,
            'name': 'Akhir Pekan',
            'date_start': date(2026, 1, 1),
            'date_end': date(2027, 1, 31),
            'friday': True, 'saturday': True,
            'adjustment_type': 'percent', 'percent_value': 20,
            'priority': 10,
        })
        # Override malam tahun baru
        cls.env['hotel.rate.override'].create({
            'rate_plan_id': cls.plan.id,
            'date': D_DES31,
            'fixed_rate': 1200000,
        })

    def _vals(self, **kw):
        vals = {
            'partner_id': self.partner.id,
            'room_type_id': self.deluxe.id,
            'check_in': D_JUMAT,
            'check_out': D_MINGGU,
            'adults': 2,
            'children': 0,
        }
        vals.update(kw)
        return vals

    # -----------------------------------------------------------
    # Nomor & default
    # -----------------------------------------------------------

    def test_nomor_dari_sequence(self):
        res = self.Reservation.create(self._vals())
        self.assertTrue(res.name.startswith('RES/'))
        res2 = self.Reservation.create(self._vals())
        self.assertNotEqual(res.name, res2.name)

    def test_rate_plan_default_terisi_otomatis(self):
        res = self.Reservation.create(self._vals())
        self.assertEqual(res.rate_plan_id, self.plan)

    # -----------------------------------------------------------
    # Baris malam & tarif (Contoh Angka PRD)
    # -----------------------------------------------------------

    def test_dua_malam_akhir_pekan_1440000(self):
        """Contoh Angka 2: Jumat-Minggu = 2 baris malam @720.000."""
        res = self.Reservation.create(self._vals())
        self.assertEqual(len(res.night_ids), 2)
        dates = {n.date for n in res.night_ids}
        self.assertEqual(dates, {D_JUMAT, D_SABTU})
        self.assertTrue(all(n.rate == 720000 for n in res.night_ids))
        self.assertTrue(all(n.rate_source == 'season' for n in res.night_ids))
        self.assertEqual(res.total_amount, 1440000)

    def test_override_1800000(self):
        """Contoh Angka 1: Kamis 30 Des - Sabtu 1 Jan.
        Malam 1 dasar 600.000, malam 2 override 1.200.000."""
        res = self.Reservation.create(
            self._vals(check_in=D_DES30, check_out=D_JAN1))
        self.assertEqual(len(res.night_ids), 2)
        rate_per_date = {n.date: n.rate for n in res.night_ids}
        self.assertEqual(rate_per_date[D_DES30], 600000)
        self.assertEqual(rate_per_date[D_DES31], 1200000)
        self.assertEqual(res.total_amount, 1800000)

    def test_override_mengalahkan_musim(self):
        """Jumat 25 Des juga musim akhir pekan, tetapi override kalah musim.
        Check-in Jumat 25 Des, check-out Minggu 27 Des (2 malam)."""
        self.env['hotel.rate.override'].create({
            'rate_plan_id': self.plan.id,
            'date': D_NATAL,
            'fixed_rate': 1500000,
        })
        res = self.Reservation.create(
            self._vals(check_in=D_NATAL, check_out=date(2026, 12, 27)))
        rate_per_date = {n.date: (n.rate, n.rate_source) for n in res.night_ids}
        self.assertEqual(rate_per_date[D_NATAL], (1500000, 'override'))
        self.assertEqual(rate_per_date[date(2026, 12, 26)], (720000, 'season'))

    def test_tarif_malam_tidak_berubah_saat_musim_diubah(self):
        """R5: mengubah musim setelahnya tidak mengubah tarif malam lama."""
        res = self.Reservation.create(self._vals())
        self.env['hotel.rate.season'].search(
            [('rate_plan_id', '=', self.plan.id)]).percent_value = 50
        res.invalidate_recordset(['night_ids'])
        self.assertTrue(all(n.rate == 720000 for n in res.night_ids))

    def test_ganti_rate_plan_hitung_ulang_semua_malam(self):
        """R5: ganti rate plan -> semua malam dihitung ulang.
        Rate plan sarapan tidak punya musim, jadi tarif = dasar 700.000."""
        res = self.Reservation.create(self._vals())
        res.rate_plan_id = self.plan_breakfast
        self.assertTrue(all(n.rate == 700000 for n in res.night_ids))
        self.assertEqual(res.total_amount, 1400000)

    def test_perpanjang_menghasilkan_malam_baru(self):
        """Tambah malam: baris lama tetap, malam baru pakai tarif kini."""
        res = self.Reservation.create(self._vals())
        res.check_out = date(2026, 12, 14)  # Senin
        nights = {n.date: n.rate for n in res.night_ids}
        self.assertEqual(len(nights), 3)
        self.assertEqual(nights[D_JUMAT], 720000)   # tarif lama tetap
        self.assertEqual(nights[D_SABTU], 720000)
        self.assertEqual(nights[D_MINGGU], 600000)  # Minggu bukan akhir pekan musim
        self.assertEqual(res.total_amount, 2040000)

    def test_perpendek_menghapus_malam(self):
        """Perpendek menginap: baris malam di luar rentang dihapus."""
        res = self.Reservation.create(self._vals())
        res.check_out = D_SABTU
        dates = {n.date for n in res.night_ids}
        self.assertEqual(dates, {D_JUMAT})
        self.assertEqual(res.total_amount, 720000)

    # -----------------------------------------------------------
    # Biaya tamu tambahan
    # -----------------------------------------------------------

    def test_tamu_tambahan_dewasa(self):
        """3 dewasa di Deluxe (base 2): 1 dewasa tambahan per malam."""
        res = self.Reservation.create(self._vals(adults=3))
        # 2 x 720.000 + 2 x 150.000
        self.assertEqual(res.total_amount, 1740000)

    def test_tamu_tambahan_anak_setelah_dewasa_penuh(self):
        """Base diisi dewasa dulu; kelebihan berikutnya anak."""
        # 2 dewasa (base penuh) + 2 anak = 2 anak tambahan
        res = self.Reservation.create(self._vals(children=2))
        # 2 x 720.000 + 2 x (2 x 75.000)
        self.assertEqual(res.total_amount, 1740000)

    def test_anak_di_dalam_base_gratis(self):
        """1 dewasa + 1 anak pada base 2: tidak ada biaya tambahan."""
        res = self.Reservation.create(self._vals(adults=1, children=1))
        self.assertEqual(res.total_amount, 1440000)

    # -----------------------------------------------------------
    # Constraint (Kelompok 3)
    # -----------------------------------------------------------

    def test_check_out_sama_dengan_check_in_ditolak(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Reservation.create(
                self._vals(check_in=D_JUMAT, check_out=D_JUMAT))

    def test_dewasa_minimal_1(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Reservation.create(self._vals(adults=0))

    def test_lebihi_kapasitas_maksimal_ditolak(self):
        """5 tamu di Deluxe (max 4) ditolak."""
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Reservation.create(
                self._vals(adults=3, children=2))

    def test_penuhi_kapasitas_maksimal_lolos(self):
        """4 tamu di Deluxe (max 4) lolos."""
        res = self.Reservation.create(
            self._vals(adults=2, children=2))
        self.assertEqual(res.state, 'pending')

    def test_rate_plan_bukan_milik_tipe_ditolak(self):
        plan_suite = self.env['hotel.rate.plan'].create({
            'name': 'Room Only Superior',
            'room_type_id': self.superior.id,
            'base_rate': 450000,
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Reservation.create(
                self._vals(rate_plan_id=plan_suite.id))

    def test_kamar_bukan_milik_tipe_ditolak(self):
        room_sup = self.env['hotel.room'].create({
            'name': 'A101', 'floor': 1,
            'room_type_id': self.superior.id,
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Reservation.create(
                self._vals(room_id=room_sup.id))

    def test_kamar_perbaikan_ditolak(self):
        room = self.env['hotel.room'].create({
            'name': 'B201', 'floor': 2,
            'room_type_id': self.deluxe.id,
            'room_status': 'maintenance',
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Reservation.create(self._vals(room_id=room.id))

    def test_reservasi_tidak_boleh_dihapus(self):
        """R22: unlink selalu ditolak; gunakan Batal/No-show."""
        res = self.Reservation.create(self._vals())
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            res.unlink()
