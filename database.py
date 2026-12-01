import sqlite3
from contextlib import contextmanager

import config


@contextmanager
def koneksi():
    """Koneksi SQLite: commit bila sukses, rollback bila gagal, selalu ditutup."""
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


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
            durasi_jam INTEGER NOT NULL DEFAULT 0,
            biaya INTEGER NOT NULL DEFAULT 0 CHECK(biaya >= 0),
            metode_pembayaran TEXT,
            status TEXT NOT NULL DEFAULT 'Berlangsung'
                CHECK(status IN ('Berlangsung', 'Lunas')),
            FOREIGN KEY (id_qr) REFERENCES kendaraan(id_qr)
        );

        -- Satu kendaraan hanya boleh punya satu transaksi aktif
        -- (mencegah dobel masuk walau dua permintaan datang bersamaan).
        CREATE UNIQUE INDEX IF NOT EXISTS idx_transaksi_aktif
            ON transaksi(id_qr) WHERE status = 'Berlangsung';
        """)
