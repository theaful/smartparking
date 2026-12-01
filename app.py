import hmac
import logging
import os
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_from_directory, session, url_for)

import config
import layanan
from database import inisialisasi_database
from layanan import KesalahanLayanan
from pembayaran import METODE
from qr_utils import lokasi_qr

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("smartpark")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=config.ambil_secret_key(),
    MAX_CONTENT_LENGTH=16 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=config.COOKIE_AMAN,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)
PASSWORD_ADMIN = config.ambil_password_admin()
inisialisasi_database()

CSP = ("default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data: blob:; "
       "media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; "
       "form-action 'self'")


# ---------- Filter template ----------
@app.template_filter("rp")
def format_rupiah(nilai):
    return "Rp " + format(int(nilai or 0), ",").replace(",", ".")


@app.template_filter("tgl")
def format_waktu(nilai):
    return datetime.fromisoformat(nilai).strftime("%d-%m-%Y %H:%M:%S") if nilai else "-"


# ---------- Keamanan ----------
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
    resp.headers["Content-Security-Policy"] = CSP
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "same-origin"
    if request.endpoint != "static":
        resp.headers["Cache-Control"] = "no-store"
    return resp


def wajib_admin(fungsi):
    @wraps(fungsi)
    def bungkus(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return fungsi(*args, **kwargs)
    return bungkus


_gagal_login = defaultdict(list)


def _terlalu_banyak_gagal(ip):
    sekarang = time.time()
    _gagal_login[ip] = [t for t in _gagal_login[ip] if sekarang - t < 300]
    return len(_gagal_login[ip]) >= 5


def _tujuan_aman(url):
    return url if url and url.startswith("/") and not url.startswith("//") else None


@app.route("/login", methods=["GET", "POST"])
def login():
    tujuan = _tujuan_aman(request.args.get("next"))
    if request.method == "POST":
        ip = request.remote_addr
        if _terlalu_banyak_gagal(ip):
            flash("Terlalu banyak percobaan. Coba lagi dalam 5 menit.", "error")
        elif hmac.compare_digest(request.form.get("password", "").encode(),
                                 PASSWORD_ADMIN.encode()):
            session.clear()
            session["admin"] = True
            session.permanent = True
            log.info("Login admin dari %s", ip)
            return redirect(tujuan or url_for("index"))
        else:
            _gagal_login[ip].append(time.time())
            log.warning("Login admin gagal dari %s", ip)
            flash("Password salah.", "error")
    return render_template("login.html", tujuan=tujuan)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- Halaman admin ----------
@app.route("/")
@wajib_admin
def index():
    return render_template("index.html", **layanan.statistik())


@app.route("/registrasi", methods=["GET", "POST"])
@wajib_admin
def registrasi_kendaraan():
    form = {}
    if request.method == "POST":
        form = {k: request.form.get(k, "")
                for k in ("nama", "email", "nomor_polisi", "jenis")}
        try:
            kendaraan = layanan.daftarkan_kendaraan(**form)
        except KesalahanLayanan as e:
            flash(str(e), "error")
        else:
            log.info("Kendaraan terdaftar: %s", kendaraan.id_qr)
            return redirect(url_for("detail_kendaraan", id_qr=kendaraan.id_qr))
    return render_template("registrasi.html", form=form)


@app.route("/kendaraan")
@wajib_admin
def daftar_kendaraan():
    return render_template("kendaraan.html", data=layanan.semua_kendaraan())


@app.route("/kendaraan/<id_qr>")
@wajib_admin
def detail_kendaraan(id_qr):
    kendaraan = layanan.cari_kendaraan(id_qr)
    if kendaraan is None:
        abort(404)
    return render_template("registrasi_berhasil.html", kendaraan=kendaraan)


@app.route("/qr/<id_qr>.png")
@wajib_admin
def gambar_qr(id_qr):
    try:
        lokasi = lokasi_qr(id_qr)
    except ValueError:
        abort(404)
    if not lokasi.exists():
        abort(404)
    return send_from_directory(lokasi.parent, lokasi.name)


@app.route("/riwayat")
@wajib_admin
def riwayat():
    return render_template("riwayat.html", data=layanan.riwayat_transaksi())


# ---------- Gerbang ----------
@app.route("/masuk", methods=["GET", "POST"])
def masuk():
    if request.method == "POST":
        try:
            kendaraan, waktu = layanan.catat_masuk(request.form.get("id_qr", "").strip())
        except KesalahanLayanan as e:
            flash(str(e), "error")
        else:
            flash(f"QR valid. {kendaraan.nomor_polisi} masuk pukul "
                  f"{waktu.strftime('%H:%M:%S')}. Gerbang masuk terbuka.", "ok")
        return redirect(url_for("masuk"))
    return render_template("scan.html", judul="Gerbang masuk", tombol="Buka gerbang masuk",
                           petunjuk="Pindai atau ketik ID QR kendaraan untuk membuka gerbang.")


@app.route("/keluar", methods=["GET", "POST"])
def keluar():
    if request.method == "POST":
        try:
            trx_id = layanan.buat_tagihan(request.form.get("id_qr", "").strip())
        except KesalahanLayanan as e:
            flash(str(e), "error")
            return redirect(url_for("keluar"))
        session["trx_bayar"] = trx_id  # hanya sesi ini yang boleh membuka tagihannya
        return redirect(url_for("bayar", trx_id=trx_id))
    return render_template("scan.html", judul="Gerbang keluar", tombol="Lihat tagihan",
                           petunjuk="Pindai atau ketik ID QR kendaraan untuk melihat tagihan parkir.")


@app.route("/bayar/<int:trx_id>", methods=["GET", "POST"])
def bayar(trx_id):
    if session.get("trx_bayar") != trx_id and not session.get("admin"):
        abort(404)
    trx = layanan.ambil_transaksi(trx_id)
    if trx is None:
        abort(404)

    if request.method == "POST":
        if not config.SIMULASI_PEMBAYARAN:
            abort(403)
        try:
            layanan.bayar(trx_id, request.form.get("metode", ""),
                          request.form.get("hasil") == "berhasil")
        except KesalahanLayanan as e:
            flash(str(e), "error")
        else:
            log.info("Transaksi %s lunas", trx_id)
            flash("Pembayaran berhasil (mode simulasi). Gerbang keluar terbuka.", "ok")
        return redirect(url_for("bayar", trx_id=trx_id))

    return render_template("bayar.html", trx=trx, metode=METODE,
                           simulasi=config.SIMULASI_PEMBAYARAN)


# ---------- Galat ----------
PESAN_GALAT = {
    400: "Permintaan tidak valid atau sesi sudah kedaluwarsa. Muat ulang halaman lalu coba lagi.",
    403: "Aksi ini tidak diizinkan.",
    404: "Halaman tidak ditemukan.",
    405: "Metode tidak diizinkan.",
    413: "Data yang dikirim terlalu besar.",
    500: "Terjadi kesalahan pada server. Coba lagi nanti.",
}


def tangani_galat(e):
    kode = getattr(e, "code", 500)
    if kode == 500:
        log.exception("Kesalahan tak terduga")
    return render_template("error.html", kode=kode, pesan=PESAN_GALAT.get(kode, "Terjadi kesalahan.")), kode


for _kode in PESAN_GALAT:
    app.register_error_handler(_kode, tangani_galat)


if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=os.environ.get("FLASK_DEBUG") == "1")
