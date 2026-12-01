# SmartPark QR

Sistem parkir otomatis berbasis QR dengan antarmuka web (Flask) dan database SQLite.
Kendaraan didaftarkan sekali dan mendapat kode QR. QR itu dipindai di gerbang masuk dan
keluar, lalu tagihan dihitung otomatis berdasarkan durasi parkir.

## Fitur

- Registrasi pengguna dan kendaraan, lengkap dengan pembuatan QR yang bisa diunduh.
- Gerbang masuk dan keluar: ketik ID QR atau pindai dengan kamera browser.
- Tarif per jam (dibulatkan ke atas, minimal 1 jam): Motor Rp3.000, Mobil Rp5.000.
- Pembayaran QRIS dan E-Money (mode simulasi).
- Dashboard admin: kendaraan yang sedang parkir, jumlah kendaraan terdaftar, pendapatan hari ini.
- Daftar kendaraan dan riwayat transaksi.

## Struktur proyek

```
smartpark/
├── app.py            # rute Flask, login admin, CSRF, header keamanan
├── layanan.py        # logika bisnis (registrasi, masuk, tagihan, pembayaran, laporan)
├── config.py         # tarif, path, dan pengaturan lewat environment variable
├── database.py       # koneksi SQLite dan skema tabel
├── models.py         # dataclass Kendaraan
├── pembayaran.py     # metode pembayaran (QRIS, E-Money)
├── qr_utils.py       # pembuatan dan validasi ID QR
├── templates/        # halaman HTML (Jinja2)
├── static/           # style.css dan scan.js (pemindai kamera)
├── database/         # smartpark.db dibuat otomatis saat pertama dijalankan
└── qr_kendaraan/     # gambar QR dibuat otomatis saat registrasi
```

## Persiapan

Kebutuhan: Python 3.9 atau lebih baru.

```
pip install -r requirements.txt
```

## Menjalankan

**Windows PowerShell**
```
$env:SMARTPARK_ADMIN_PASSWORD="passwordmu"
python app.py
```

**Windows CMD**
```
set SMARTPARK_ADMIN_PASSWORD=passwordmu
python app.py
```

**Linux / Mac**
```
export SMARTPARK_ADMIN_PASSWORD=passwordmu
python app.py
```

Lalu buka http://127.0.0.1:5000.

Kalau `SMARTPARK_ADMIN_PASSWORD` tidak diatur, aplikasi membuat password sementara dan
mencetaknya di terminal. Password itu berubah setiap aplikasi dijalankan ulang.

## Pengaturan (environment variable)

| Variabel | Fungsi | Default |
|---|---|---|
| `SMARTPARK_ADMIN_PASSWORD` | Password login admin | acak, dicetak di terminal |
| `SMARTPARK_SECRET_KEY` | Kunci penanda sesi | dibuat otomatis di `database/.secret_key` |
| `SMARTPARK_SIMULASI` | `1` = pembayaran simulasi, `0` = nonaktif | `1` |
| `SMARTPARK_HTTPS` | `1` bila situs dilayani lewat HTTPS (cookie Secure) | `0` |
| `FLASK_DEBUG` | `1` untuk mode debug (hanya saat pengembangan) | `0` |

Tarif diubah di `config.py` pada `TARIF_PER_JAM`.

## Cara pakai

1. **Masuk admin**, buka "Masuk admin", lalu isi password.
2. **Registrasi**, isi nama, email, nomor polisi, dan jenis kendaraan. Unduh QR yang muncul.
3. **Gerbang masuk**, ketik ID QR (contoh `SP-1A2B3C4D`) atau klik "Pindai dengan kamera".
4. **Gerbang keluar**, pindai QR yang sama untuk melihat tagihan, pilih metode pembayaran, lalu konfirmasi.
5. **Beranda, Kendaraan, dan Riwayat** (khusus admin) menampilkan data dan laporan.

Gerbang masuk dan keluar tidak memakai login karena dianggap mesin kiosk. Halaman lain khusus admin.

## Keamanan

- Login admin dengan pembatasan 5 percobaan gagal per 5 menit.
- Token CSRF pada semua form POST; cookie sesi HttpOnly dan SameSite.
- Halaman tagihan hanya bisa dibuka oleh sesi yang memprosesnya di gerbang keluar.
- ID QR divalidasi dengan pola `SP-XXXXXXXX` (mencegah path traversal).
- Query SQL berparameter, template ter-escape otomatis, dan header keamanan (CSP, `X-Frame-Options`, dll.).
- Satu kendaraan hanya bisa punya satu transaksi aktif (dijaga unique index di database).

## Catatan untuk produksi

- Tombol "Simulasikan berhasil" hanya untuk pengembangan. Atur `SMARTPARK_SIMULASI=0` dan
  hubungkan ke gateway pembayaran yang memverifikasi status dari servernya.
- Jangan pakai `app.run`. Gunakan server produksi (gunicorn atau waitress) di belakang HTTPS,
  dan atur `SMARTPARK_HTTPS=1`.
- Library kamera dimuat dari CDN jsdelivr. Untuk keamanan penuh, unduh `html5-qrcode.min.js`
  ke `static/` dan ubah tag `<script>` di `templates/scan.html`.
- Cadangkan folder `database/` secara berkala.

## Masalah umum

- **Kamera tidak terbuka:** kamera hanya bisa dipakai di `localhost` atau HTTPS, dan butuh izin browser.
  Kalau gagal, ketik ID QR secara manual.
- **Muncul galat 400:** sesi sudah kedaluwarsa. Muat ulang halaman lalu ulangi.
- **`ModuleNotFoundError: qrcode`:** jalankan `pip install -r requirements.txt`.
