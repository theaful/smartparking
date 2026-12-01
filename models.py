from dataclasses import dataclass


@dataclass(frozen=True)
class Kendaraan:
    id_qr: str
    nama_pengguna: str
    email: str
    nomor_polisi: str
    jenis: str
