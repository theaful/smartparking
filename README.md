# SmartPark QR — dua aplikasi Flask

| Aplikasi | Berkas | Alamat bawaan | Isi |
|---|---|---|---|
| Pelanggan | `pelanggan_app.py` | http://127.0.0.1:5000 | registrasi kendaraan, kartu QR, gerbang masuk/keluar, pembayaran (tanpa login) |
| Admin | `admin_app.py` | http://127.0.0.1:5001 | ringkasan, data kendaraan, riwayat (wajib login) |

Keduanya memakai database SQLite yang sama (`database/smartpark.db`, mode WAL) dan modul inti yang sama
(`layanan.py`, `database.py`, `pembayaran.py`, `qr_utils.py`, `models.py`, `config.py`, `web_umum.py`).

## Menjalankan (dua terminal)
    python -m pip install -r requirements.txt
    # Terminal 1
    python pelanggan_app.py
    # Terminal 2 (PowerShell: $env:SMARTPARK_ADMIN_PASSWORD="passwordmu")
    export SMARTPARK_ADMIN_PASSWORD=passwordmu
    python admin_app.py

Pengujian: `python -m unittest discover -s tests -t . -v`

## Pengaturan (variabel lingkungan)
SMARTPARK_ADMIN_PASSWORD, SMARTPARK_SECRET_KEY, SMARTPARK_SIMULASI, SMARTPARK_HTTPS,
SMARTPARK_HOST_ADMIN / _PORT_ADMIN, SMARTPARK_HOST_PELANGGAN / _PORT_PELANGGAN, SMARTPARK_URL_PELANGGAN
(alamat portal pelanggan yang ditautkan dari menu admin).
