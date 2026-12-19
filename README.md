<div align="center">
  <img src="assets/jordi_panda.png" alt="JORDI Cyber Panda Logo" width="136" />
  <h1>JORDI All-in-One Diagnostic &amp; Utility Toolbox</h1>
  <p>
    <strong>28-in-1 Desktop Suite (PySide6) &amp; Cross-Platform CLI (Windows 10/11 &amp; Android Termux)</strong><br />
    Created By: <strong>Jordi Si Kasep Soleh</strong>
  </p>

  <p>
    <a href="https://github.com/jordipengensoleh/JordiUtilityToolbox/releases/latest">
      <img src="https://img.shields.io/github/v/release/jordipengensoleh/JordiUtilityToolbox?style=for-the-badge&color=ff2a6d&label=Release" alt="Latest Release" />
    </a>
    <img src="https://img.shields.io/badge/Python-3.10%2B-00f0ff?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/GUI-PySide6-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PySide6" />
    <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11%20%7C%20Termux-05ffa1?style=for-the-badge" alt="Platform" />
    <img src="https://img.shields.io/badge/Languages-EN%20%7C%20ID-b967ff?style=for-the-badge" alt="Bilingual" />
    <a href="LICENSE">
      <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="MIT License" />
    </a>
  </p>

  <p>
    <a href="https://github.com/jordipengensoleh/JordiUtilityToolbox/releases/latest">Download Windows Installer</a>
    &bull;
    <a href="#all-28-included-tools">Explore All 28 Tools</a>
    &bull;
    <a href="#installation--quick-start">Quick Start</a>
    &bull;
    <a href="https://github.com/jordipengensoleh/JordiUtilityToolbox/issues">Report Bug / Suggest Feature</a>
  </p>
</div>

---

> **Bilingual Support:** Both the Desktop GUI (`EN / ID` live switcher in the top bar) and the built-in interactive User Guide support **English** and **Bahasa Indonesia**.
> *(Dukungan Dwibahasa: Aplikasi Desktop GUI dan Panduan Pengguna di dalamnya tersedia dalam Bahasa Inggris dan Bahasa Indonesia.)*

---

## Key Highlights

- **Desktop GUI (`gui_app.py`):** Modern PySide6 hardware-console interface with collapsible sidebar, keyboard shortcuts (`Ctrl+K` filter, `Esc`), 1-click **Dark / Light Mode** toggle, 4 WCAG AA calibrated themes (**Cyber Panda**, **Ghost Ice**, **Kyoto Amber**, **Lab Paper Light**), hidden-by-default Activity Log, and built-in searchable bilingual manual (`[?]`).
- **Windows Installer (`JORDI_Toolbox_Setup.exe`):** Packaged with Inno Setup 6 (Start Menu & Desktop shortcuts, custom Cyber Panda icon, official Uninstaller). Download it directly from [Releases](https://github.com/jordipengensoleh/JordiUtilityToolbox/releases/latest).
- **Offline AI Portrait & Office Suite:** Includes local `PP-HumanSeg + OpenCV` portrait background removal (`[19]`) plus 5 dedicated Office & Productivity modules (`[21]`-`[25]`).
- **Cross-Platform CLI (`toolbox.py`):** Neon terminal interface featuring the dense Neofetch-style Cyber Panda banner with 4 themes, Quick Search shortcuts, and responsive 42-column Android Termux support.

---

## All 28 Included Tools

### Network & System Diagnostics
| # | Module | Description | Win | Termux |
| :-: | --- | --- | :-: | :-: |
| `[1]` | **Website Status Scanner** | DNS lookup, HTTP status/error diagnostics, latency & SSL error checks | Yes | Yes |
| `[2]` | **Stability & Multi-Ping** | Multi-layer DNS + ICMP + TCP + HTTP TTFB probes with 0-100 stability score | Yes | Yes |
| `[3]` | **Internet Speed Test** | Ping, Jitter, Download & Upload Mbps via Cloudflare Edge | Yes | Yes |
| `[4]` | **System Monitor** | Live CPU, RAM, Disk, and Temperature dashboard | Yes | RAM/Disk + `Termux:API` |
| `[10]` | **Network Recon Hub** | LAN/Wi-Fi Device Scanner, TCP Port Scanner, Netstat, SSL/DNS/WHOIS | Yes | Port/SSL/DNS/WHOIS |
| `[11]` | **Cleaner, Startup & Focus** | Safe Junk/Cache preview & cleaner, Windows Startup Manager, Focus Mode | Yes | Termux Cleaner |

### Storage, Privacy & Transfer
| # | Module | Description | Win | Termux |
| :-: | --- | --- | :-: | :-: |
| `[5]` | **Auto Folder Organizer** | Sort cluttered folders (Downloads) into categorized subfolders with preview | Yes | Yes |
| `[6]` | **Large & Duplicate Finder** | Top 20 largest files + exact SHA-256 content duplicate detector | Yes | Yes |
| `[12]` | **Privacy & Security Vault** | EXIF/GPS Stripper, File/Folder Encryptor (`.jordienc`), Shredder, Hash Verifier | Yes | Yes |
| `[13]` | **Bulk File Renamer** | Prefix/Suffix, Sequence, Regex Find/Replace, Case format, Date + Undo | Yes | Yes |
| `[16]` | **Instant Wi-Fi File Drop** | Local web server + QR code for cable-free PC to Phone transfers | Yes | Yes |
| `[18]` | **Cyber Secrets Suite** | PNG Image Steganography, Saved Wi-Fi Passwords (+QR), HaveIBeenPwned Check | Yes | Stego + Breach Check |

### Media, PDF, Creator & Developer Tools
| # | Module | Description | Win | Termux |
| :-: | --- | --- | :-: | :-: |
| `[7]` | **Universal Target Compressor** | Compress PDF, JPG, PNG, Office, Video, Audio, JSON, or any file to target size (e.g. `200KB`) | Yes | Yes |
| `[8]` | **Media & Audio Downloader** | Download MP4 or extract MP3 from YouTube, TikTok, Instagram, etc. (`yt-dlp`) | Yes | Yes |
| `[9]` | **Product Price Tracker** | Track product page prices & trigger alerts below target threshold | Yes | Yes |
| `[14]` | **Media Studio (6-in-1)** | Image Converter, Images-to-PDF, Batch Watermark, Video Trim, Audio Extract, GIF | Yes | Yes |
| `[15]` | **Password, QR & Hotspot** | Password Fortress, Styled Custom QR PNG (colors/dots/logo/label), Timed Windows Hotspot | Yes | Pass + QR |
| `[17]` | **PDF Pro Suite (6-in-1)** | Merge, Split/Extract/Burst, AES-256 Lock/Unlock, Rotate, Extract Text | Yes | Yes |
| `[19]` | **Pasfoto & YT Subtitles** | Offline AI Auto Pasfoto BG Remover (`Red/Blue/White/Transparent` + `3x4`/`4x6` + `200KB`), Before/After preview, YT Transcripts | Yes | Yes |
| `[20]` | **Dev Swiss-Army & Backup** | Base64/URL/Hex/JWT/JSON, HTTP API & Discord/Telegram Webhook, SHA-256 Auto-Backup | Yes | Yes |

### Office & Productivity Suite
| # | Module | Description | Win | Termux |
| :-: | --- | --- | :-: | :-: |
| `[21]` | **Excel & CSV Data Wrangler** | Fix CSV delimiter for Excel Indonesia (`;` + UTF-8 BOM), convert CSV/XLSX/JSON, merge folder files, clean & deduplicate | Yes | Yes |
| `[22]` | **PDF e-Sign & Office Stamp** | Overlay transparent PNG signatures (auto white-bg remover) or office stamps (`LUNAS`, `APPROVED`, `DRAFT`, `CONFIDENTIAL`, custom) with preview | Yes | Yes |
| `[23]` | **Document Compare & Text Polisher** | Compare two drafts (`.txt`, `.md`, `.pdf`, `.docx`, or pasted text) with `+/-` diff & similarity %, unwrap broken PDF line breaks, word stats | Yes | Yes |
| `[24]` | **Invoice & Kwitansi PDF Generator** | Printable A4 PDF Invoices & Kwitansi receipts with optional logo, dynamic line items, discount/PPN tax, Indonesian `Terbilang`, and live A4 preview | Yes | Yes |
| `[25]` | **Pomodoro & Quick Snippets** | Work/break focus timer (`25/5`, `50/10`, `15/3`, custom) with daily counter + searchable office reply templates with 1-click copy | Yes | Yes |

### Toolbox Management
- **`[R]` Diagnostic Report Exporter:** Save results from diagnostic tools into HTML, TXT, or JSON reports (`reports/`).
- **`[T]` Theme Studio:** 4 WCAG AA GUI themes (3 dark + 1 light) + 4 Dense Cyber Panda CLI banner themes.
- **`[D]` Dependency & Engine Manager:** Inspect and auto-install engines (`PySide6`, `Pillow`, `psutil`, `pypdf`, `cryptography`, `openpyxl`, `numpy`, `opencv-python-headless`, `yt-dlp`, `imageio-ffmpeg`).

---

## Installation & Quick Start

### Option A: Windows Installer (Recommended for End Users)
1. Download **`JORDI_Toolbox_Setup.exe`** from the [Latest Release](https://github.com/jordipengensoleh/JordiUtilityToolbox/releases/latest).
2. Run the setup wizard (*Next > Create Desktop Icon > Install*).
3. Launch **JORDI Toolbox** from your Desktop or Start Menu.

### Option B: Run Desktop GUI from Python Source
```bash
git clone https://github.com/jordipengensoleh/JordiUtilityToolbox.git
cd JordiUtilityToolbox
pip install -r requirements.txt
python gui_app.py
```

### Option C: Run Terminal CLI on Windows or Linux
```bash
git clone https://github.com/jordipengensoleh/JordiUtilityToolbox.git
cd JordiUtilityToolbox
pip install -r requirements.txt
python toolbox.py
```

### Option D: Android Termux Setup
1. Install **Termux** (from F-Droid / GitHub) and optionally **Termux:API** for battery temperature, vibration, notifications, and Android clipboard support.
2. Run:
```bash
termux-setup-storage
chmod +x install_termux.sh
./install_termux.sh
pkg install -y termux-api   # optional for battery temp & alerts
python toolbox.py
```

---

## Project Structure

```text
├── gui_app.py              # PySide6 Desktop Application entrypoint
├── toolbox.py              # Cross-platform CLI Toolbox entrypoint
├── gui/                    # Desktop GUI theme, i18n (EN/ID), guide & tool panels
├── tools/                  # 25+ modular backend engines (shared by GUI & CLI)
├── assets/                 # Cyber Panda icon (.ico/.png), UI glyphs & PP-HumanSeg ONNX model
├── installer.iss           # Inno Setup 6 Windows Installer script
├── build_installer.bat     # 1-click GUI EXE + Setup.exe builder
├── install_termux.sh       # Automated Android Termux setup script
├── requirements.txt        # Python dependencies
├── DESIGN.md               # UI architecture & design system specification
└── JORDI_Toolbox_Guide.html
```

---

## Contributing

Contributions, bug reports, and feature ideas are welcome.

1. Fork this repository
2. Create your feature branch (`git checkout -b feature/cool-idea`)
3. Commit your changes (`git commit -m "Add cool idea"`)
4. Push to the branch (`git push origin feature/cool-idea`)
5. Open a Pull Request

---

## Disclaimer

This toolbox is intended for personal productivity, system diagnostics, and testing on devices/networks you own or have explicit permission to inspect.

<div align="center">
  Made by <strong>Jordi Si Kasep Soleh</strong> &bull; Released under the <a href="LICENSE">MIT License</a>
</div>
