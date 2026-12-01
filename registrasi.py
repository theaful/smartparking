
from uuid import uuid4
import sqlite3

from database import koneksi
from kendaraan import Kendaraan
from qr_utils import buat_qr


class Registrasi:
    def daftar_kendaraan_baru(self):
        print("\n=== REGISTRASI PENGGUNA ===")

        nama = input("Nama lengkap: ").strip()
        email = input("Email: ").strip().lower()
        nomor_polisi = input("Nomor polisi: ").strip().upper()
        jenis = input("Jenis kendaraan (Motor/Mobil): ").strip().title()

        if not all([nama, email, nomor_polisi]):
            print("Semua data wajib diisi.")
            return

        if "@" not in email or "." not in email:
            print("Format email tidak valid.")
            return

        if jenis not in ("Motor", "Mobil"):
            print("Jenis kendaraan harus Motor atau Mobil.")
            return

        id_qr = "SP-" + uuid4().hex[:8].upper()

        try:
            with koneksi() as conn:
                cursor = conn.execute(
                    "SELECT id FROM pengguna WHERE email = ?",
                    (email,)
                )
                pengguna = cursor.fetchone()

                if pengguna:
                    pengguna_id = pengguna["id"]
                else:
                    cursor = conn.execute(
                        "INSERT INTO pengguna (nama, email) VALUES (?, ?)",
                        (nama, email)
                    )
                    pengguna_id = cursor.lastrowid

                conn.execute("""
                    INSERT INTO kendaraan
                    (id_qr, pengguna_id, nomor_polisi, jenis)
                    VALUES (?, ?, ?, ?)
                """, (id_qr, pengguna_id, nomor_polisi, jenis))

            lokasi_qr = buat_qr(id_qr)

            kendaraan = Kendaraan(
                id_qr, nama, email, nomor_polisi, jenis
            )

            print("\nRegistrasi berhasil!")
            kendaraan.tampilkan_info()
            print("Gambar QR tersimpan di:", lokasi_qr)

        except sqlite3.IntegrityError:
            print(
                "Registrasi gagal. Email atau nomor polisi "
                "mungkin sudah terdaftar."
            )

    def cari_kendaraan(self, id_qr):
        with koneksi() as conn:
            data = conn.execute("""
                SELECT k.id_qr, p.nama, p.email,
                       k.nomor_polisi, k.jenis
                FROM kendaraan k
                JOIN pengguna p ON p.id = k.pengguna_id
                WHERE k.id_qr = ?
            """, (id_qr,)).fetchone()

        if data is None:
            return None

        return Kendaraan(
            data["id_qr"],
            data["nama"],
            data["email"],
            data["nomor_polisi"],
            data["jenis"]
        )

    def tampilkan_kendaraan(self):
        with koneksi() as conn:
            data = conn.execute("""
                SELECT p.nama, p.email, k.id_qr,
                       k.nomor_polisi, k.jenis
                FROM kendaraan k
                JOIN pengguna p ON p.id = k.pengguna_id
                ORDER BY p.nama
            """).fetchall()

        print("\n=== KENDARAAN TERDAFTAR ===")

        if not data:
            print("Belum ada kendaraan terdaftar.")
            return

        for item in data:
            print(
                f'{item["nama"]} | {item["nomor_polisi"]} | '
                f'{item["jenis"]} | QR: {item["id_qr"]}'
            )
