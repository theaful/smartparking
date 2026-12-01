
from datetime import datetime
import math

from database import koneksi


class TransaksiParkir:
    TARIF_PER_JAM = {
        "Motor": 3000,
        "Mobil": 5000
    }

    def __init__(self, id_qr, kendaraan, waktu_masuk=None):
        self.id_qr = id_qr
        self.kendaraan = kendaraan
        self.waktu_masuk = waktu_masuk or datetime.now()
        self.waktu_keluar = None
        self.durasi_jam = 0
        self.biaya = 0

    def simpan_masuk(self):
        with koneksi() as conn:
            conn.execute("""
                INSERT INTO transaksi
                (id_qr, waktu_masuk, status)
                VALUES (?, ?, 'Berlangsung')
            """, (
                self.id_qr,
                self.waktu_masuk.isoformat(timespec="seconds")
            ))

    def hitung_tagihan(self):
        self.waktu_keluar = datetime.now()
        detik = (
            self.waktu_keluar - self.waktu_masuk
        ).total_seconds()

        self.durasi_jam = max(1, math.ceil(detik / 3600))
        tarif = self.TARIF_PER_JAM[self.kendaraan.jenis]
        self.biaya = self.durasi_jam * tarif

        return self.biaya

    def simpan_tagihan(self):
        with koneksi() as conn:
            conn.execute("""
                UPDATE transaksi
                SET waktu_keluar = ?,
                    durasi_jam = ?,
                    biaya = ?
                WHERE id_qr = ?
                  AND status = 'Berlangsung'
            """, (
                self.waktu_keluar.isoformat(timespec="seconds"),
                self.durasi_jam,
                self.biaya,
                self.id_qr
            ))

    def tampilkan_tagihan(self):
        print("\n=== TAGIHAN PARKIR ===")
        print("Nomor Polisi:", self.kendaraan.nomor_polisi)
        print("Waktu Masuk :", self.waktu_masuk.strftime(
            "%d-%m-%Y %H:%M:%S"
        ))

        if self.waktu_keluar:
            print("Waktu Keluar:", self.waktu_keluar.strftime(
                "%d-%m-%Y %H:%M:%S"
            ))

        print("Durasi      :", self.durasi_jam, "jam")
        print("Total       : Rp", format(self.biaya, ","))
