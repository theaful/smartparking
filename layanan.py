"""Logika bisnis SmartPark QR (tanpa input/print, mudah diuji)."""
import math
import re
import sqlite3
from datetime import datetime, timedelta
from uuid import uuid4

from config import JENIS_KENDARAAN, TARIF_PER_JAM
from database import koneksi
from models import Kendaraan
from pembayaran import METODE
from qr_utils import buat_qr, id_qr_valid


class KesalahanLayanan(Exception):
    """Pesan di dalamnya aman ditampilkan langsung ke pengguna."""


_POLA_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_POLA_PLAT = re.compile(r"([A-Z]{1,2})(\d{1,4})([A-Z]{0,3})")


def _rapikan(teks):
    return " ".join((teks or "").split())


def _format_plat(teks):
    cocok = _POLA_PLAT.fullmatch(_rapikan(teks).upper().replace(" ", ""))
    if not cocok:
        raise KesalahanLayanan("Format nomor polisi tidak valid (contoh: BH 1234 AB).")
    return " ".join(bagian for bagian in cocok.groups() if bagian)


# ---------- Kendaraan ----------
def _ambil_kendaraan(conn, id_qr):
    """Cari kendaraan memakai koneksi yang sudah terbuka (tanpa koneksi baru)."""
    if not id_qr_valid(id_qr):
        return None
    d = conn.execute("""
        SELECT k.id_qr, p.nama, p.email, k.nomor_polisi, k.jenis
        FROM kendaraan k JOIN pengguna p ON p.id = k.pengguna_id
        WHERE k.id_qr = ?
    """, (id_qr,)).fetchone()
    if d is None:
        return None
    return Kendaraan(d["id_qr"], d["nama"], d["email"], d["nomor_polisi"], d["jenis"])


def cari_kendaraan(id_qr):
    if not id_qr_valid(id_qr):
        return None
    with koneksi() as conn:
        return _ambil_kendaraan(conn, id_qr)


def _wajib_terdaftar(conn, id_qr):
    kendaraan = _ambil_kendaraan(conn, id_qr)
    if kendaraan is None:
        raise KesalahanLayanan("QR tidak terdaftar. Gerbang tetap tertutup.")
    return kendaraan


def daftarkan_kendaraan(nama, email, nomor_polisi, jenis):
    nama = _rapikan(nama)
    email = (email or "").strip().lower()
    jenis = (jenis or "").strip().title()

    if not (nama and email and _rapikan(nomor_polisi)):
        raise KesalahanLayanan("Semua data wajib diisi.")
    if len(nama) > 100 or len(email) > 254:
        raise KesalahanLayanan("Nama atau email terlalu panjang.")
    if not _POLA_EMAIL.fullmatch(email):
        raise KesalahanLayanan("Format email tidak valid.")
    if jenis not in JENIS_KENDARAAN:
        raise KesalahanLayanan("Jenis kendaraan harus Motor atau Mobil.")
    plat = _format_plat(nomor_polisi)

    id_qr = "SP-" + uuid4().hex[:8].upper()
    try:
        with koneksi() as conn:
            baris = conn.execute(
                "SELECT id FROM pengguna WHERE email = ?", (email,)).fetchone()
            pengguna_id = baris["id"] if baris else conn.execute(
                "INSERT INTO pengguna (nama, email) VALUES (?, ?)",
                (nama, email)).lastrowid
            conn.execute(
                "INSERT INTO kendaraan (id_qr, pengguna_id, nomor_polisi, jenis) "
                "VALUES (?, ?, ?, ?)", (id_qr, pengguna_id, plat, jenis))
    except sqlite3.IntegrityError:
        raise KesalahanLayanan("Registrasi gagal. Nomor polisi sudah terdaftar.")

    buat_qr(id_qr)
    return Kendaraan(id_qr, nama, email, plat, jenis)


# ---------- Parkir ----------
def hitung_biaya(jenis, waktu_masuk, waktu_keluar):
    detik = max(0, (waktu_keluar - waktu_masuk).total_seconds())
    durasi = max(1, math.ceil(detik / 3600))
    return durasi, durasi * TARIF_PER_JAM[jenis]


def catat_masuk(id_qr):
    waktu = datetime.now().replace(microsecond=0)
    try:
        with koneksi() as conn:
            kendaraan = _wajib_terdaftar(conn, id_qr)
            conn.execute(
                "INSERT INTO transaksi (id_qr, waktu_masuk, status) "
                "VALUES (?, ?, 'Berlangsung')", (id_qr, waktu.isoformat()))
    except sqlite3.IntegrityError:
        raise KesalahanLayanan("Kendaraan sudah tercatat di area parkir.")
    return kendaraan, waktu


def buat_tagihan(id_qr):
    """Hitung & simpan tagihan transaksi aktif; kembalikan id transaksinya."""
    with koneksi() as conn:
        kendaraan = _wajib_terdaftar(conn, id_qr)
        trx = conn.execute("""
            SELECT id, waktu_masuk FROM transaksi
            WHERE id_qr = ? AND status = 'Berlangsung'
        """, (id_qr,)).fetchone()
        if trx is None:
            raise KesalahanLayanan(
                "Tidak ditemukan transaksi parkir aktif. Gerbang keluar tetap tertutup.")
        keluar = datetime.now().replace(microsecond=0)
        durasi, biaya = hitung_biaya(
            kendaraan.jenis, datetime.fromisoformat(trx["waktu_masuk"]), keluar)
        conn.execute("""
            UPDATE transaksi SET waktu_keluar = ?, durasi_jam = ?, biaya = ?
            WHERE id = ?
        """, (keluar.isoformat(), durasi, biaya, trx["id"]))
    return trx["id"]


def ambil_transaksi(trx_id):
    with koneksi() as conn:
        return conn.execute("""
            SELECT t.*, k.nomor_polisi, k.jenis, p.nama
            FROM transaksi t
            JOIN kendaraan k ON k.id_qr = t.id_qr
            JOIN pengguna p ON p.id = k.pengguna_id
            WHERE t.id = ?
        """, (trx_id,)).fetchone()


def bayar(trx_id, metode, berhasil):
    if metode not in METODE:
        raise KesalahanLayanan("Pilih metode pembayaran.")
    if not berhasil:
        raise KesalahanLayanan("Pembayaran belum berhasil. Gerbang keluar tetap tertutup.")
    with koneksi() as conn:
        diubah = conn.execute("""
            UPDATE transaksi SET status = 'Lunas', metode_pembayaran = ?
            WHERE id = ? AND status = 'Berlangsung' AND waktu_keluar IS NOT NULL
        """, (metode, trx_id)).rowcount
    if diubah == 0:
        raise KesalahanLayanan("Transaksi tidak dapat dibayar atau sudah lunas.")


# ---------- Laporan ----------
def statistik():
    hari_ini = datetime.now().date()
    awal, akhir = hari_ini.isoformat(), (hari_ini + timedelta(days=1)).isoformat()
    with koneksi() as conn:
        terdaftar = conn.execute("SELECT COUNT(*) FROM kendaraan").fetchone()[0]
        pendapatan = conn.execute("""
            SELECT COALESCE(SUM(biaya), 0) FROM transaksi
            WHERE status = 'Lunas' AND waktu_keluar >= ? AND waktu_keluar < ?
        """, (awal, akhir)).fetchone()[0]
        parkir = conn.execute("""
            SELECT t.waktu_masuk, k.nomor_polisi, k.jenis, p.nama
            FROM transaksi t
            JOIN kendaraan k ON k.id_qr = t.id_qr
            JOIN pengguna p ON p.id = k.pengguna_id
            WHERE t.status = 'Berlangsung' ORDER BY t.id DESC
        """).fetchall()
    return {"terdaftar": terdaftar, "pendapatan": pendapatan, "parkir": parkir}


def semua_kendaraan():
    with koneksi() as conn:
        return conn.execute("""
            SELECT p.nama, p.email, k.id_qr, k.nomor_polisi, k.jenis
            FROM kendaraan k JOIN pengguna p ON p.id = k.pengguna_id
            ORDER BY p.nama
        """).fetchall()


def riwayat_transaksi(batas=200):
    with koneksi() as conn:
        return conn.execute("""
            SELECT t.id, p.nama, k.nomor_polisi, t.waktu_masuk, t.waktu_keluar,
                   t.durasi_jam, t.biaya, t.metode_pembayaran, t.status
            FROM transaksi t
            JOIN kendaraan k ON k.id_qr = t.id_qr
            JOIN pengguna p ON p.id = k.pengguna_id
            ORDER BY t.id DESC LIMIT ?
        """, (batas,)).fetchall()
