"""
Bilingual Internationalization (i18n) Dictionary & Persisted Settings (EN / ID)
for JORDI All-in-One Diagnostic & Utility Toolbox Desktop GUI.
Created By: Jordi Si Kasep Soleh
"""

import json
import os

from tools.ui import get_app_dir

_SETTINGS_FILE = os.path.join(get_app_dir(), "backups", "gui_settings.json")

_DEFAULT_SETTINGS = {
    "lang": "en",
    "theme": "cyberpunk",
}

_VALID_THEMES = {"cyberpunk", "icebreaker", "amberdeck", "daylight"}
_LEGACY_THEMES = {
    "blood": "cyberpunk",
    "matrix": "icebreaker",
    "nightcity": "amberdeck",
    "light": "daylight",
}


def load_gui_settings():
    data = dict(_DEFAULT_SETTINGS)
    try:
        if os.path.isfile(_SETTINGS_FILE):
            with open(_SETTINGS_FILE, "r", encoding="utf-8") as fh:
                saved = json.load(fh)
            if isinstance(saved, dict):
                if saved.get("lang") in ("en", "id"):
                    data["lang"] = saved["lang"]
                raw_t = saved.get("theme")
                if isinstance(raw_t, str):
                    if raw_t in _VALID_THEMES:
                        data["theme"] = raw_t
                    elif raw_t in _LEGACY_THEMES:
                        data["theme"] = _LEGACY_THEMES[raw_t]
    except Exception:
        pass
    return data


def save_gui_settings(lang=None, theme=None):
    data = load_gui_settings()
    if lang in ("en", "id"):
        data["lang"] = lang
    if theme:
        data["theme"] = _LEGACY_THEMES.get(theme, theme)
    try:
        os.makedirs(os.path.dirname(_SETTINGS_FILE), exist_ok=True)
        with open(_SETTINGS_FILE, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
    except OSError:
        pass
    return data


STRINGS = {
    "en": {
        "app_title": "JORDI All-in-One Toolbox | Creator: Jordi Si Kasep Soleh",
        "brand_sub": "28-in-1 Utility Suite",
        "search_placeholder": "Filter 28 tools (Ctrl+K)...",
        "nav_home": "Home",
        "nav_guide": "[?] User Guide && Manual",
        "sec_net": "Network & System",
        "sec_files": "Storage, Privacy & Transfer",
        "sec_media": "Media, PDF & Dev",
        "sec_office": "Office & Productivity",
        "sec_mgmt": "Preferences",
        "nav_1": "[01] Web Status Scanner",
        "nav_2": "[02] Multi-Ping Stability",
        "nav_3": "[03] Internet Speed Test",
        "nav_4": "[04] System Monitor",
        "nav_10": "[10] Network Recon Hub",
        "nav_11": "[11] Cleaner && Focus Mode",
        "nav_5": "[05] Folder Organizer",
        "nav_6": "[06] Large && Duplicate Finder",
        "nav_12": "[12] Privacy && Security Vault",
        "nav_13": "[13] Bulk File Renamer",
        "nav_16": "[16] Wi-Fi File Drop",
        "nav_18": "[18] Cyber Secrets Suite",
        "nav_7": "[07] Target Compressor",
        "nav_8": "[08] Media Downloader",
        "nav_9": "[09] Price Tracker",
        "nav_14": "[14] Media Studio (6-in-1)",
        "nav_15": "[15] Password, QR && Hotspot",
        "nav_17": "[17] PDF Pro Suite",
        "nav_19": "[19] Pasfoto && YT Subtitles",
        "nav_20": "[20] Dev Swiss-Army && Backup",
        "nav_21": "[21] Excel && CSV Wrangler",
        "nav_22": "[22] PDF e-Sign && Stamp",
        "nav_23": "[23] Doc Diff && Text Polish",
        "nav_24": "[24] Invoice && Kwitansi PDF",
        "nav_25": "[25] Pomodoro && Snippets",
        "nav_r": "[ R] Diagnostic Reports",
        "nav_t": "[ T] Appearance && Themes",
        "nav_d": "[ D] Engines && About",
        "admin_badge": "ADMIN",
        "std_badge": "STANDARD",
        "btn_admin": "Run as Admin",
        "btn_guide": "Guide",
        "btn_log": "Activity Log",
        "btn_light": "Light Mode",
        "btn_dark": "Dark Mode",
        "log_title": "Activity Log (Esc to hide)",
        "hero_title": "JORDI All-in-One Toolbox",
        "hero_desc": (
            "28 offline and network utilities in one desktop window: Excel/CSV tools, PDF e-Sign & Invoices, "
            "200KB target compression, AI portrait pasfoto, file encryption, QR codes, and network checks."
        ),
        "featured_heading": "Featured Workflows",
        "utilities_heading": "Frequent Utilities",
        "telemetry_heading": "Live Machine Status",
        "kpi_cpu": "CPU LOAD",
        "kpi_ram": "MEMORY",
        "kpi_ip": "LOCAL IP",
        "kpi_mod": "MODULES",
        "kpi_mod_sub": "28 tools loaded",
        "open_sysmon": "Open System Monitor",
        "open_themes": "Switch Theme",
        "open_guide_btn": "Open User Guide",
        "guide_title": "[?] User Guide & Manual",
        "guide_sub": "Reference for all 28 modules, safety notes, and Windows/Termux usage.",
        "guide_search": "Search documentation (e.g. excel, invoice, stamp, 200kb, pdf, pomodoro)...",
        "cat_all": "All (28)",
        "cat_net": "Network && System",
        "cat_files": "Storage && Privacy",
        "cat_media": "Media, PDF && Dev",
        "cat_office": "Office",
        "cat_mgmt": "Preferences",
        "open_tool": "Open",
        "sp_title": "[03] Internet Speed Test",
        "sp_sub": "Measure Ping, Jitter, Download, and Upload speed through Cloudflare Edge.",
        "sp_start": "Run Speed Test",
        "sp_running": "Testing...",
        "sp_ready": "Ready. Click 'Run Speed Test' to measure Ping, Download, and Upload speed.",
        "sp_ping": "PING (AVG)",
        "sp_jitter": "JITTER",
        "sp_down": "DOWNLOAD",
        "sp_up": "UPLOAD",
        "sp_done": "Speed test completed. Result saved to [R] Diagnostic Reports.",
        "sp_net_card": "Connection & Server Details",
        "theme_title": "[T] Appearance & Themes",
        "theme_sub": "Choose between three dark cyberdeck palettes or Lab Paper light mode. Saved automatically.",
        "theme_select_hdr": "Available Themes",
        "theme_active": "ACTIVE",
        "theme_apply": "Apply Theme",
    },
    "id": {
        "app_title": "JORDI All-in-One Toolbox | Creator: Jordi Si Kasep Soleh",
        "brand_sub": "28 Utilitas Desktop",
        "search_placeholder": "Cari 28 fitur (Ctrl+K)...",
        "nav_home": "Beranda",
        "nav_guide": "[?] Panduan Pengguna",
        "sec_net": "Jaringan & Sistem",
        "sec_files": "File, Privasi & Transfer",
        "sec_media": "Media, PDF & Dev",
        "sec_office": "Kantor & Produktivitas",
        "sec_mgmt": "Pengaturan",
        "nav_1": "[01] Cek Status Website",
        "nav_2": "[02] Multi-Ping Stabilitas",
        "nav_3": "[03] Tes Kecepatan Internet",
        "nav_4": "[04] Monitor Sistem Live",
        "nav_10": "[10] Network Recon Hub",
        "nav_11": "[11] Cleaner && Focus Mode",
        "nav_5": "[05] Rapikan Folder Otomatis",
        "nav_6": "[06] Cari File Besar && Duplikat",
        "nav_12": "[12] Brankas Privasi && Keamanan",
        "nav_13": "[13] Bulk File Renamer",
        "nav_16": "[16] Wi-Fi File Drop (PC-HP)",
        "nav_18": "[18] Cyber Secrets Suite",
        "nav_7": "[07] Kompres Target (200KB)",
        "nav_8": "[08] Media && Audio Downloader",
        "nav_9": "[09] Pelacak Harga Produk",
        "nav_14": "[14] Media Studio (6-in-1)",
        "nav_15": "[15] Password, QR && Hotspot",
        "nav_17": "[17] PDF Pro Suite",
        "nav_19": "[19] Pasfoto && Subtitle YT",
        "nav_20": "[20] Dev Swiss-Army && Backup",
        "nav_21": "[21] Olah Excel && CSV",
        "nav_22": "[22] e-Sign && Stempel PDF",
        "nav_23": "[23] Banding Dokumen && Teks",
        "nav_24": "[24] Buat Invoice && Kwitansi",
        "nav_25": "[25] Pomodoro && Template WA",
        "nav_r": "[ R] Ekspor Laporan Diagnosa",
        "nav_t": "[ T] Tampilan && Tema",
        "nav_d": "[ D] Engine && Tentang",
        "admin_badge": "ADMIN",
        "std_badge": "USER",
        "btn_admin": "Jalankan Admin",
        "btn_guide": "Panduan",
        "btn_log": "Log Aktivitas",
        "btn_light": "Mode Terang",
        "btn_dark": "Mode Gelap",
        "log_title": "Log Aktivitas (Esc untuk tutup)",
        "hero_title": "JORDI All-in-One Toolbox",
        "hero_desc": (
            "28 alat offline dan jaringan dalam satu aplikasi desktop: olah Excel/CSV, stempel PDF & invoice, "
            "kompres target ukuran (200KB), pasfoto AI, enkripsi file, QR code, dan cek jaringan."
        ),
        "featured_heading": "Alat Unggulan Harian",
        "utilities_heading": "Akses Cepat Lainnya",
        "telemetry_heading": "Status Perangkat Live",
        "kpi_cpu": "BEBAN CPU",
        "kpi_ram": "MEMORI RAM",
        "kpi_ip": "IP LOKAL",
        "kpi_mod": "MODUL",
        "kpi_mod_sub": "28 fitur siap",
        "open_sysmon": "Buka Monitor Sistem",
        "open_themes": "Ganti Tema",
        "open_guide_btn": "Buka Panduan",
        "guide_title": "[?] Panduan Pengguna",
        "guide_sub": "Referensi lengkap untuk seluruh 28 fitur, catatan keamanan, dan penggunaan Windows/Termux.",
        "guide_search": "Cari panduan fitur (misal: excel, invoice, stempel, 200kb, pdf, pomodoro)...",
        "cat_all": "Semua (28)",
        "cat_net": "Jaringan && Sistem",
        "cat_files": "File && Privasi",
        "cat_media": "Media, PDF && Dev",
        "cat_office": "Kantor",
        "cat_mgmt": "Pengaturan",
        "open_tool": "Buka",
        "sp_title": "[03] Tes Kecepatan Internet (Speed Test)",
        "sp_sub": "Ukur Ping, Jitter, Download, dan Upload melalui server Cloudflare Edge.",
        "sp_start": "Mulai Speed Test",
        "sp_running": "Sedang Menguji...",
        "sp_ready": "Siap. Klik 'Mulai Speed Test' untuk mengukur Ping, Download, dan Upload.",
        "sp_ping": "PING (RATA2)",
        "sp_jitter": "JITTER",
        "sp_down": "DOWNLOAD",
        "sp_up": "UPLOAD",
        "sp_done": "Speed test selesai. Hasil tersimpan di [R] Ekspor Laporan.",
        "sp_net_card": "Detail Koneksi & Server",
        "theme_title": "[T] Tampilan & Tema",
        "theme_sub": "Pilih tiga tema gelap bergaya cyberdeck atau mode terang Lab Paper. Tersimpan otomatis.",
        "theme_select_hdr": "Pilihan Tema",
        "theme_active": "AKTIF",
        "theme_apply": "Pakai Tema",
    },
}


def tr(lang, key):
    table = STRINGS.get(lang, STRINGS["en"])
    return table.get(key, STRINGS["en"].get(key, key))
