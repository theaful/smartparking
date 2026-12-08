"""Uji tambahan untuk perubahan optimasi (di luar T01-T27)."""
import sys, time, unittest
from datetime import datetime, timedelta
from unittest import mock
from tests import test_smartpark as ts
Dasar, WebDasar, layanan, database, config, web_umum, admin_app = ts.Dasar, ts.WebDasar, ts.layanan, ts.database, ts.config, ts.web_umum, ts.admin_app


class TestOptimasi(Dasar):
    def test_O1_statistik_pendapatan_hari_ini_saja(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr); layanan.bayar(t, "QRIS", True)
        k2 = self.daftar("bh9999zz", "Mobil", "b@mail.com"); layanan.catat_masuk(k2.id_qr); t2 = layanan.buat_tagihan(k2.id_qr); layanan.bayar(t2, "QRIS", True)
        kemarin = (datetime.now() - timedelta(days=1)).isoformat()
        with database.koneksi() as c:
            c.execute("UPDATE transaksi SET waktu_keluar=? WHERE id=?", (kemarin, t2))
        self.assertEqual(layanan.statistik()["pendapatan"], 3000)
    def test_O2_registrasi_mengembalikan_objek_sama_dengan_database(self):
        k = self.daftar(); self.assertEqual(k, layanan.cari_kendaraan(k.id_qr))
    def test_O3_masuk_dan_tagihan_memakai_satu_koneksi(self):
        k = self.daftar(); n = []
        asli = database.sqlite3.connect
        with mock.patch.object(database.sqlite3, "connect", side_effect=lambda *a, **kw: (n.append(1), asli(*a, **kw))[1]):
            layanan.catat_masuk(k.id_qr); self.assertEqual(len(n), 1)
            layanan.buat_tagihan(k.id_qr); self.assertEqual(len(n), 2)
    def test_O4_mode_wal_aktif(self):
        with database.koneksi() as c:
            self.assertEqual(c.execute("PRAGMA journal_mode").fetchone()[0], "wal")


class TestWebOptimasi(WebDasar):
    def test_O5_qr_dibuat_ulang_bila_berkas_hilang(self):
        self.login_admin(); k = self.daftar()
        berkas = config.QR_DIR / f"{k.id_qr}.png"; berkas.unlink(missing_ok=True)
        self.assertEqual(self.admin.get(f"/qr/{k.id_qr}.png").status_code, 200)
        self.assertTrue(berkas.exists())
    def test_O6_qr_kendaraan_tak_terdaftar_tidak_dibuat(self):
        self.login_admin()
        self.assertEqual(self.admin.get("/qr/SP-AAAAAAAA.png").status_code, 404)
        self.assertFalse((config.QR_DIR / "SP-AAAAAAAA.png").exists())
    def test_O7_pembatas_laju_membersihkan_kunci_lama(self):
        p = web_umum.PembatasLaju(5, 300)
        p._data["1.2.3.4"] = [time.time() - 1000]
        self.assertFalse(p.penuh("1.2.3.4")); self.assertNotIn("1.2.3.4", p._data)
        p._data["5.6.7.8"] = [time.time()] * 5
        self.assertTrue(p.penuh("5.6.7.8"))
        p.reset("5.6.7.8"); self.assertFalse(p.penuh("5.6.7.8"))
    def test_O8_modul_qr_dimuat_tanpa_library_qrcode(self):
        import importlib, qr_utils
        with mock.patch.dict(sys.modules, {"qrcode": None}):
            importlib.reload(qr_utils)
            with self.assertRaises(ImportError): qr_utils.buat_qr("SP-AAAAAAAA")


if __name__ == "__main__": unittest.main()
