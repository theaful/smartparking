const tombol = document.getElementById('btn-kamera');
const area = document.getElementById('reader');
const isian = document.getElementById('id_qr');
const form = document.getElementById('form-qr');
let scanner = null;

function tutup() {
  area.hidden = true;
  scanner = null;
  tombol.textContent = 'Pindai dengan kamera';
}

tombol.addEventListener('click', async () => {
  if (scanner) { await scanner.stop().catch(() => {}); tutup(); return; }
  area.hidden = false;
  tombol.textContent = 'Tutup kamera';
  scanner = new Html5Qrcode('reader');
  try {
    await scanner.start({ facingMode: 'environment' }, { fps: 10, qrbox: 240 },
      async (teks) => {
        isian.value = teks.trim();
        await scanner.stop().catch(() => {});
        form.submit();
      });
  } catch (e) {
    tutup();
    alert('Kamera tidak dapat dibuka. Ketik ID QR secara manual.');
  }
});
