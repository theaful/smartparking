"""Pengaturan terpusat SmartPark QR."""
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "database"
QR_DIR = BASE_DIR / "qr_kendaraan"
DB_PATH = DATA_DIR / "smartpark.db"

TARIF_PER_JAM = {"Motor": 3000, "Mobil": 5000}
JENIS_KENDARAAN = tuple(TARIF_PER_JAM)

# Pembayaran simulasi: matikan (SMARTPARK_SIMULASI=0) saat memakai gateway asli.
SIMULASI_PEMBAYARAN = os.environ.get("SMARTPARK_SIMULASI", "1") == "1"
# Aktifkan (SMARTPARK_HTTPS=1) bila situs dilayani lewat HTTPS.
COOKIE_AMAN = os.environ.get("SMARTPARK_HTTPS", "0") == "1"

DATA_DIR.mkdir(exist_ok=True)
QR_DIR.mkdir(exist_ok=True)


def ambil_secret_key():
    kunci = os.environ.get("SMARTPARK_SECRET_KEY")
    if kunci:
        return kunci
    berkas = DATA_DIR / ".secret_key"
    if not berkas.exists():
        berkas.write_text(secrets.token_hex(32))
        berkas.chmod(0o600)
    return berkas.read_text().strip()


def ambil_password_admin():
    password = os.environ.get("SMARTPARK_ADMIN_PASSWORD")
    if not password:
        password = secrets.token_urlsafe(9)
        print(f"[!] SMARTPARK_ADMIN_PASSWORD belum diatur. "
              f"Password admin sementara: {password}")
    return password
