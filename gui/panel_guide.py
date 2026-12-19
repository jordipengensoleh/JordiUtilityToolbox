"""
[?] Bilingual User Guide & Manual Panel (EN / ID)
for JORDI All-in-One Diagnostic & Utility Toolbox.
Creator: Jordi Si Kasep Soleh
"""

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from gui.i18n import tr
from gui.theme import NeonCard, make_page_header

GUIDE_ITEMS = [
    {
        "key": "1",
        "cat": "net",
        "compat": "Win + Termux",
        "en_title": "[01] Website Status & Error Diagnostic",
        "id_title": "[01] Cek Status & Error Website",
        "en_desc": "Check whether a website is UP or DOWN with DNS IP lookup, HTTP status codes (200/403/404/500/503), latency, and SSL checks.",
        "id_desc": "Cek apakah website sedang online (UP) atau bermasalah (DOWN), lengkap dengan IP DNS, kode HTTP, latency, dan deteksi error SSL.",
    },
    {
        "key": "2",
        "cat": "net",
        "compat": "Win + Termux",
        "en_title": "[02] Website Stability & Multi-Ping Analyzer",
        "id_title": "[02] Multi-Ping & Analisis Stabilitas",
        "en_desc": "Run repeated DNS, ICMP, TCP, and HTTP probes to measure packet loss, P95 latency, jitter, spikes, and a 0-100 stability score.",
        "id_desc": "Uji kestabilan koneksi berkali-kali untuk menghitung Packet Loss, latency P95, Jitter, lonjakan lag, dan skor stabilitas 0-100.",
    },
    {
        "key": "3",
        "cat": "net",
        "compat": "Win + Termux",
        "en_title": "[03] Internet Speed Test",
        "id_title": "[03] Tes Kecepatan Internet (Speed Test)",
        "en_desc": "Measure Ping, Jitter, Download Mbps, and Upload Mbps via Cloudflare Edge with automatic report logging.",
        "id_desc": "Ukur Ping, Jitter, Download Mbps, dan Upload Mbps lewat server Cloudflare Edge tanpa iklan dengan pencatatan laporan otomatis.",
    },
    {
        "key": "4",
        "cat": "net",
        "compat": "Win Full / Termux +API",
        "en_title": "[04] System Monitor (CPU / RAM / Disk / Temp)",
        "id_title": "[04] Monitor Sistem (CPU / RAM / Disk / Suhu)",
        "en_desc": "Monitor CPU, RAM, Disk, and thermal status in real time. On Android Termux, install Termux:API and 'pkg install termux-api' for battery temperature.",
        "id_desc": "Pantau penggunaan CPU, RAM, Disk, dan suhu secara langsung. Di Termux, install aplikasi Termux:API dan 'pkg install termux-api' agar suhu terbaca.",
    },
    {
        "key": "10",
        "cat": "net",
        "compat": "Win Full / Termux Partial",
        "en_title": "[10] Network Recon Hub (4-in-1)",
        "id_title": "[10] Network Recon Hub (4-in-1)",
        "en_desc": "Scan LAN/Wi-Fi devices (IP, MAC, vendor), test TCP ports, inspect active sockets (Netstat), and check SSL/DNS/WHOIS records.",
        "id_desc": "Scan perangkat di Wi-Fi (IP/MAC/Vendor), TCP Port Scanner, pemantau koneksi aktif (Netstat), serta cek masa aktif SSL/DNS/WHOIS.",
    },
    {
        "key": "11",
        "cat": "net",
        "compat": "Win Full / Termux Cleaner",
        "en_title": "[11] System Cleaner, Startup & Focus Mode",
        "id_title": "[11] Pembersih Sampah, Startup & Focus Mode",
        "en_desc": "Preview and clear safe temp/browser/pip caches (passwords stay untouched), disable or restore Windows Startup entries, and close heavy background apps.",
        "id_desc": "Bersihkan cache sampah dengan preview aman (tidak menghapus password), kelola Startup Windows, dan tutup aplikasi berat untuk legakan RAM.",
    },
    {
        "key": "5",
        "cat": "files",
        "compat": "Win + Termux",
        "en_title": "[05] Auto Folder Organizer & Cleaner",
        "id_title": "[05] Rapikan Folder Otomatis",
        "en_desc": "Sort loose files in folders like Downloads into Images, Documents, Videos, Audio, Installers, Archives, and Code subfolders with preview.",
        "id_desc": "Rapikan folder berantakan (seperti Downloads) ke subfolder Gambar, Dokumen, Video, Musik, Arsip, dan Code dengan preview sebelum dipindah.",
    },
    {
        "key": "6",
        "cat": "files",
        "compat": "Win + Termux",
        "en_title": "[06] Large File & Duplicate Finder",
        "id_title": "[06] Pencari File Besar & Duplikat SHA-256",
        "en_desc": "Find the 20 largest files in a folder and detect exact duplicate files by SHA-256 content hash regardless of filename.",
        "id_desc": "Temukan 20 file terbesar yang memenuhi disk dan deteksi file duplikat kembar memakai hash SHA-256.",
    },
    {
        "key": "12",
        "cat": "files",
        "compat": "Win + Termux",
        "en_title": "[12] Privacy & Security Vault (4-in-1)",
        "id_title": "[12] Brankas Privasi & Keamanan (4-in-1)",
        "en_desc": "Strip GPS and camera EXIF from photos, encrypt files or folders (.jordienc with PBKDF2+HMAC), shred files permanently, and verify MD5/SHA-256 hashes.",
        "id_desc": "Hapus data GPS/kamera dari foto, kunci file/folder dengan password (.jordienc), hapus permanen (SHRED), dan cek hash MD5/SHA-256.",
    },
    {
        "key": "13",
        "cat": "files",
        "compat": "Win + Termux",
        "en_title": "[13] Bulk File Renamer (Dry-Run & Undo)",
        "id_title": "[13] Ganti Nama File Massal (Preview & Undo)",
        "en_desc": "Batch rename files by Prefix/Suffix, Sequence (001), Find/Replace (Regex), Case Format (snake_case), or Date with collision check and Undo.",
        "id_desc": "Ubah nama banyak file sekaligus (Prefix/Suffix, Nomor Urut, Regex, snake_case, Tanggal) dengan preview anti-bentrok dan tombol Undo.",
    },
    {
        "key": "16",
        "cat": "files",
        "compat": "Win + Termux",
        "en_title": "[16] Wi-Fi File Drop (PC and Phone via QR)",
        "id_title": "[16] Transfer File Wi-Fi (PC dan HP via QR)",
        "en_desc": "Start a local web transfer server with a QR code. Scan from your phone on the same Wi-Fi to upload or download files with no cable and no compression.",
        "id_desc": "Jalankan server transfer lokal dengan QR Code. Scan dari HP di Wi-Fi yang sama untuk kirim atau ambil file besar tanpa kabel dan tanpa pecah.",
    },
    {
        "key": "18",
        "cat": "files",
        "compat": "Win Full / Termux Stego+Leak",
        "en_title": "[18] Cyber Secrets Suite",
        "id_title": "[18] Cyber Secrets (Stego / Wi-Fi / Leak)",
        "en_desc": "Hide encrypted text inside lossless PNG images (Steganography), view saved Windows Wi-Fi passwords, and check password breaches via k-Anonymity.",
        "id_desc": "Sisipkan pesan rahasia terenkripsi di dalam foto PNG, lihat password Wi-Fi tersimpan di Windows, dan cek kebocoran password (HIBP).",
    },
    {
        "key": "7",
        "cat": "media",
        "compat": "Win + Termux",
        "en_title": "[07] Universal Target-Size Compressor (e.g. 200KB)",
        "id_title": "[07] Kompres Semua File ke Target Ukuran (200KB)",
        "en_desc": "Compress PDF, JPG, PNG, WebP, DOCX/XLSX/PPTX, Video, Audio, JSON, or any file extension to a target size (200KB, 500KB, 1MB).",
        "id_desc": "Kecilkan PDF, JPG, PNG, Office, Video, Audio, JSON, hingga file apa saja ke target ukuran tepat (misal 200KB untuk upload dokumen).",
    },
    {
        "key": "8",
        "cat": "media",
        "compat": "Win + Termux",
        "en_title": "[08] Media & Audio Downloader",
        "id_title": "[08] Download Video & Audio MP3",
        "en_desc": "Download MP4 video or extract MP3 audio from YouTube, TikTok, Instagram, and supported sites using yt-dlp and FFmpeg.",
        "id_desc": "Unduh video MP4 atau ekstrak audio MP3 dari YouTube, TikTok, dan situs lain yang didukung langsung ke folder Downloads.",
    },
    {
        "key": "9",
        "cat": "media",
        "compat": "Win + Termux",
        "en_title": "[09] Product Price & Discount Tracker",
        "id_title": "[09] Pelacak Harga & Diskon Produk",
        "en_desc": "Read product price metadata (JSON-LD and OpenGraph) from product pages and compare against your target price.",
        "id_desc": "Cek dan pantau harga produk dari link toko online untuk mengetahui saat harga sesuai target yang kamu tentukan.",
    },
    {
        "key": "14",
        "cat": "media",
        "compat": "Win + Termux",
        "en_title": "[14] Media Studio (6-in-1)",
        "id_title": "[14] Media Studio (6-in-1)",
        "en_desc": "Convert images (WEBP/PNG/JPG/BMP/ICO), merge images to PDF, add text watermarks, trim video, extract MP3/WAV, and create GIFs.",
        "id_desc": "Konversi format gambar, gabung foto jadi 1 PDF, pasang watermark teks, potong video, ekstrak audio, dan ubah video jadi GIF.",
    },
    {
        "key": "15",
        "cat": "media",
        "compat": "Win Full / Termux QR+Pass",
        "en_title": "[15] Password Fortress, Custom QR (.PNG) & Timed Hotspot",
        "id_title": "[15] Password, Custom QR (.PNG) & Hotspot",
        "en_desc": "Generate random passwords or passphrases, export styled QR PNGs (colors, dots, center logo, caption), and start an auto-off Windows Guest Hotspot.",
        "id_desc": "Buat password acak, simpan QR link kustom .PNG (warna, dots, logo tengah, teks), dan nyalakan Hotspot Windows berdurasi 5m/10m/custom.",
    },
    {
        "key": "17",
        "cat": "media",
        "compat": "Win + Termux",
        "en_title": "[17] PDF Pro Suite (6-in-1)",
        "id_title": "[17] PDF Pro Suite (6-in-1)",
        "en_desc": "Merge multiple PDFs, extract page ranges (1-3, 5), lock or unlock PDF passwords (AES-256), rotate pages, and extract text.",
        "id_desc": "Gabung banyak PDF, ambil halaman tertentu, kunci atau buka password PDF (AES-256), putar halaman miring/terbalik, dan ekstrak teks ke .txt.",
    },
    {
        "key": "19",
        "cat": "media",
        "compat": "Win + Termux",
        "en_title": "[19] Auto Pasfoto & YT Subtitles",
        "id_title": "[19] Auto Pasfoto & Subtitle YouTube",
        "en_desc": "Remove photo backgrounds offline with PP-HumanSeg AI + OpenCV, swap to Red/Blue/White/Transparent, crop 3x4/4x6/2x3 + 200KB compress, or download YT transcripts.",
        "id_desc": "Hapus dan ganti background pasfoto offline dengan AI PP-HumanSeg + OpenCV (Merah/Biru/Putih/Transparan, crop 3x4/4x6, kompres 200KB), serta unduh transkrip YouTube.",
    },
    {
        "key": "20",
        "cat": "media",
        "compat": "Win + Termux",
        "en_title": "[20] Dev Swiss-Army, API Tester & Smart Backup",
        "id_title": "[20] Dev Swiss-Army, API Tester & Auto-Backup",
        "en_desc": "Base64/URL/Hex encoder, JWT Inspector, JSON Formatter, HTTP API / Discord / Telegram Webhook tester, and SHA-256 incremental folder backup.",
        "id_desc": "Encode/decode Base64/URL/Hex, inspeksi token JWT, rapikan JSON, tes API/Webhook Discord & Telegram, dan backup folder via SHA-256.",
    },
    {
        "key": "21",
        "cat": "office",
        "compat": "Win + Termux",
        "en_title": "[21] Excel & CSV Data Wrangler",
        "id_title": "[21] Olah Data Excel & CSV",
        "en_desc": "Fix CSV delimiter for Excel Indonesia (semicolon + UTF-8 BOM), convert CSV/XLSX/JSON, merge all CSV/Excel files in a folder, and remove duplicates.",
        "id_desc": "Rapikan CSV agar langsung rapi di Excel Indonesia (titik-koma + BOM), konversi CSV/XLSX/JSON, gabung banyak file laporan, dan hapus baris duplikat.",
    },
    {
        "key": "22",
        "cat": "office",
        "compat": "Win + Termux",
        "en_title": "[22] PDF e-Sign & Office Stamp",
        "id_title": "[22] e-Sign & Stempel Kantor PDF",
        "en_desc": "Overlay transparent PNG signatures or office stamps (LUNAS, APPROVED, DRAFT, CONFIDENTIAL, custom) on selected PDF pages with live preview.",
        "id_desc": "Tempel tanda tangan PNG transparan atau stempel (LUNAS, APPROVED, DRAFT, CONFIDENTIAL, custom) langsung ke halaman PDF pilihan lengkap dengan preview.",
    },
    {
        "key": "23",
        "cat": "office",
        "compat": "Win + Termux",
        "en_title": "[23] Document Compare (Diff) & Text Polisher",
        "id_title": "[23] Banding Dokumen & Pembersih Teks",
        "en_desc": "Compare two drafts (.txt, .md, .pdf, .docx, or pasted text) with added/removed counts, and fix broken PDF copy-paste line breaks with word stats.",
        "id_desc": "Bandingkan 2 versi dokumen/kontrak untuk melihat revisi (+tambah/-hapus), serta rapikan teks copy-paste PDF yang terpotong enter beserta hitung kata.",
    },
    {
        "key": "24",
        "cat": "office",
        "compat": "Win + Termux",
        "en_title": "[24] Invoice & Kwitansi PDF Generator",
        "id_title": "[24] Generator Invoice & Kwitansi PDF",
        "en_desc": "Generate printable A4 PDF Invoices and Kwitansi receipts with optional logo, itemized subtotal/discount/PPN tax, Indonesian Terbilang, and payment notes.",
        "id_desc": "Buat Invoice atau Kwitansi PDF A4 siap cetak dengan logo opsional, tabel item otomatis, diskon, PPN, Terbilang bahasa Indonesia, dan info transfer.",
    },
    {
        "key": "25",
        "cat": "office",
        "compat": "Win + Termux",
        "en_title": "[25] Office Productivity: Pomodoro & Quick Snippets",
        "id_title": "[25] Produktivitas Kantor: Pomodoro & Template WA/Email",
        "en_desc": "Work/break Pomodoro timer with pause and daily session counter, plus a searchable library of reusable office text snippets with 1-click copy.",
        "id_desc": "Timer fokus Pomodoro (25/5, 50/10, custom) dengan penghitung sesi harian, serta bank template balasan email/WA/rekening kantor tinggal klik Copy.",
    },
    {
        "key": "r",
        "cat": "mgmt",
        "compat": "Win + Termux",
        "en_title": "[R] Diagnostic Report Exporter",
        "id_title": "[R] Ekspor Laporan Diagnosa",
        "en_desc": "Export recorded session diagnostics (Web Scan, Speed Test, Network Recon, System Monitor) to HTML, TXT, or JSON reports inside reports/.",
        "id_desc": "Ekspor hasil diagnosa (Web Scan, Speed Test, Recon, Monitor Sistem) ke laporan HTML, TXT, atau JSON di folder reports/.",
    },
    {
        "key": "t",
        "cat": "mgmt",
        "compat": "Win + Termux",
        "en_title": "[T] Appearance & Themes",
        "id_title": "[T] Tampilan & Tema",
        "en_desc": "Switch between Cyber Panda, Ghost Ice, Kyoto Amber, and Lab Paper (Light Mode). Your preference is saved automatically.",
        "id_desc": "Ganti tema antara Cyber Panda, Ghost Ice, Kyoto Amber, dan Lab Paper (Mode Terang). Pilihanmu tersimpan otomatis.",
    },
    {
        "key": "d",
        "cat": "mgmt",
        "compat": "Win + Termux",
        "en_title": "[D] Bundled Engines & About",
        "id_title": "[D] Engine Terpasang & Tentang",
        "en_desc": "Check readiness of bundled engines (Pillow, OpenCV, psutil, yt-dlp, FFmpeg, pypdf) and view application credits.",
        "id_desc": "Cek status seluruh engine bawaan (Pillow, OpenCV, psutil, yt-dlp, FFmpeg, pypdf) dan informasi pembuat aplikasi.",
    },
]


class UserGuidePanel(QWidget):
    """Built-in searchable bilingual User Guide with direct 'Open' buttons."""

    def __init__(self, navigate_fn, lang="en", parent=None):
        super().__init__(parent)
        self.navigate_fn = navigate_fn
        self.lang = lang
        self.active_cat = "all"
        self.card_records = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        self.hdr_box = make_page_header(tr(lang, "guide_title"), tr(lang, "guide_sub"))
        self.hdr_title = self.hdr_box.layout().itemAt(0).widget()
        self.hdr_sub = self.hdr_box.layout().itemAt(1).widget()
        lay.addWidget(self.hdr_box)

        # Search & Category Filter Row
        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)
        self.search_in = QLineEdit()
        self.search_in.setPlaceholderText(tr(lang, "guide_search"))
        self.search_in.setClearButtonEnabled(True)
        self.search_in.textChanged.connect(self._apply_filter)
        ctrl.addWidget(self.search_in, 1)

        self.cat_buttons = {}
        for cat_key, tr_key in [
            ("all", "cat_all"),
            ("net", "cat_net"),
            ("files", "cat_files"),
            ("media", "cat_media"),
            ("office", "cat_office"),
            ("mgmt", "cat_mgmt"),
        ]:
            b = QPushButton(tr(lang, tr_key))
            b.clicked.connect(lambda _, c=cat_key: self._set_cat(c))
            ctrl.addWidget(b)
            self.cat_buttons[cat_key] = (b, tr_key)
        lay.addLayout(ctrl)

        # Scrollable cards area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container.setObjectName("PageContainer")
        self.cards_lay = QVBoxLayout(container)
        self.cards_lay.setContentsMargins(0, 4, 6, 12)
        self.cards_lay.setSpacing(10)

        # Safety & Termux Notice Card
        self.tip_card = NeonCard()
        self.tip_lbl = QLabel()
        self.tip_lbl.setWordWrap(True)
        self.tip_lbl.setObjectName("Muted")
        self.tip_card.main_layout.addWidget(self.tip_lbl)
        self.cards_lay.addWidget(self.tip_card)

        self.no_match_lbl = QLabel("No matching tool found. Clear the search box or switch category to All (23).")
        self.no_match_lbl.setObjectName("Muted")
        self.no_match_lbl.setVisible(False)
        self.cards_lay.addWidget(self.no_match_lbl)

        for item in GUIDE_ITEMS:
            c = NeonCard()
            top = QHBoxLayout()
            top.setSpacing(10)
            t_lbl = QLabel()
            t_lbl.setObjectName("CardHeading")
            badge = QLabel(item["compat"])
            badge.setObjectName("CompatTag")
            btn_open = QPushButton(tr(lang, "open_tool"))
            btn_open.setObjectName("AccentBtn")
            btn_open.clicked.connect(lambda _, k=item["key"]: self.navigate_fn(k))
            top.addWidget(t_lbl, 1)
            top.addWidget(badge)
            top.addWidget(btn_open)

            desc_lbl = QLabel()
            desc_lbl.setWordWrap(True)
            desc_lbl.setObjectName("Muted")

            c.main_layout.addLayout(top)
            c.main_layout.addWidget(desc_lbl)
            self.cards_lay.addWidget(c)
            self.card_records.append((item, c, t_lbl, desc_lbl, btn_open))

        self.cards_lay.addStretch(1)
        scroll.setWidget(container)
        lay.addWidget(scroll, 1)

        self.apply_language(lang)
        self._set_cat("all")

    def _set_cat(self, cat):
        self.active_cat = cat
        for k, (btn, _) in self.cat_buttons.items():
            btn.setObjectName("PrimaryBtn" if k == cat else "")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._apply_filter()

    def _apply_filter(self):
        q = self.search_in.text().strip().lower()
        shown = 0
        for item, card, t_lbl, desc_lbl, _ in self.card_records:
            cat_ok = (self.active_cat == "all") or (item["cat"] == self.active_cat)
            txt = f"{t_lbl.text()} {desc_lbl.text()} {item['compat']}".lower()
            txt_ok = (not q) or (q in txt)
            vis = cat_ok and txt_ok
            card.setVisible(vis)
            if vis:
                shown += 1
        self.no_match_lbl.setVisible(shown == 0)

    def apply_language(self, lang):
        self.lang = lang
        self.hdr_title.setText(tr(lang, "guide_title"))
        self.hdr_sub.setText(tr(lang, "guide_sub"))
        self.search_in.setPlaceholderText(tr(lang, "guide_search"))
        for _, (btn, tr_key) in self.cat_buttons.items():
            btn.setText(tr(lang, tr_key))

        if lang == "id":
            self.tip_lbl.setText(
                "Catatan penggunaan & keamanan:\n"
                "- Drag & Drop: Seret file atau folder langsung ke kotak path.\n"
                "- Enkripsi (.jordienc): Simpan password baik-baik karena tidak ada fitur reset password.\n"
                "- SHRED [12]: Menghapus file permanen tanpa masuk Recycle Bin.\n"
                "- Android Termux: Jalankan 'termux-setup-storage' dan install Termux:API + 'pkg install termux-api' untuk suhu baterai & clipboard."
            )
            self.no_match_lbl.setText("Tidak ada fitur yang cocok. Kosongkan kotak pencarian atau pilih kategori Semua (23).")
        else:
            self.tip_lbl.setText(
                "Usage & safety notes:\n"
                "- Drag & Drop: Drop any file or folder directly onto a path input field.\n"
                "- Encryption (.jordienc): Keep your password safe; there is no backdoor or password reset.\n"
                "- SHRED [12]: Overwrites and deletes files permanently (bypasses Recycle Bin).\n"
                "- Android Termux: Run 'termux-setup-storage' and install Termux:API + 'pkg install termux-api' for battery temp and clipboard."
            )
            self.no_match_lbl.setText("No matching tool found. Clear the search box or switch category to All (23).")

        for item, _, t_lbl, desc_lbl, btn_open in self.card_records:
            t_lbl.setText(item[f"{lang}_title"])
            desc_lbl.setText(item[f"{lang}_desc"])
            btn_open.setText(tr(lang, "open_tool"))
        self._apply_filter()
