# Build Guide: Python Website Status & Error Checker CLI (`scanner.py`)

## Tujuan Project
Membuat aplikasi terminal (CLI) berbasis Python dengan tampilan visual bergaya *cybersecurity/hacker* untuk mengecek status ketersediaan (*up/down*), *HTTP status code*, alamat IP server, dan *latency* (ping) suatu website.

## Persyaratan Teknis & Environment
1. **Bahasa:** Python 3.x (hanya gunakan *standard library* bawaan Python: `os`, `sys`, `time`, `socket`, `urllib.request`, `urllib.error`, `urllib.parse`, `datetime` — tanpa perlu `pip install`).
2. **Kompatibilitas OS:** Windows 11 (aktifkan dukungan warna ANSI dengan `os.system("")` agar warna terminal tampil akurat).
3. **Target File Output:** `scanner.py`

---

## Spesifikasi Tampilan & Fitur Wajib

### 1. Header & Branding Kustom
Pada bagian paling atas tampilan terminal (setiap kali program dimulai atau layar dibersihkan), tampilkan **ASCII Art Banner** yang mencantumkan identitas pembuat secara jelas dan menonjol:
- **Teks Identitas Wajib:** `Jordi Si Kasep Soleh`
- Gunakan kombinasi warna ANSI (`\033[92m` Hijau Terang, `\033[96m` Cyan, `\033[1m` Bold) dan garis pembatas (`===` atau `---`) agar terlihat rapi dan estetik saat di-screenshot.

Contoh tata letak header di terminal:
```text
=================================================================
       _  ___  ____  ____  ___ 
      | |/ _ \|  _ \|  _ \|_ _|
   _  | | | | | |_) | | | || | 
  | |_| | |_| |  _ <| |_| || | 
   \___/ \___/|_| \_\____/|___|

   >> OPERATOR : Jordi Si Kasep Soleh
   >> MODULE   : WEBSITE STATUS & ERROR DIAGNOSTIC CLI
=================================================================
```

### 2. Alur Eksekusi Program
1. **Input Target:** Minta user memasukkan URL atau domain target (otomatis tambahkan prefix `https://` jika user hanya mengetik nama domain, misalnya `nexusrme.web.id`).
2. **Animasi Pemindaian:** Tampilkan efek *loading/scanning* singkat di baris yang sama (`\r`) sebelum menampilkan hasil agar terasa interaktif.
3. **DNS & IP Lookup:** Ambil alamat IP server menggunakan `socket.gethostbyname()`. Jika domain tidak valid/gagal *resolve*, tampilkan pesan error merah (`DNS ERROR`).
4. **HTTP Request Check:**
   - Kirim request menggunakan `urllib.request.Request` dengan header `User-Agent` standar browser agar tidak diblokir firewall dasar, serta `timeout=10`.
   - Hitung selisih waktu sebelum dan sesudah request dalam milidetik (`ms`) sebagai **Latency / Ping**.
5. **Tampilan Hasil (Output Card):**
   - **Jika UP / Normal (HTTP 200):** Tampilkan kotak hasil berwarna **Hijau** berisi:
     - Status: `ONLINE / UP (HTTP <code> <reason>)`
     - IP Address Server
     - Latency (`ms`)
     - Info Web Server (dari header `Server`)
     - Timestamp pengecekan (`YYYY-MM-DD HH:MM:SS WIB`)
     - Footer kredit: `Scanned by Jordi Si Kasep Soleh`
   - **Jika Error HTTP (403, 404, 500, 502, 503, dll):** Tangkap `urllib.error.HTTPError`, tampilkan kotak berwarna **Merah** dengan kode error dan keterangannya.
   - **Jika Down / Timeout / Unreachable:** Tangkap `urllib.error.URLError` atau `socket.timeout`, tampilkan kotak berwarna **Merah** dengan keterangan bahwa server tidak merespons atau sedang down.
6. **Looping Sesi:** Setelah hasil muncul, tanyakan apakah user ingin mengecek website lain (`y/n`). Jika `y`, bersihkan layar (`cls`) dan ulangi proses; jika `n`, tampilkan pesan penutup dari `Jordi Si Kasep Soleh` dan keluar.

---

## Instruksi untuk Antigravity
1. Buatkan file `scanner.py` di direktori kerja saat ini sesuai seluruh spesifikasi di atas.
2. Pastikan kode bersih, bebas bug sintaks, dan langsung siap dijalankan melalui Windows Terminal atau CMD dengan perintah `python scanner.py`.
3. Pastikan tulisan **"Jordi Si Kasep Soleh"** tampil dengan jelas dan keren di bagian banner utama maupun di bagian hasil/footer terminal.
