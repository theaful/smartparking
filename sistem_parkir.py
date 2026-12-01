
from datetime import datetime

from database import koneksi
from registrasi import Registrasi
from transaksi import TransaksiParkir
from scanner import pindai_qr
from pembayaran import PembayaranQRIS, PembayaranEMoney


class SistemParkir:
    def __init__(self):
        self.registrasi = Registrasi()

    def baca_qr(self):
        pilihan = input(
            "Pindai dengan kamera? (y = kamera, lainnya = input ID): "
        ).strip().lower()

        if pilihan == "y":
            id_qr = pindai_qr()
            if id_qr:
                return id_qr
            print("Pemindaian dibatalkan atau gagal.")
            return None

        return input("Masukkan ID QR kendaraan: ").strip()

    def mesin_masuk(self):
        print("\n=== MESIN PARKIR MASUK ===")
        id_qr = self.baca_qr()

        if not id_qr:
            return

        kendaraan = self.registrasi.cari_kendaraan(id_qr)

        if kendaraan is None:
            print("QR tidak terdaftar. Gerbang tetap tertutup.")
            return

        with koneksi() as conn:
            aktif = conn.execute("""
                SELECT id FROM transaksi
                WHERE id_qr = ? AND status = 'Berlangsung'
            """, (id_qr,)).fetchone()

        if aktif:
            print("Kendaraan sudah tercatat di area parkir.")
            return

        transaksi = TransaksiParkir(id_qr, kendaraan)
        transaksi.simpan_masuk()

        print("QR valid.")
        print("Kendaraan:", kendaraan.nomor_polisi)
        print("Waktu masuk:", transaksi.waktu_masuk.strftime(
            "%d-%m-%Y %H:%M:%S"
        ))
        print("Gerbang masuk terbuka.")

    def mesin_keluar(self):
        print("\n=== MESIN PARKIR KELUAR ===")
        id_qr = self.baca_qr()

        if not id_qr:
            return

        kendaraan = self.registrasi.cari_kendaraan(id_qr)

        if kendaraan is None:
            print("QR tidak terdaftar.")
            return

        with koneksi() as conn:
            data = conn.execute("""
                SELECT * FROM transaksi
                WHERE id_qr = ? AND status = 'Berlangsung'
                ORDER BY id DESC LIMIT 1
            """, (id_qr,)).fetchone()

        if data is None:
            print("Tidak ditemukan transaksi parkir aktif.")
            print("Gerbang keluar tetap tertutup.")
            return

        transaksi = TransaksiParkir(
            id_qr,
            kendaraan,
            datetime.fromisoformat(data["waktu_masuk"])
        )

        transaksi.hitung_tagihan()
        transaksi.simpan_tagihan()
        transaksi.tampilkan_tagihan()

        print("\nPilih metode pembayaran:")
        print("1. QRIS")
        print("2. E-Money")
        pilihan = input("Pilihan: ").strip()

        if pilihan == "1":
            metode = PembayaranQRIS()
            nama_metode = "QRIS"
        elif pilihan == "2":
            metode = PembayaranEMoney()
            nama_metode = "E-Money"
        else:
            print("Pilihan tidak valid. Gerbang tetap tertutup.")
            return

        berhasil = metode.proses_pembayaran(transaksi.biaya)

        if not berhasil:
            print("Pembayaran belum berhasil.")
            print("Gerbang keluar tetap tertutup.")
            return

        with koneksi() as conn:
            conn.execute("""
                UPDATE transaksi
                SET status = 'Lunas',
                    metode_pembayaran = ?
                WHERE id = ? AND status = 'Berlangsung'
            """, (nama_metode, data["id"]))

        print("Pembayaran berhasil dalam mode simulasi.")
        print("Transaksi selesai. Gerbang keluar terbuka.")

    def tampilkan_riwayat(self):
        with koneksi() as conn:
            data = conn.execute("""
                SELECT t.id, p.nama, k.nomor_polisi,
                       t.waktu_masuk, t.waktu_keluar,
                       t.durasi_jam, t.biaya,
                       t.metode_pembayaran, t.status
                FROM transaksi t
                JOIN kendaraan k ON k.id_qr = t.id_qr
                JOIN pengguna p ON p.id = k.pengguna_id
                ORDER BY t.id DESC
            """).fetchall()

        print("\n=== RIWAYAT TRANSAKSI ===")

        if not data:
            print("Belum ada transaksi.")
            return

        for item in data:
            print(
                f'ID: {item["id"]} | {item["nama"]} | '
                f'{item["nomor_polisi"]} | '
                f'Status: {item["status"]} | '
                f'Biaya: Rp{item["biaya"]:,} | '
                f'Metode: {item["metode_pembayaran"] or "-"}'
            )
