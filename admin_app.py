"""Aplikasi ADMIN SmartPark QR: ringkasan, data kendaraan, riwayat. Wajib login.

Jalankan:  python admin_app.py   (default http://127.0.0.1:5001)
Pendaftaran kendaraan dan gerbang ada di pelanggan_app.py.
"""
import hmac
from functools import wraps

from flask import (abort, flash, redirect, render_template, request, session, url_for)

import config
import layanan
from database import inisialisasi_database
from web_umum import PembatasLaju, buat_aplikasi, kirim_qr

app, log = buat_aplikasi(__name__, portal="admin", cookie="smartpark_admin",
                         endpoint_beranda="index")
PASSWORD_ADMIN = config.ambil_password_admin()
inisialisasi_database()

pembatas_login = PembatasLaju(maks=5, detik=300)  # hanya login yang gagal dihitung


def wajib_admin(fungsi):
    @wraps(fungsi)
    def bungkus(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return fungsi(*args, **kwargs)
    return bungkus


def _tujuan_aman(url):
    return url if url and url.startswith("/") and not url.startswith("//") else None


@app.route("/login", methods=["GET", "POST"])
def login():
    tujuan = _tujuan_aman(request.args.get("next"))
    if request.method == "POST":
        ip = request.remote_addr
        if pembatas_login.penuh(ip):
            flash("Terlalu banyak percobaan. Coba lagi dalam 5 menit.", "error")
        elif hmac.compare_digest(request.form.get("password", "").encode(),
                                 PASSWORD_ADMIN.encode()):
            pembatas_login.reset(ip)
            session.clear()
            session["admin"] = True
            session.permanent = True
            log.info("Login admin dari %s", ip)
            return redirect(tujuan or url_for("index"))
        else:
            pembatas_login.catat(ip)
            log.warning("Login admin gagal dari %s", ip)
            flash("Password salah.", "error")
    return render_template("login.html", tujuan=tujuan)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@wajib_admin
def index():
    return render_template("index.html", **layanan.statistik())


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
    return render_template("kendaraan_detail.html", kendaraan=kendaraan)


@app.route("/qr/<id_qr>.png")
@wajib_admin
def gambar_qr(id_qr):
    return kirim_qr(id_qr)


@app.route("/riwayat")
@wajib_admin
def riwayat():
    return render_template("riwayat.html", data=layanan.riwayat_transaksi())


if __name__ == "__main__":
    import os
    app.run(host=config.HOST_ADMIN, port=config.PORT_ADMIN,
            debug=os.environ.get("FLASK_DEBUG") == "1")
