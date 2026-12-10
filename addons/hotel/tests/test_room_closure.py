from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase

# Tanggal uji jauh di masa depan (Desember 2030) — pola yang sama
# dengan test_anti_double_booking.py.
D8 = date(2030, 12, 8)
D9 = date(2030, 12, 9)
D10 = date(2030, 12, 10)
D11 = date(2030, 12, 11)
D12 = date(2030, 12, 12)
D13 = date(2030, 12, 13)
D14 = date(2030, 12, 14)


class TestRoomClosure(TransactionCase):
    """R31: kamar yang ditutup (closure) pada suatu malam tidak
    dihitung sebagai stok — skenario S18-S20 di
    docs/uji/anti-double-booking.md."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.Room = cls.env['hotel.room']
        cls.RoomType = cls.env['hotel.room.type']
        cls.Closure = cls.env['hotel.room.closure']
        cls.guest = cls.env['res.partner'].create({'name': 'Tamu Closure'})

        # SPT: 2 kamar layak jual supaya efek satu penutupan terlihat.
        cls.spt = cls.RoomType.create({
            'name': 'Superior Uji', 'code': 'ASP',
            'base_occupancy': 2, 'max_occupancy': 2,
            'base_rate': 450000,
        })
        cls.room_p101 = cls.Room.create({
            'name': 'P101', 'floor': 2, 'room_type_id': cls.spt.id})
        cls.room_p102 = cls.Room.create({
            'name': 'P102', 'floor': 2, 'room_type_id': cls.spt.id})
        cls.env['hotel.rate.plan'].create({
            'name': 'Room Only SPT', 'room_type_id': cls.spt.id,
            'base_rate': 450000, 'is_default': True,
        })

    def _book(self, check_in, check_out):
        res = self.Reservation.create({
            'partner_id': self.guest.id,
            'room_type_id': self.spt.id,
            'check_in': check_in,
            'check_out': check_out,
            'adults': 1,
        })
        res.action_confirm()
        return res

    def test_s18_kamar_ditutup_mengurangi_stok(self):
        """Diketahui SPT 2 kamar, P102 ditutup malam 10 Des.
        Ketika stok malam 10 terpakai 1 lalu dibuat reservasi kedua
        10-11 Des. Maka ditolak; reservasi 11-12 Des (menempel dengan
        penutupan) tetap diterima."""
        self.Closure.create({
            'room_id': self.room_p102.id,
            'date_from': D10, 'date_to': D10,
            'reason': 'Cat ulang',
        })
        self._book(D10, D11)  # stok malam 10 habis (1 kamar ditutup)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._book(D10, D11)
        # malam 11 tidak ditutup: reservasi menempel boleh
        second = self._book(D11, D12)
        self.assertEqual(second.state, 'confirmed')

    def test_s19_penutupan_di_luar_tanggal_tak_mengganggu(self):
        """Diketahui P102 ditutup 8-9 Des. Ketika dibuat reservasi
        10-12 Des. Maka diterima — penutupan sudah berakhir."""
        self.Closure.create({
            'room_id': self.room_p102.id,
            'date_from': D8, 'date_to': D9,
        })
        self._book(D10, D12)

    def test_s20_batas_penutupan_malam_bukan_tanggal_checkout(self):
        """Batas R31: penutupan berakhir malam 9 (date_to=9) tidak
        menyentuh reservasi check-in 10 Des; penutupan mulai malam 12
        (date_from=12) tidak menyentuh reservasi check-out 12 Des
        (malam 12 tidak ada, R1)."""
        self.Closure.create({
            'room_id': self.room_p102.id,
            'date_from': D9, 'date_to': D9,
        })
        self.Closure.create({
            'room_id': self.room_p101.id,
            'date_from': D12, 'date_to': D13,
        })
        res = self._book(D10, D12)  # malam 10-11 saja
        self.assertEqual(res.state, 'confirmed')

    def test_detail_availability_mengurangi_penutupan(self):
        """Detail Availability: malam 10 sisa 1 (P102 ditutup),
        malam 11 sisa 2 — konsisten dengan _check_availability."""
        self.Closure.create({
            'room_id': self.room_p102.id,
            'date_from': D10, 'date_to': D10,
        })
        data = self.RoomType.get_detail_availability(
            start_date='2030-12-10')
        by_date = {row['date']: row for row in data['rows']}
        spt_cells = {
            cell['type_id']: cell['available']
            for cell in by_date['2030-12-10']['cells']
        }
        self.assertEqual(spt_cells[self.spt.id], 1)
        spt_cells_11 = {
            cell['type_id']: cell['available']
            for cell in by_date['2030-12-11']['cells']
        }
        self.assertEqual(spt_cells_11[self.spt.id], 2)
