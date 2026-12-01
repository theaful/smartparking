
from database import inisialisasi_database
from sistem_parkir import SistemParkir


def main():
    inisialisasi_database()
    sistem = SistemParkir()

    while True:
        print("\n================================")
        print("          SMARTPARK QR")
        print("     PARKIR OTOMATIS")
        print("================================")
        print("1. Registrasi pengguna/kendaraan")
        print("2. Mesin QR masuk")
        print("3. Mesin QR keluar dan pembayaran")
        print("4. Lihat kendaraan terdaftar")
        print("5. Lihat riwayat transaksi")
        print("6. Keluar")
        print("================================")

        pilihan = input("Pilih menu: ").strip()

        if pilihan == "1":
            sistem.registrasi.daftar_kendaraan_baru()
        elif pilihan == "2":
            sistem.mesin_masuk()
        elif pilihan == "3":
            sistem.mesin_keluar()
        elif pilihan == "4":
            sistem.registrasi.tampilkan_kendaraan()
        elif pilihan == "5":
            sistem.tampilkan_riwayat()
        elif pilihan == "6":
            print("Sistem SmartPark QR ditutup.")
            break
        else:
            print("Pilihan tidak valid.")


if __name__ == "__main__":
    main()
