from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

# Tanggal uji jauh di masa depan (Desember 2030). Hari: 10 Sel,
# 11 Rab, 12 Kam, 13 Jum, 14 SAB, 15 Min, 16 Sen, 17 Sel.
D10 = date(2030, 12, 10)
D11 = date(2030, 12, 11)
D12 = date(2030, 12, 12)
D13 = date(2030, 12, 13)
D14 = date(2030, 12, 14)
D15 = date(2030, 12, 15)
D16 = date(2030, 12, 16)
D17 = date(2030, 12, 17)
D7 = date(2030, 12, 7)
D8 = date(2030, 12, 8)
D9 = date(2030, 12, 9)


class TestAntiDoubleBooking(TransactionCase):
    """LIK-02: membuktikan aturan ketersediaan R29-R36 dengan skenario
    Diketahui - Ketika - Maka di docs/uji/anti-double-booking.md."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.Room = cls.env['hotel.room']
        cls.RoomType = cls.env['hotel.room.type']
        cls.guest = cls.env['res.partner'].create({'name': 'Tamu Stok'})

        # STD: 1 kamar (paling mudah bentrok)
        cls.std = cls.RoomType.create({
            'name': 'Standar Uji', 'code': 'ASD',
            'base_occupancy': 2, 'max_occupancy': 2,
            'base_rate': 300000,
        })
        cls.room_s101 = cls.Room.create({
            'name': 'S101', 'floor': 1, 'room_type_id': cls.std.id})
        cls.plan_std = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only STD', 'room_type_id': cls.std.id,
            'base_rate': 300000, 'is_default': True,
        })

        # DLX: 2 kamar, D102 Perbaikan -> stok jual 1
        cls.dlx = cls.RoomType.create({
            'name': 'Deluxe Uji', 'code': 'ADL',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
        })
        cls.room_d101 = cls.Room.create({
            'name': 'D101', 'floor': 1, 'room_type_id': cls.dlx.id})
        cls.room_d102 = cls.Room.create({
            'name': 'D102', 'floor': 1, 'room_type_id': cls.dlx.id,
            'room_status': 'maintenance'})
        cls.plan_dlx = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only DLX', 'room_type_id': cls.dlx.id,
            'base_rate': 600000, 'is_default': True,
        })

    def _book(self, check_in, check_out, room_type=None, room=None,
              confirm=True):
        res = self.Reservation.create({
            'partner_id': self.guest.id,
            'room_type_id': (room_type or self.std).id,
            'room_id': room.id if room else False,
            'check_in': check_in,
            'check_out': check_out,
            'adults': 1,
        })
        if confirm:
            res.action_confirm()
        return res

    # -----------------------------------------------------------
    # A. Partisi tanggal (S1-S8), acuan Confirmed STD 10-12
    # -----------------------------------------------------------

    def test_s1_sepenuhnya_sebelum_diterima(self):
        self._book(D10, D12)
        self._book(D7, D9)  # 7-9 Des: boleh

    def test_s2_menempel_di_depan_diterima(self):
        """Kasus batas: check-out 10 tidak bentrok check-in 10 (pakai <)."""
        self._book(D10, D12)
        self._book(D8, D10)  # 8-10 Des: boleh

    def test_s3_beririsan_di_depan_ditolak(self):
        self._book(D10, D12)
        with self.assertRaises(ValidationError) as ctx, self.env.cr.savepoint():
            self._book(D9, D11)
        self.assertIn('penuh', str(ctx.exception))

    def test_s4_sama_persis_ditolak(self):
        self._book(D10, D12)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._book(D10, D12)

    def test_s5_di_dalam_ditolak(self):
        self._book(D10, D12)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._book(D10, D11)

    def test_s6_beririsan_di_belakang_ditolak(self):
        self._book(D10, D12)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._book(D11, D13)

    def test_s7_menempel_di_belakang_diterima(self):
        """Kasus batas kedua: 12-14 boleh karena malam 12 bebas."""
        self._book(D10, D12)
        second = self._book(D12, D14)
        self.assertEqual(second.state, 'confirmed')

    def test_s8_sepenuhnya_sesudah_diterima(self):
        self._book(D10, D12)
        self._book(D13, D15)  # Jum-Min 2030: 2 malam, tetap sah varian A

    # -----------------------------------------------------------
    # B. Status yang tidak memegang stok (S9-S11)
    # -----------------------------------------------------------

    def test_s9_dibatalkan_melepas_stok(self):
        first = self._book(D10, D12)
        first.action_cancel()
        self._book(D10, D12)  # boleh

    def test_s10_no_show_melepas_stok(self):
        first = self._book(D10, D12)
        first.action_no_show()
        self._book(D10, D12)  # boleh

    def test_s11_pending_dengan_hold_aktif_menahan_stok(self):
        """Keputusan desain: Pending dianggap menahan stok (hold aktif;
        kedaluwarsa hold = fase berikutnya)."""
        self._book(D10, D12, confirm=False)  # Pending
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._book(D10, D12, confirm=False)

    # -----------------------------------------------------------
    # C. Kamar fisik (S12-S13)
    # -----------------------------------------------------------

    def test_s12_kamar_perbaikan_mengurangi_stok(self):
        """DLX 2 kamar, D102 Perbaikan -> stok jual 1; Confirmed pertama
        menghabiskan stok."""
        self._book(D10, D12, room_type=self.dlx)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._book(D10, D12, room_type=self.dlx)

    def test_s13_kamar_fisik_sama_dilarang_kamar_lain_boleh(self):
        """DLX 2 kamar layak jual: D101 tidak boleh dipakai dua reservasi
        beririsan (R30); D102 boleh."""
        self.room_d102.room_status = 'available'
        res_a = self._book(D10, D12, room_type=self.dlx, room=self.room_d101)
        res_b = self._book(D12, D14, room_type=self.dlx)
        # menempel: tidak beririsan, D101 boleh dipakai lagi
        res_b.room_id = self.room_d101
        # kini buat C beririsan dengan A dan paksa D101
        res_c = self._book(D11, D13, room_type=self.dlx)
        with self.assertRaises(ValidationError) as ctx, self.env.cr.savepoint():
            res_c.room_id = self.room_d101
        self.assertIn('sudah dipakai reservasi lain', str(ctx.exception))
        res_c.room_id = self.room_d102
        self.assertEqual(res_c.room_id, self.room_d102)

    # -----------------------------------------------------------
    # D. Aksi ubah (S14-S15)
    # -----------------------------------------------------------

    def test_s14_perpanjang_yang_menabrak_ditolak(self):
        """Perpanjang A 10-12 -> 10-16 menabrak B 15-17 (malam 15-16);
        A tidak bentrok dengan dirinya sendiri."""
        self._book(D10, D12)
        res_b = self._book(D15, D17)
        res_a = self.Reservation.search([
            ('check_out', '=', D12), ('room_type_id', '=', self.std.id)])
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            res_a.check_out = D16
        # perpanjang ke tanggal bebas: boleh
        res_a.check_out = D14

    def test_s15_ganti_tipe_yang_penuh_ditolak(self):
        self._book(D10, D12, room_type=self.std)          # STD penuh
        self._book(D10, D12, room_type=self.dlx)          # DLX penuh (stok 1)
        res_a = self.Reservation.search([
            ('room_type_id', '=', self.std.id)])
        # ganti rate plan sekalian supaya penolakan benar dari stok,
        # bukan dari constraint rate-plan-milik-tipe
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            res_a.write({
                'room_type_id': self.dlx.id,
                'rate_plan_id': self.plan_dlx.id,
            })

    # -----------------------------------------------------------
    # E. Varian LIK-01 terhadap stok (S16-S17)
    # -----------------------------------------------------------

    def test_s16_varian_a_ditolak_walau_stok_kosong(self):
        """Stok kosong pun, Sabtu 1 malam tetap ditolak varian A -
        pesan varian, bukan pesan stok."""
        with self.assertRaises(ValidationError) as ctx, self.env.cr.savepoint():
            self._book(D14, D15)  # malam Sabtu saja
        self.assertIn('minimal menginap 2 malam', str(ctx.exception))

    def test_s17_stok_ditolak_meski_ada_diskon_varian_c(self):
        """Confirmed 7 malam (dapat diskon C) memegang stok; reservasi
        lain pada tanggal sama tetap ditolak stok."""
        first = self._book(D10, D17)
        self.assertEqual(first.discount_amount, 210000)  # 10% x 7 x 300.000
        with self.assertRaises(ValidationError) as ctx, self.env.cr.savepoint():
            self._book(D10, D12)
        self.assertIn('penuh', str(ctx.exception))
