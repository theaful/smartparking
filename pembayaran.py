
from abc import ABC, abstractmethod


class MetodePembayaran(ABC):
    @abstractmethod
    def proses_pembayaran(self, jumlah):
        pass


class PembayaranQRIS(MetodePembayaran):
    def proses_pembayaran(self, jumlah):
        print("\n=== SIMULASI QRIS ===")
        print("Tagihan: Rp", format(jumlah, ","))
        print("QR pembayaran simulasi ditampilkan.")

        konfirmasi = input(
            "Simulasikan pembayaran berhasil? (y/n): "
        ).strip().lower()

        return konfirmasi == "y"


class PembayaranEMoney(MetodePembayaran):
    def proses_pembayaran(self, jumlah):
        print("\n=== SIMULASI E-MONEY ===")
        print("Tagihan: Rp", format(jumlah, ","))
        print("Simulasi kartu ditempelkan ke mesin.")

        konfirmasi = input(
            "Simulasikan transaksi berhasil? (y/n): "
        ).strip().lower()

        return konfirmasi == "y"
