
import cv2


def pindai_qr():
    kamera = cv2.VideoCapture(0)

    if not kamera.isOpened():
        print("Kamera tidak dapat dibuka.")
        return None

    detector = cv2.QRCodeDetector()
    hasil_qr = None

    print("Arahkan QR ke kamera.")
    print("Tekan tombol Q untuk membatalkan.")

    try:
        while True:
            berhasil, frame = kamera.read()

            if not berhasil:
                print("Gagal membaca kamera.")
                break

            data, titik, _ = detector.detectAndDecode(frame)

            if titik is not None:
                titik = titik.astype(int)
                cv2.polylines(
                    frame, titik, True, (0, 255, 0), 2
                )

            cv2.imshow("SmartPark QR Scanner", frame)

            if data:
                hasil_qr = data.strip()
                break

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        kamera.release()
        cv2.destroyAllWindows()

    return hasil_qr
