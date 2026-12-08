"""Bagian yang dipakai bersama oleh aplikasi admin dan aplikasi pelanggan.

Berisi pabrik aplikasi Flask (keamanan, filter templat, penanganan galat),
pembatas laju permintaan, dan pengiriman gambar QR.
"""
import hmac
import logging
import secrets
import time
from datetime import datetime, timedelta
from pathlib import Path

from flask import (Flask, abort, render_template, request, send_from_directory,
                   session, url_for)
from jinja2 import ChoiceLoader, FileSystemLoader

import config
import layanan
from qr_utils import buat_qr, lokasi_qr

BASE_DIR = Path(__file__).resolve().parent

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

PESAN_GALAT = {
    400: "Permintaan tidak valid atau sesi sudah kedaluwarsa. Muat ulang halaman lalu coba lagi.",
    403: "Aksi ini tidak diizinkan.",
    404: "Halaman tidak ditemukan.",
    405: "Metode tidak diizinkan.",
    413: "Data yang dikirim terlalu besar.",
    500: "Terjadi kesalahan pada server. Coba lagi nanti.",
}


class PembatasLaju:
    """Batasi kejadian per kunci (mis. IP) dalam jendela waktu; disimpan di memori proses."""

    def __init__(self, maks, detik):
        self.maks, self.detik, self._data = maks, detik, {}

    def penuh(self, kunci):
        sekarang = time.time()
        baru = [t for t in self._data.get(kunci, ()) if sekarang - t < self.detik]
        if baru:
            self._data[kunci] = baru
        else:
            self._data.pop(kunci, None)  # jangan biarkan kunci lama menumpuk di memori
        return len(baru) >= self.maks

    def catat(self, kunci):
        self._data.setdefault(kunci, []).append(time.time())

    def reset(self, kunci=None):
        if kunci is None:
            self._data.clear()
        else:
            self._data.pop(kunci, None)


def kirim_qr(id_qr):
    """Kirim gambar QR; dibuat ulang bila berkasnya hilang dan kendaraannya terdaftar."""
    try:
        lokasi = lokasi_qr(id_qr)
    except ValueError:
        abort(404)
    if not lokasi.exists():
        if layanan.cari_kendaraan(id_qr) is None:
            abort(404)
        buat_qr(id_qr)
    return send_from_directory(lokasi.parent, lokasi.name)


def buat_aplikasi(nama_modul, *, portal, cookie, endpoint_beranda, script_cdn=False):
    """Bangun satu aplikasi Flask dengan pengaturan keamanan yang sama.

    portal: 'admin' atau 'pelanggan' (juga nama subfolder templates/)
    cookie: nama cookie sesi; harus berbeda agar sesi kedua aplikasi tidak saling bocor
            (cookie dibagi per host, bukan per port).
    """
    app = Flask(nama_modul, static_folder=str(BASE_DIR / "static"), template_folder=None)
    app.jinja_loader = ChoiceLoader([
        FileSystemLoader(str(BASE_DIR / "templates" / portal)),
        FileSystemLoader(str(BASE_DIR / "templates" / "umum")),
    ])
    app.config.update(
        SECRET_KEY=config.ambil_secret_key(),
        MAX_CONTENT_LENGTH=16 * 1024,
        SESSION_COOKIE_NAME=cookie,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.COOKIE_AMAN,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    )
    app.jinja_env.globals.update(portal=portal, url_pelanggan=config.URL_PELANGGAN)

    csp = ("default-src 'self'; script-src 'self'" + (" https://cdn.jsdelivr.net" if script_cdn else "") + "; "
           "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
           "font-src https://fonts.gstatic.com; img-src 'self' data: blob:; "
           "media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; "
           "form-action 'self'")

    @app.template_filter("rp")
    def format_rupiah(nilai):
        return "Rp " + format(int(nilai or 0), ",").replace(",", ".")

    @app.template_filter("tgl")
    def format_waktu(nilai):
        return datetime.fromisoformat(nilai).strftime("%d-%m-%Y %H:%M:%S") if nilai else "-"

    def token_csrf():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = token_csrf

    @app.before_request
    def periksa_csrf():
        if request.method == "POST":
            kirim = request.form.get("csrf_token", "").encode()
            asli = session.get("csrf", "").encode()
            if not asli or not hmac.compare_digest(kirim, asli):
                abort(400)

    @app.after_request
    def header_keamanan(resp):
        resp.headers["Content-Security-Policy"] = csp
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        if request.endpoint != "static":
            resp.headers["Cache-Control"] = "no-store"
        return resp

    log = logging.getLogger(f"smartpark.{portal}")

    def tangani_galat(e):
        kode = getattr(e, "code", 500)
        if kode == 500:
            log.exception("Kesalahan tak terduga")
        return render_template("error.html", kode=kode, beranda=url_for(endpoint_beranda),
                               pesan=PESAN_GALAT.get(kode, "Terjadi kesalahan.")), kode

    for kode in PESAN_GALAT:
        app.register_error_handler(kode, tangani_galat)
    return app, log
