from datetime import date, timedelta

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

# Kalender Desember 2026: Senin 14, Selasa 15, Rabu 16
D_SENIN = date(2026, 12, 14)
D_SELASA = date(2026, 12, 15)
D_RABU = date(2026, 12, 16)

# Momen check-out uji: sebelum jam check-out 12.00 (tanpa denda varian A)
import datetime as _dt
CHECKOUT_JAM_10 = _dt.datetime(2026, 12, 16, 10, 0, 0)


@tagged('post_install', '-at_install')
class TestNightAuditBase(TransactionCase):
    """Hotel 3 kamar; reservasi tamu A menginap Senin-Rabu (2 malam).

    Konteks contoh bacaan Pertemuan 5 bagian 5: kamar tersedia,
    kamar terisi, dan pendapatan kamar dihitung malam per malam."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Reservation = cls.env['hotel.reservation']
        cls.NightAudit = cls.env['hotel.night.audit']
        # Perusahaan terpisah supaya kamar/reservasi demo (milik
        # perusahaan utama) tidak ikut terhitung di KPI.
        cls.company = cls.env['res.company'].create({
            'name': 'Hotel Uji Night Audit',
        })

        cls.acc_receivable = cls.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        cls.acc_income = cls.env['account.account'].search(
            [('account_type', '=', 'income')], limit=1)
        cls.tamu = cls.env['res.partner'].create({
            'name': 'Tamu Night Audit',
            'property_account_receivable_id': cls.acc_receivable.id,
        })
        cls.product_room = cls.env['product.product'].create({
            'name': 'Kamar Night Audit (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income.id,
        })
        cls.deluxe = cls.env['hotel.room.type'].create({
            'name': 'Deluxe Uji Audit', 'code': 'UAUD',
            'base_occupancy': 2, 'max_occupancy': 4,
            'base_rate': 600000,
            'product_id': cls.product_room.id,
            'company_id': cls.company.id,
        })
        cls.plan = cls.env['hotel.rate.plan'].create({
            'name': 'Room Only Audit',
            'room_type_id': cls.deluxe.id,
            'base_rate': 600000,
            'is_default': True,
        })
        # Produk denda no-show berpajak "++" - wajib untuk R56
        cls.product_denda = cls.env['product.product'].create({
            'name': 'Denda No-show (Test)',
            'type': 'service',
            'property_account_income_id': cls.acc_income.id,
            'taxes_id': [(6, 0, [
                cls.env.ref('hotel.tax_service_charge_10').id,
                cls.env.ref('hotel.tax_pbjt_10').id,
            ])],
        })
        cls.company.hotel_no_show_product_id = cls.product_denda
        cls.rooms = cls.env['hotel.room'].create([{
            'name': 'AUD-01', 'floor': 1, 'room_type_id': cls.deluxe.id,
        }, {
            'name': 'AUD-02', 'floor': 1, 'room_type_id': cls.deluxe.id,
        }, {
            'name': 'AUD-03', 'floor': 1, 'room_type_id': cls.deluxe.id,
        }])
        cls.res = cls.Reservation.create({
            'partner_id': cls.tamu.id,
            'room_type_id': cls.deluxe.id,
            'rate_plan_id': cls.plan.id,
            'check_in': D_SENIN,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': cls.company.id,
        })
        cls.res.action_confirm()
        cls.res.write({'room_id': cls.rooms[0].id})
        cls.res.action_check_in()

    @classmethod
    def _new_audit(cls, audit_date):
        return cls.NightAudit.create({
            'audit_date': audit_date,
            'company_id': cls.company.id,
        })


@tagged('post_install', '-at_install')
class TestDefaultCheckInHariBisnis(TestNightAuditBase):
    """Default check-in reservasi baru = hari bisnis aktif
    (audit terakhir + 1 hari); sebelum ada audit = hari kalender."""

    def test_default_sebelum_audit_adalah_hari_ini(self):
        """Bila belum ada night audit, default check-in = hari kalender."""
        default = self.Reservation.with_company(
            self.company)._default_check_in_date()
        self.assertEqual(default, date.today())

    def test_default_setelah_audit_adalah_hari_bisnis(self):
        """Setelah audit 15 Des ditutup, reservasi baru default
        check-in = 16 Des (audit terakhir + 1)."""
        self._new_audit(D_SENIN).action_close()
        self._new_audit(D_SELASA).action_close()
        self.assertEqual(self.company.hotel_audit_date, D_SELASA)
        default = self.Reservation.with_company(
            self.company)._default_check_in_date()
        self.assertEqual(default, D_RABU)

    def test_hotel_business_date_method(self):
        """res.company.hotel_business_date(): audit terakhir + 1 hari;
        sebelum ada audit = hari kalender (zona waktu user)."""
        self.assertEqual(
            self.company.hotel_business_date(), date.today())
        self._new_audit(D_SENIN).action_close()
        self.assertEqual(
            self.company.hotel_business_date(), D_SELASA)


@tagged('post_install', '-at_install')
class TestTutupHariRules(TestNightAuditBase):
    """Aturan Tutup Hari: tanggal, berurutan, tamu belum check-out."""

    def test_tolak_tanggal_belum_terjadi(self):
        """Menolak tanggal yang belum terjadi."""
        future = date.today() + timedelta(days=3)
        with self.assertRaises(ValidationError):
            self._new_audit(future).action_close()

    def test_tolak_melompati_tanggal(self):
        """Diketahui audit terakhir 14 Des (berurutan). Ketika auditor
        mencoba menutup 16 Des (melompati 15). Maka ditolak — yang
        boleh hanya 15 Des."""
        self._new_audit(D_SENIN).action_close()
        with self.assertRaises(ValidationError):
            self._new_audit(D_RABU).action_close()

    def test_hari_berurutan_lulus(self):
        """14 Des lalu 15 Des: berurutan, diterima."""
        self._new_audit(D_SENIN).action_close()
        self._new_audit(D_SELASA).action_close()
        self.assertEqual(self.company.hotel_audit_date, D_SELASA)

    def test_tolak_tamu_belum_check_out(self):
        """Diketahui tamu masih Check-in dengan check-out 16 Des.
        Ketika hari 16 Des mau ditutup. Maka ditolak — petugas harus
        check-out-kan atau perpanjang dulu."""
        self._new_audit(D_SENIN).action_close()
        self._new_audit(D_SELASA).action_close()
        self.assertEqual(self.res.state, 'check_in')
        with self.assertRaises(ValidationError):
            self._new_audit(D_RABU).action_close()
        # Setelah tamu di-check-out-kan, hari 16 Des bisa ditutup
        self.res.action_check_out(CHECKOUT_JAM_10)
        self._new_audit(D_RABU).action_close()
        self.assertEqual(self.company.hotel_audit_date, D_RABU)

    def test_resepsionis_bisa_mengakses_night_audit(self):
        """ACL: resepsionis (bukan superuser) bisa membaca & membuat
        record night audit — tanpa ini menu tak muncul bagi user nyata."""
        from odoo.exceptions import AccessError
        user = self.env['res.users'].create({
            'name': 'Resepsionis Audit',
            'login': 'resepsionis_audit',
            'company_id': self.company.id,
            'company_ids': [(6, 0, [self.company.id])],
            'groups_id': [(6, 0, [
                self.env.ref('hotel.group_reception').id,
                self.env.ref('base.group_user').id,
            ])],
        })
        audit = self._new_audit(D_SENIN).with_user(user)
        audit.action_close()  # create+write via user resepsionis
        self.assertEqual(audit.with_user(user).audit_date, D_SENIN)

    def test_night_audit_tertutup_tidak_bisa_dihapus(self):
        """Record audit yang sudah ditutup tidak boleh dihapus —
        snapshot laporan bersifat final (kejadian nyata: record 16 Des
        terhapus, snapshot asli hilang)."""
        audit = self._new_audit(D_SENIN)
        audit.action_close()
        with self.assertRaises(ValidationError):
            audit.unlink()

    def test_dua_kali_tutup_hari_sama_ditolak(self):
        """Satu hari bisnis hanya bisa ditutup satu kali - constraint
        unik (audit_date, company_id) menolak record kedua."""
        self._new_audit(D_SENIN).action_close()
        with self.assertRaises(Exception):
            self._new_audit(D_SENIN)


@tagged('post_install', '-at_install')
class TestNoShowOtomatis(TestNightAuditBase):
    """Langkah 4 Tutup Hari: calon no-show menjadi No-show, stok lepas."""

    def test_calon_no_show_menjadi_no_show(self):
        """Diketahui reservasi Confirmed check-in 14 Des belum datang.
        Ketika hari 14 Des ditutup. Maka reservasi menjadi No-show."""
        res2 = self.Reservation.create({
            'partner_id': self.tamu.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': D_SELASA,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': self.company.id,
        })
        res2.action_confirm()
        audit = self._new_audit(D_SELASA)
        audit.action_close()
        self.assertEqual(res2.state, 'no_show')
        self.assertEqual(audit.no_show_marked, 1)
        # Reservasi utama (Check-in) tidak terdampak
        self.assertEqual(self.res.state, 'check_in')

    def test_stok_kembali_tersedia_setelah_no_show(self):
        """Stok kamar malam no-show kembali tersedia — reservasi baru
        pada malam yang sama bisa dibuat."""
        res2 = self.Reservation.create({
            'partner_id': self.tamu.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': D_SELASA,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': self.company.id,
        })
        res2.action_confirm()
        self.assertEqual(len(res2.night_ids), 1)  # 15->16 = 1 malam
        self._new_audit(D_SELASA).action_close()
        self.assertEqual(res2.state, 'no_show')
        # Dengan 3 kamar dan 1 tamu menginap, 2 kamar masih bebas:
        # reservasi tumpang tindih tanggal sama harus bisa dibuat.
        res3 = self.Reservation.create({
            'partner_id': self.tamu.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': D_SELASA,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': self.company.id,
        })
        self.assertEqual(res3.state, 'pending')


@tagged('post_install', '-at_install')
class TestNoShowCharge(TestNightAuditBase):
    """R56: night audit menandai no-show -> hotel berhak charge 1 malam."""

    def _buat_reservasi_no_show(self, plan=None):
        res2 = self.Reservation.create({
            'partner_id': self.tamu.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': plan or self.plan.id,
            'check_in': D_SELASA,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': self.company.id,
        })
        res2.action_confirm()
        return res2

    def test_charge_no_show_satu_malam_tarif_malam_pertama(self):
        """Diketahui reservasi Confirmed check-in 15 Des belum datang.
        Ketika hari 15 Des ditutup. Maka reservasi No-show DAN charge
        1 malam sesuai tarif malam pertama (Rp600.000), kategori
        no_show, pajak dari produk denda ("++"), tercatat di riwayat."""
        res2 = self._buat_reservasi_no_show()
        self._new_audit(D_SELASA).action_close()
        self.assertEqual(res2.state, 'no_show')
        folio = res2.folio_line_ids.filtered(
            lambda l: l.category == 'no_show')
        self.assertEqual(len(folio), 1)
        self.assertEqual(folio.price_unit, 600000)  # 1 malam, bukan 2
        self.assertEqual(folio.product_id, self.product_denda)
        self.assertEqual(folio.tax_ids, self.product_denda.taxes_id)
        self.assertIn('Denda no-show', ' '.join(
            res2.message_ids.mapped('body')))

    def test_charge_mengikuti_tarif_override_malam_pertama(self):
        """Tarif malam pertama memakai override 15 Des = Rp750.000 -
        denda ikut tarif itu, bukan tarif dasar."""
        plan_override = self.env['hotel.rate.plan'].create({
            'name': 'RO Audit Override',
            'room_type_id': self.deluxe.id,
            'base_rate': 600000,
        })
        self.env['hotel.rate.override'].create({
            'rate_plan_id': plan_override.id,
            'date': D_SELASA,
            'fixed_rate': 750000,
        })
        res2 = self._buat_reservasi_no_show(plan_override)
        self.assertEqual(
            res2.night_ids.filtered(
                lambda n: n.date == D_SELASA).rate, 750000)
        self._new_audit(D_SELASA).action_close()
        folio = res2.folio_line_ids.filtered(
            lambda l: l.category == 'no_show')
        self.assertEqual(len(folio), 1)
        self.assertEqual(folio.price_unit, 750000)

    def test_no_show_manual_sebelum_audit_tidak_dicharge_ulang(self):
        """Reservasi yang sudah No-show manual (resepsionis) sebelum
        audit tidak mendapat charge saat hari ditutup - hanya reservasi
        yang SAAT AUDIT baru berubah menjadi No-show."""
        res2 = self.Reservation.create({
            'partner_id': self.tamu.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': D_SELASA,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': self.company.id,
        })
        res2.action_confirm()
        res2.action_no_show()  # manual, sebelum audit
        self._new_audit(D_SELASA).action_close()
        self.assertFalse(res2.folio_line_ids.filtered(
            lambda l: l.category == 'no_show'))

    def test_denda_tanpa_produk_ditolak(self):
        """Produk denda no-show wajib diisi di konfigurasi."""
        res2 = self._buat_reservasi_no_show()
        self.company.hotel_no_show_product_id = False
        with self.assertRaises(ValidationError):
            self._new_audit(D_SELASA).action_close()


class TestRiwayatTransaksi(TestNightAuditBase):
    """Data change history: siapa & kapan check-in/check-out."""

    def test_checkin_merekam_user_dan_waktu(self):
        user = self.env['res.users'].create({
            'name': 'Resepsionis Riwayat 2',
            'login': 'resepsionis_riwayat_2',
            'email': 'resepsionis.riwayat@hotel.local',
            'company_id': self.company.id,
            'company_ids': [(6, 0, [self.company.id])],
            'groups_id': [(6, 0, [
                self.env.ref('hotel.group_reception').id,
                self.env.ref('base.group_user').id,
            ])],
        })
        res2 = self.Reservation.create({
            'partner_id': self.tamu.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': D_SELASA,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': self.company.id,
        })
        res2.action_confirm()
        res2.with_user(user).write({'room_id': self.rooms[1].id})
        res2.with_user(user).action_check_in()
        self.assertEqual(res2.checkin_uid, user)
        self.assertTrue(res2.checkin_date)
        res2.with_user(user).action_check_out(CHECKOUT_JAM_10)
        self.assertEqual(res2.checkout_uid, user)
        self.assertTrue(res2.checkout_date)


class TestSnapshotKpi(TestNightAuditBase):
    """Langkah 5 Tutup Hari: snapshot statistik = hitungan manual."""

    def test_snapshot_kpi_cocok_hitungan_manual(self):
        """Kamar tersedia 3 (semua aktif); malam 14 Des terisi 1 kamar
        @600.000 -> Okupansi 33,3%, ADR 600.000, RevPAR 200.000."""
        audit = self._new_audit(D_SENIN)
        audit.action_close()
        self.assertEqual(audit.available_rooms, 3)
        self.assertEqual(audit.occupied_nights, 1)
        self.assertEqual(audit.room_revenue, 600000)
        self.assertAlmostEqual(audit.occupancy_rate, 100 / 3, places=6)
        self.assertEqual(audit.adr, 600000)
        self.assertEqual(audit.revpar, 200000)

    def test_kamar_perbaikan_tidak_dihitung_tersedia(self):
        """Kamar tersedia = aktif yang bukan Perbaikan/Diblokir."""
        self.rooms[1].write({'room_status': 'maintenance'})
        self.rooms[2].write({'room_status': 'blocked'})
        audit = self._new_audit(D_SENIN)
        audit.action_close()
        self.assertEqual(audit.available_rooms, 1)
        self.assertEqual(audit.occupied_nights, 1)
        # Pendapatan kamar sebelum service & PBJT: hanya tarif malam
        self.assertEqual(audit.room_revenue, 600000)
        self.assertAlmostEqual(audit.occupancy_rate, 100.0, places=6)
        self.assertEqual(audit.revpar, 600000)

    def test_reservasi_belum_check_in_tidak_dihitung_terisi(self):
        """Kamar terisi hanya dari reservasi Check-in/Check-out —
        reservasi Confirmed yang belum check-in tidak dihitung."""
        res2 = self.Reservation.create({
            'partner_id': self.tamu.id,
            'room_type_id': self.deluxe.id,
            'rate_plan_id': self.plan.id,
            'check_in': D_SELASA,
            'check_out': D_RABU,
            'adults': 1,
            'company_id': self.company.id,
        })
        res2.action_confirm()
        audit = self._new_audit(D_SELASA)
        stats = audit._day_stats()
        # Hanya reservasi utama (Check-in) yang menempati malam 15 Des;
        # res2 masih Confirmed - tidak dihitung terisi.
        self.assertEqual(stats['occupied_nights'], 1)
        self.assertEqual(stats['room_revenue'], 600000)
        self.assertEqual(stats['available_rooms'], 3)


@tagged('post_install', '-at_install')
class TestKunciFolio(TestNightAuditBase):
    """Langkah 6 Tutup Hari: folio bertanggal <= hari audit terkunci."""

    def _close(self):
        self._new_audit(D_SENIN).action_close()
        self._new_audit(D_SELASA).action_close()

    def test_charge_bertanggal_sudah_diaudit_ditolak(self):
        """Diketahui audit terakhir 15 Des. Ketika resepsionis menambah
        charge bertanggal 14 Des. Maka ditolak dengan pesan tanggal
        sudah ditutup."""
        self._close()
        product = self.env['product.product'].create({
            'name': 'Minibar Audit',
            'type': 'service',
        })
        with self.assertRaises(ValidationError):
            self.env['hotel.folio.line'].create({
                'reservation_id': self.res.id,
                'date': D_SENIN,
                'category': 'minibar',
                'product_id': product.id,
                'quantity': 1,
                'price_unit': 25000,
            })

    def test_charge_bertanggal_hari_ini_lulus(self):
        """Charge yang terlambat dicatat dengan tanggal hari ini —
        bukan tanggal yang sudah ditutup."""
        self._close()
        product = self.env['product.product'].create({
            'name': 'Minibar Audit 2',
            'type': 'service',
        })
        folio = self.env['hotel.folio.line'].create({
            'reservation_id': self.res.id,
            'date': D_RABU,
            'category': 'minibar',
            'product_id': product.id,
            'quantity': 1,
            'price_unit': 25000,
        })
        self.assertEqual(folio.amount, 25000)

    def test_baris_terkunci_tidak_bisa_diubah_dihapus(self):
        """Baris folio bertanggal <= hari audit: tidak bisa diubah
        atau dihapus."""
        product = self.env['product.product'].create({
            'name': 'Laundry Audit',
            'type': 'service',
        })
        folio = self.env['hotel.folio.line'].create({
            'reservation_id': self.res.id,
            'date': D_SELASA,
            'category': 'laundry',
            'product_id': product.id,
            'quantity': 1,
            'price_unit': 50000,
        })
        # Tutup 14 Des lalu 15 Des - baris laundry 15 Des terkunci
        self._new_audit(D_SENIN).action_close()
        self._new_audit(D_SELASA).action_close()
        with self.assertRaises(ValidationError):
            folio.write({'price_unit': 75000})
        with self.assertRaises(ValidationError):
            folio.unlink()
