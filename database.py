
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "database"
DB_PATH = DATA_DIR / "smartpark.db"

DATA_DIR.mkdir(exist_ok=True)


def koneksi():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def inisialisasi_database():
    with koneksi() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS pengguna (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS kendaraan (
            id_qr TEXT PRIMARY KEY,
            pengguna_id INTEGER NOT NULL,
            nomor_polisi TEXT NOT NULL UNIQUE,
            jenis TEXT NOT NULL CHECK(jenis IN ('Motor', 'Mobil')),
            FOREIGN KEY (pengguna_id) REFERENCES pengguna(id)
        );

        CREATE TABLE IF NOT EXISTS transaksi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_qr TEXT NOT NULL,
            waktu_masuk TEXT NOT NULL,
            waktu_keluar TEXT,
            durasi_jam INTEGER DEFAULT 0,
            biaya INTEGER DEFAULT 0,
            metode_pembayaran TEXT,
            status TEXT NOT NULL DEFAULT 'Berlangsung',
            FOREIGN KEY (id_qr) REFERENCES kendaraan(id_qr)
        );
        """)
