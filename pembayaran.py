from abc import ABC, abstractmethod


class MetodePembayaran(ABC):
    nama: str

    @abstractmethod
    def instruksi(self) -> str:
        """Teks petunjuk yang ditampilkan ke pengguna."""


class PembayaranQRIS(MetodePembayaran):
    nama = "QRIS"

    def instruksi(self):
        return "Pindai kode QRIS dengan aplikasi pembayaranmu."


class PembayaranEMoney(MetodePembayaran):
    nama = "E-Money"

    def instruksi(self):
        return "Tempelkan kartu E-Money ke mesin."


METODE = {m.nama: m for m in (PembayaranQRIS(), PembayaranEMoney())}
