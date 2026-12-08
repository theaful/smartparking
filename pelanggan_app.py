"""Aplikasi PELANGGAN SmartPark QR: registrasi kendaraan, gerbang masuk/keluar, pembayaran.

Tanpa login admin. Jalankan:  python pelanggan_app.py   (default http://127.0.0.1:5000)
Data kendaraan, riwayat, dan ringkasan ada di admin_app.py (database yang sama).
"""
from flask import (abort, flash, redirect, render_template, request, session, url_for)

import config
import layanan
from database import inisialisasi_database
from layanan import KesalahanLayanan
from pembayaran import METODE
from web_umum import PembatasLaju, buat_aplikasi, kirim_qr

app, log = buat_aplikasi(__name__, portal="pelanggan", cookie="smartpark_pelanggan",
                         endpoint_beranda="beranda", script_cdn=True)
inisialisasi_database()

# Registrasi bersifat publik: batasi per IP agar tidak dipakai membanjiri database.
pembatas_registrasi = PembatasLaju(maks=10, detik=3600)
# Gerbang tanpa login: batasi tebakan ID QR (hanya percobaan yang gagal dihitung).
pembatas_gerbang = PembatasLaju(maks=20, detik=300)

MAKS_KARTU_SESI = 20


@app.route("/")
def beranda():
    return render_template("beranda.html")


# ---------- Registrasi ----------
@app.route("/registrasi", methods=["GET", "POST"])
def registrasi_kendaraan():
    form = {}
    if request.method == "POST":
        ip = request.remote_addr
        if pembatas_registrasi.penuh(ip):
            flash("Terlalu banyak pendaftaran dari perangkat ini. Coba lagi dalam 1 jam.", "error")
            return render_template("registrasi.html", form=request.form), 429
        pembatas_registrasi.catat(ip)
        form = {k: request.form.get(k, "")
                for k in ("nama", "email", "nomor_polisi", "jenis")}
        try:
            kendaraan = layanan.daftarkan_kendaraan(**form)
        except KesalahanLayanan as e:
            flash(str(e), "error")
        else:
            log.info("Kendaraan terdaftar: %s", kendaraan.id_qr)
            # Hanya sesi pendaftar yang boleh membuka kartu dan gambar QR-nya.
            session["kartu"] = (session.get("kartu", []) + [kendaraan.id_qr])[-MAKS_KARTU_SESI:]
            return redirect(url_for("kartu_qr", id_qr=kendaraan.id_qr))
    return render_template("registrasi.html", form=form)


def _wajib_milik_sesi(id_qr):
    if id_qr not in session.get("kartu", ()):
        abort(404)


@app.route("/kartu/<id_qr>")
def kartu_qr(id_qr):
    _wajib_milik_sesi(id_qr)
    kendaraan = layanan.cari_kendaraan(id_qr)
    if kendaraan is None:
        abort(404)
    return render_template("kartu.html", kendaraan=kendaraan)


@app.route("/qr/<id_qr>.png")
def gambar_qr(id_qr):
    _wajib_milik_sesi(id_qr)
    return kirim_qr(id_qr)


# ---------- Gerbang ----------
def _gerbang_diblokir():
    if pembatas_gerbang.penuh(request.remote_addr):
        flash("Terlalu banyak percobaan gagal. Coba lagi dalam 5 menit.", "error")
        return True
    return False


@app.route("/masuk", methods=["GET", "POST"])
def masuk():
    if request.method == "POST":
        if _gerbang_diblokir():
            return redirect(url_for("masuk"))
        try:
            kendaraan, waktu = layanan.catat_masuk(request.form.get("id_qr", "").strip())
        except KesalahanLayanan as e:
            pembatas_gerbang.catat(request.remote_addr)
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
        if _gerbang_diblokir():
            return redirect(url_for("keluar"))
        try:
            trx_id = layanan.buat_tagihan(request.form.get("id_qr", "").strip())
        except KesalahanLayanan as e:
            pembatas_gerbang.catat(request.remote_addr)
            flash(str(e), "error")
            return redirect(url_for("keluar"))
        session["trx_bayar"] = trx_id  # hanya sesi ini yang boleh membuka tagihannya
        return redirect(url_for("bayar", trx_id=trx_id))
    return render_template("scan.html", judul="Gerbang keluar", tombol="Lihat tagihan",
                           petunjuk="Pindai atau ketik ID QR kendaraan untuk melihat tagihan parkir.")


@app.route("/bayar/<int:trx_id>", methods=["GET", "POST"])
def bayar(trx_id):
    if session.get("trx_bayar") != trx_id:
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


if __name__ == "__main__":
    import os
    app.run(host=config.HOST_PELANGGAN, port=config.PORT_PELANGGAN,
            debug=os.environ.get("FLASK_DEBUG") == "1")
