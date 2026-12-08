"""Uji otomatis SmartPark QR (T01-T35): layanan (T01-T22), admin, pelanggan, pemisahan. Jalankan dari folder smartpark/:
   python -m unittest discover -s tests -t . -v
Library qrcode di-stub agar uji tidak bergantung pada pembuatan gambar QR."""
import os, sys, tempfile, types, unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
if "qrcode" not in sys.modules:
    try:
        import qrcode  # noqa
    except ImportError:
        sys.modules["qrcode"] = types.ModuleType("qrcode")

TMP = tempfile.mkdtemp()
os.environ["SMARTPARK_SECRET_KEY"] = "kunci-uji"
os.environ["SMARTPARK_ADMIN_PASSWORD"] = "rahasia-uji"
import config
config.DB_PATH = Path(TMP) / "uji.db"
config.QR_DIR = Path(TMP)
import database, layanan, pembayaran
from layanan import KesalahanLayanan
from models import Kendaraan
from pembayaran import MetodePembayaran, METODE
import admin_app, pelanggan_app, web_umum


class Dasar(unittest.TestCase):
    def setUp(self):
        if config.DB_PATH.exists():
            config.DB_PATH.unlink()
        database.inisialisasi_database()
        p = mock.patch.object(layanan, "buat_qr", lambda i: None)
        p.start(); self.addCleanup(p.stop)

    def daftar(self, plat="bh1234ab", jenis="motor", email="thea@mail.com"):
        return layanan.daftarkan_kendaraan("Thea", email, plat, jenis)

    def mundurkan(self, id_qr, jam=0, menit=0):
        waktu = (datetime.now() - timedelta(hours=jam, minutes=menit)).replace(microsecond=0)
        with database.koneksi() as c:
            c.execute("UPDATE transaksi SET waktu_masuk=? WHERE id_qr=?", (waktu.isoformat(), id_qr))


class TestLayanan(Dasar):
    def test_T01_registrasi_valid_dan_plat_dinormalisasi(self):
        k = self.daftar()
        self.assertEqual((k.nomor_polisi, k.jenis), ("BH 1234 AB", "Motor"))
        self.assertTrue(k.id_qr.startswith("SP-"))
    def test_T02_email_tidak_valid_ditolak(self):
        with self.assertRaisesRegex(KesalahanLayanan, "email"): self.daftar(email="bukan-email")
    def test_T03_plat_tidak_valid_ditolak(self):
        with self.assertRaisesRegex(KesalahanLayanan, "nomor polisi"): self.daftar(plat="12345")
    def test_T04_plat_ganda_beda_format_ditolak(self):
        self.daftar()
        with self.assertRaisesRegex(KesalahanLayanan, "sudah terdaftar"):
            self.daftar(plat="BH 1234 AB", email="lain@mail.com")
    def test_T05_jenis_tidak_valid_ditolak(self):
        with self.assertRaisesRegex(KesalahanLayanan, "Motor atau Mobil"): self.daftar(jenis="truk")
    def test_T06_data_kosong_ditolak(self):
        with self.assertRaisesRegex(KesalahanLayanan, "wajib diisi"):
            layanan.daftarkan_kendaraan("", "", "", "Motor")
    def test_T07_masuk_valid(self):
        k = self.daftar(); kend, waktu = layanan.catat_masuk(k.id_qr)
        self.assertEqual(kend.id_qr, k.id_qr)
    def test_T08_masuk_dobel_ditolak(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr)
        with self.assertRaisesRegex(KesalahanLayanan, "sudah tercatat"): layanan.catat_masuk(k.id_qr)
    def test_T09_qr_tidak_terdaftar_atau_format_salah(self):
        for qr in ("SP-00000000", "../etc/passwd", ""):
            with self.assertRaisesRegex(KesalahanLayanan, "tidak terdaftar"): layanan.catat_masuk(qr)
    def test_T10_biaya_motor_kurang_dari_1_jam_dibulatkan_1_jam(self):
        m = datetime(2026, 1, 1, 8)
        self.assertEqual(layanan.hitung_biaya("Motor", m, m + timedelta(minutes=5)), (1, 3000))
    def test_T11_biaya_mobil_2j10m_dibulatkan_3_jam(self):
        m = datetime(2026, 1, 1, 8)
        self.assertEqual(layanan.hitung_biaya("Mobil", m, m + timedelta(hours=2, minutes=10)), (3, 15000))
    def test_T12_batas_tepat_1_jam(self):
        m = datetime(2026, 1, 1, 8)
        self.assertEqual(layanan.hitung_biaya("Motor", m, m + timedelta(hours=1)), (1, 3000))
        self.assertEqual(layanan.hitung_biaya("Motor", m, m + timedelta(hours=1, seconds=1)), (2, 6000))
    def test_T13_keluar_tanpa_transaksi_aktif_ditolak(self):
        k = self.daftar()
        with self.assertRaisesRegex(KesalahanLayanan, "transaksi parkir aktif"): layanan.buat_tagihan(k.id_qr)
    def test_T14_alur_lengkap_masuk_tagihan_bayar_lunas(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr); self.mundurkan(k.id_qr, 2, 10)
        t = layanan.buat_tagihan(k.id_qr); self.assertEqual(layanan.ambil_transaksi(t)["biaya"], 9000)
        layanan.bayar(t, "QRIS", True); self.assertEqual(layanan.ambil_transaksi(t)["status"], "Lunas")
    def test_T15_pembayaran_gagal_status_tetap_berlangsung(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr)
        with self.assertRaisesRegex(KesalahanLayanan, "belum berhasil"): layanan.bayar(t, "QRIS", False)
        self.assertEqual(layanan.ambil_transaksi(t)["status"], "Berlangsung")
    def test_T16_bayar_dua_kali_ditolak(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr)
        layanan.bayar(t, "QRIS", True)
        with self.assertRaisesRegex(KesalahanLayanan, "sudah lunas"): layanan.bayar(t, "QRIS", True)
    def test_T17_metode_tidak_dikenal_ditolak(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr)
        with self.assertRaisesRegex(KesalahanLayanan, "metode"): layanan.bayar(t, "Kripto", True)
    def test_T18_kendaraan_bisa_masuk_lagi_setelah_lunas(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr)
        layanan.bayar(t, "E-Money", True); layanan.catat_masuk(k.id_qr)
    def test_T19_data_tersimpan_dan_dapat_dibaca_kembali(self):
        k = self.daftar(); self.assertEqual(layanan.cari_kendaraan(k.id_qr), k)
        self.assertEqual(len(layanan.semua_kendaraan()), 1)
    def test_T20_semua_metode_dapat_dipakai_lewat_antarmuka_yang_sama(self):
        for nama, m in METODE.items():
            self.assertIsInstance(m, MetodePembayaran); self.assertEqual(m.nama, nama)
            self.assertTrue(m.instruksi())
    def test_T21_metode_baru_ditambah_tanpa_mengubah_layanan(self):
        class Transfer(MetodePembayaran):
            nama = "Transfer"
            def instruksi(self): return "Transfer bank."
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr)
        with mock.patch.dict(METODE, {"Transfer": Transfer()}):
            layanan.bayar(t, "Transfer", True)
        self.assertEqual(layanan.ambil_transaksi(t)["metode_pembayaran"], "Transfer")
    def test_T22_kelas_abstrak_tidak_bisa_dibuat_objeknya(self):
        with self.assertRaises(TypeError): MetodePembayaran()


class WebDasar(Dasar):
    """Dua klien uji: satu untuk aplikasi admin, satu untuk aplikasi pelanggan."""
    def setUp(self):
        super().setUp()
        for a in (admin_app.app, pelanggan_app.app): a.config["TESTING"] = True
        for p in (admin_app.pembatas_login, pelanggan_app.pembatas_registrasi, pelanggan_app.pembatas_gerbang): p.reset()
        self.admin = admin_app.app.test_client()
        self.pel = pelanggan_app.app.test_client()
        # QR tidak dibuat sungguhan pada uji: tulis berkas PNG kosong sebagai pengganti
        def palsu(id_qr):
            lokasi = config.QR_DIR / f"{id_qr}.png"; lokasi.write_bytes(b"\x89PNG\r\n"); return lokasi
        p = mock.patch.object(web_umum, "buat_qr", palsu); p.start(); self.addCleanup(p.stop)

    @staticmethod
    def token(klien, halaman):
        klien.get(halaman)  # render halaman agar token CSRF dibuat
        with klien.session_transaction() as s: return s["csrf"]

    def login_admin(self):
        r = self.admin.post("/login", data={"password": "rahasia-uji", "csrf_token": self.token(self.admin, "/login")})
        self.assertEqual(r.status_code, 302)

    def post_pel(self, url, halaman, **data):
        return self.pel.post(url, data={**data, "csrf_token": self.token(self.pel, halaman)})


class TestAdmin(WebDasar):
    def test_T23_halaman_admin_butuh_login(self):
        for u in ("/", "/kendaraan", "/riwayat", "/kendaraan/SP-00000000"):
            r = self.admin.get(u); self.assertEqual(r.status_code, 302); self.assertIn("/login", r.location)
    def test_T24a_admin_post_tanpa_token_csrf_ditolak(self):
        self.assertEqual(self.admin.post("/login", data={"password": "rahasia-uji"}).status_code, 400)
    def test_T27a_admin_path_traversal_pada_gambar_qr_ditolak(self):
        self.login_admin()
        self.assertEqual(self.admin.get("/qr/..%2f..%2fetc%2fpasswd.png").status_code, 404)
        self.assertEqual(self.admin.get("/qr/SP-ZZZZZZZZ.png").status_code, 404)
    def test_T35_data_dari_pelanggan_terlihat_di_admin(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr); layanan.bayar(t, "QRIS", True)
        self.login_admin()
        self.assertIn("BH 1234 AB", self.admin.get("/kendaraan").get_data(as_text=True))
        riwayat = self.admin.get("/riwayat").get_data(as_text=True)
        self.assertIn("Lunas", riwayat); self.assertIn("QRIS", riwayat)
        self.assertEqual(self.admin.get(f"/qr/{k.id_qr}.png").status_code, 200)


class TestPelanggan(WebDasar):
    def test_T24b_pelanggan_post_tanpa_token_csrf_ditolak(self):
        self.assertEqual(self.pel.post("/masuk", data={"id_qr": "SP-00000000"}).status_code, 400)
    def test_T25_alur_web_pelanggan_daftar_masuk_keluar_bayar_tanpa_login(self):
        r = self.post_pel("/registrasi", "/registrasi", nama="Thea", email="thea@mail.com", nomor_polisi="bh1234ab", jenis="Motor")
        self.assertEqual(r.status_code, 302); self.assertIn("/kartu/SP-", r.location)
        id_qr = r.location.rsplit("/", 1)[1]
        self.assertIn("BH 1234 AB", self.pel.get(r.location).get_data(as_text=True))
        self.post_pel("/masuk", "/masuk", id_qr=id_qr)
        r = self.post_pel("/keluar", "/keluar", id_qr=id_qr); self.assertEqual(r.status_code, 302)
        self.assertIn("Rp 3.000", self.pel.get(r.location).get_data(as_text=True))
        self.post_pel(r.location, r.location, metode="QRIS", hasil="berhasil")
        self.assertIn("Lunas dengan QRIS", self.pel.get(r.location).get_data(as_text=True))
    def test_T26_tagihan_sesi_lain_tidak_bisa_dibuka(self):
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr)
        self.assertEqual(self.pel.get(f"/bayar/{t}").status_code, 404)
    def test_T27b_pelanggan_path_traversal_pada_gambar_qr_ditolak(self):
        self.assertEqual(self.pel.get("/qr/..%2f..%2fetc%2fpasswd.png").status_code, 404)
        self.assertEqual(self.pel.get("/qr/SP-ZZZZZZZZ.png").status_code, 404)
    def test_T31_qr_dan_kartu_hanya_untuk_sesi_pendaftar(self):
        r = self.post_pel("/registrasi", "/registrasi", nama="Thea", email="thea@mail.com", nomor_polisi="bh1234ab", jenis="Motor")
        id_qr = r.location.rsplit("/", 1)[1]
        self.assertEqual(self.pel.get(f"/qr/{id_qr}.png").status_code, 200)
        lain = pelanggan_app.app.test_client()   # sesi/browser lain
        self.assertEqual(lain.get(f"/qr/{id_qr}.png").status_code, 404)
        self.assertEqual(lain.get(f"/kartu/{id_qr}").status_code, 404)
    def test_T32_registrasi_tidak_valid_menampilkan_pesan_dan_tidak_menyimpan(self):
        r = self.post_pel("/registrasi", "/registrasi", nama="Thea", email="bukan-email", nomor_polisi="bh1234ab", jenis="Motor")
        self.assertEqual(r.status_code, 200); self.assertIn("Format email tidak valid", r.get_data(as_text=True))
        self.assertEqual(layanan.semua_kendaraan(), [])
    def test_T33_registrasi_dibatasi_10_per_jam_per_ip(self):
        for i in range(10):
            self.post_pel("/registrasi", "/registrasi", nama="A", email="x", nomor_polisi="1", jenis="Motor")
        r = self.post_pel("/registrasi", "/registrasi", nama="Thea", email="thea@mail.com", nomor_polisi="bh1234ab", jenis="Motor")
        self.assertEqual(r.status_code, 429); self.assertEqual(layanan.semua_kendaraan(), [])
    def test_T34_gerbang_memblokir_setelah_20_percobaan_gagal(self):
        for i in range(20): self.post_pel("/masuk", "/masuk", id_qr="SP-00000000")
        k = self.daftar()
        self.post_pel("/masuk", "/masuk", id_qr=k.id_qr)   # diblokir walau QR-nya benar
        with database.koneksi() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM transaksi").fetchone()[0], 0)


class TestPemisahan(WebDasar):
    def test_T28_aplikasi_admin_tidak_punya_rute_pelanggan(self):
        self.login_admin()
        for u in ("/registrasi", "/masuk", "/keluar", "/bayar/1", "/kartu/SP-00000000"):
            self.assertEqual(self.admin.get(u).status_code, 404, u)
    def test_T29_aplikasi_pelanggan_tidak_punya_rute_admin(self):
        for u in ("/login", "/riwayat", "/kendaraan", "/kendaraan/SP-00000000", "/logout"):
            self.assertEqual(self.pel.get(u).status_code, 404, u)
    def test_T30_nama_cookie_sesi_berbeda(self):
        self.assertNotEqual(admin_app.app.config["SESSION_COOKIE_NAME"], pelanggan_app.app.config["SESSION_COOKIE_NAME"])
        self.login_admin()
        self.assertIsNone(self.pel.get_cookie("smartpark_admin"))
        # sesi admin tidak otomatis membuka tagihan di aplikasi pelanggan
        k = self.daftar(); layanan.catat_masuk(k.id_qr); t = layanan.buat_tagihan(k.id_qr)
        self.assertEqual(self.pel.get(f"/bayar/{t}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
