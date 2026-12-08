import re

import config

_POLA_ID_QR = re.compile(r"SP-[0-9A-F]{8}")


def id_qr_valid(id_qr):
    return bool(id_qr) and _POLA_ID_QR.fullmatch(id_qr) is not None


def lokasi_qr(id_qr):
    # Validasi ketat sekaligus mencegah path traversal pada nama berkas.
    if not id_qr_valid(id_qr):
        raise ValueError("ID QR tidak valid")
    return config.QR_DIR / f"{id_qr}.png"


def buat_qr(id_qr):
    import qrcode  # impor malas: aplikasi dan uji tetap bisa dimuat tanpa library gambar

    lokasi = lokasi_qr(id_qr)
    qrcode.make(id_qr).save(lokasi)
    return lokasi
