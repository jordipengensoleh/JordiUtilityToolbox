#!/usr/bin/env python3
"""
JORDI All-in-One Diagnostic & Utility Toolbox (toolbox.py)
Created By: Jordi Si Kasep Soleh

Ghost-Toolbox-styled modular command hub with Neon Tech White/Cyan/Red UI,
Quick Search shortcut launcher, and default Windows Administrator (UAC) elevation.
"""

import os
import sys
import time

# Ensure project directory stays active even after UAC elevation or PyInstaller .exe launch
if getattr(sys, "frozen", False):
    PROJECT_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from tools import (
    bulk_renamer,
    creator_extras,
    cyber_secrets,
    dep_manager,
    dev_toolbox,
    doc_polisher,
    folder_organizer,
    invoice_gen,
    media_compressor,
    media_downloader,
    media_studio,
    network_recon,
    office_data,
    office_focus,
    pdf_pro,
    pdf_stamp,
    price_tracker,
    privacy_vault,
    quick_utils,
    report_exporter,
    speed_test,
    stability_tester,
    storage_hunter,
    system_cleaner,
    system_monitor,
    web_scanner,
    wifi_drop,
)
from tools.ui import (
    BOLD,
    CYAN,
    GREEN,
    RED,
    RESET,
    WHITE,
    YELLOW,
    choose_banner_theme,
    clear_screen,
    display_banner,
    display_goodbye,
    ensure_admin,
    get_banner_theme,
    get_box_width,
    is_frozen,
    prompt_input,
    set_window_title,
    truncate_text,
)

# Registry of tools: key -> (label, handler, search keywords)
TOOL_REGISTRY = {
    "1": (
        "Website Status & Error Diagnostic",
        web_scanner.run,
        ("web", "website", "status", "http", "scan", "site", "url"),
    ),
    "2": (
        "Website Stability & Multi-Ping Analyzer",
        stability_tester.run,
        ("ping", "stability", "uptime", "latency", "jitter", "multi-ping"),
    ),
    "3": (
        "Internet Speed Test (Ping / Download / Upload)",
        speed_test.run,
        ("speed", "speedtest", "bandwidth", "mbps", "internet"),
    ),
    "4": (
        "System Monitor (CPU / RAM / Disk / Temperature)",
        system_monitor.run,
        ("monitor", "cpu", "ram", "temp", "temperature", "hardware", "sysmon"),
    ),
    "10": (
        "Network Recon (LAN / Ports / Netstat / SSL & WHOIS)",
        network_recon.run,
        ("recon", "lan", "wifi", "port", "ports", "netstat", "ssl", "dns", "whois", "network", "connections"),
    ),
    "11": (
        "System Cleaner, Startup Manager & Focus/Game Mode",
        system_cleaner.run,
        ("clean", "cleaner", "junk", "cache", "temp", "startup", "focus", "game", "boost", "kill", "process"),
    ),
    "5": (
        "Auto Folder Organizer & Cleaner",
        folder_organizer.run,
        ("organize", "organizer", "folder", "sort", "tidy"),
    ),
    "6": (
        "Large File & Duplicate Finder (Top 20 + SHA-256)",
        storage_hunter.run,
        ("storage", "large", "duplicate", "dup", "hunter", "disk"),
    ),
    "12": (
        "Privacy & Security Vault (EXIF / Encrypt / Shred / Hash)",
        privacy_vault.run,
        ("privacy", "vault", "exif", "metadata", "gps", "encrypt", "decrypt", "lock", "shred", "hash", "checksum", "sha256", "md5"),
    ),
    "13": (
        "Bulk File Renamer (Dry-Run Preview & Undo)",
        bulk_renamer.run,
        ("rename", "renamer", "bulk", "regex", "prefix", "suffix", "undo"),
    ),
    "16": (
        "Instant Wi-Fi File Drop (PC <-> Phone Transfer via QR)",
        wifi_drop.run,
        ("drop", "wifidrop", "share", "transfer", "send", "kirim", "server"),
    ),
    "18": (
        "Cyber Secrets (PNG Stego / Saved Wi-Fi QR / Breach Check)",
        cyber_secrets.run,
        ("stego", "steganography", "secret", "rahasia", "saved", "breach", "leak", "pwned", "hibp"),
    ),
    "7": (
        "Universal File Compressor (PDF/JPG/PNG/All + Target KB)",
        media_compressor.run,
        ("compress", "compressor", "kompres", "target", "200kb", "shrink", "resize", "zip", "lzma"),
    ),
    "8": (
        "Media & Audio Downloader (Video / MP3)",
        media_downloader.run,
        ("download", "downloader", "youtube", "yt", "mp3", "tiktok", "video"),
    ),
    "9": (
        "Product Price & Discount Tracker",
        price_tracker.run,
        ("price", "tracker", "discount", "shop", "alert"),
    ),
    "14": (
        "Media Studio (Convert / PDF / Watermark / Trim / GIF)",
        media_studio.run,
        ("studio", "convert", "converter", "webp", "watermark", "trim", "cut", "audio", "extract", "gif"),
    ),
    "15": (
        "Quick Utils (Password, QR & Timed Guest Hotspot)",
        quick_utils.run,
        ("qr", "qrcode", "hotspot", "guest", "pass", "password", "passphrase", "strength", "entropy", "quick", "utils"),
    ),
    "17": (
        "PDF Pro Suite (Merge / Split / Lock / Unlock / Rotate)",
        pdf_pro.run,
        ("pdf", "pdfpro", "merge", "split", "rotate", "unlock"),
    ),
    "19": (
        "Creator Extras (Auto Pasfoto BG & YT Subtitles/Chapters)",
        creator_extras.run,
        ("pasfoto", "bg", "background", "rembg", "subtitle", "transcript", "chapters", "creator"),
    ),
    "20": (
        "Dev Swiss-Army (Base64/JWT/JSON, API Tester & Auto-Backup)",
        dev_toolbox.run,
        ("dev", "base64", "jwt", "hex", "api", "postman", "webhook", "discord", "telegram", "backup"),
    ),
    "21": (
        "Excel & CSV Data Wrangler (Fix ID / Convert / Merge / Dedup)",
        office_data.run,
        ("excel", "xlsx", "csv", "wrangler", "merge", "dedup", "semicolon", "kantor"),
    ),
    "22": (
        "PDF e-Sign & Office Stamp (LUNAS / APPROVED / Signature PNG)",
        pdf_stamp.run,
        ("sign", "esign", "stamp", "stempel", "lunas", "approved", "ttd"),
    ),
    "23": (
        "Document Compare (Diff) & Copy-Paste Text Polisher",
        doc_polisher.run,
        ("diff", "compare", "banding", "polish", "polisher", "text", "wordcount"),
    ),
    "24": (
        "Invoice & Kwitansi PDF Generator (A4 + Terbilang + PPN)",
        invoice_gen.run,
        ("invoice", "kwitansi", "receipt", "tagihan", "terbilang", "ppn"),
    ),
    "25": (
        "Office Productivity (Pomodoro Focus Timer & Quick Snippets)",
        office_focus.run,
        ("pomodoro", "timer", "snippet", "snippets", "template", "wa", "email"),
    ),
    "r": (
        "Export & View Diagnostic Reports (HTML / TXT / JSON)",
        report_exporter.run,
        ("report", "reports", "export", "history", "html", "json"),
    ),
    "t": (
        "Banner Theme Switcher (Cyber / Rainbow / Blood / Matrix)",
        choose_banner_theme,
        ("theme", "banner", "panda", "rainbow", "lolcat", "color", "matrix", "blood"),
    ),
    "d": (
        "Dependency Manager (Check / Install Packages)",
        dep_manager.run,
        ("dep", "deps", "dependency", "install", "packages", "pip", "ffmpeg"),
    ),
}


def _display_main_menu():
    """Render the responsive Ghost-Toolbox-styled categorized command menu."""
    width = get_box_width()
    inner_width = width - 4
    top_bottom = "+" + ("=" * (width - 2)) + "+"
    divider = "+" + ("-" * (width - 2)) + "+"

    def _section(header_text):
        line = truncate_text(f":: {header_text}", inner_width - 1)
        line = f" {line}".ljust(inner_width)
        print(
            f"{CYAN}{BOLD}|{RESET} "
            f"{CYAN}{BOLD}{line}{RESET} "
            f"{CYAN}{BOLD}|{RESET}"
        )

    def _item(key, label, label_color=WHITE):
        key_fmt = f"{key:>2}"
        prefix = f" [{key_fmt}] "
        lbl_fit = truncate_text(label, max(10, inner_width - len(prefix)))
        pad = max(0, inner_width - len(prefix) - len(lbl_fit))
        print(
            f"{CYAN}{BOLD}|{RESET} "
            f" {RED}{BOLD}[{key_fmt}]{RESET} {label_color}{lbl_fit}{RESET}{' ' * pad} "
            f"{CYAN}{BOLD}|{RESET}"
        )

    print(f"{CYAN}{BOLD}{top_bottom}{RESET}")
    print(
        f"{CYAN}{BOLD}|{RESET} "
        f"{WHITE}{BOLD}{truncate_text('[ TOOLBOX COMMAND MENU ]', inner_width).center(inner_width)}{RESET} "
        f"{CYAN}{BOLD}|{RESET}"
    )
    print(f"{CYAN}{BOLD}{top_bottom}{RESET}")

    _section("NETWORK & SYSTEM DIAGNOSTICS")
    for k in ("1", "2", "3", "4", "10", "11"):
        _item(k, TOOL_REGISTRY[k][0])
    print(f"{CYAN}{divider}{RESET}")

    _section("STORAGE, PRIVACY & TRANSFER")
    for k in ("5", "6", "12", "13", "16", "18"):
        _item(k, TOOL_REGISTRY[k][0])
    print(f"{CYAN}{divider}{RESET}")

    _section("MEDIA, PDF, CREATOR & DEV TOOLS")
    for k in ("7", "8", "9", "14", "15", "17", "19", "20"):
        _item(k, TOOL_REGISTRY[k][0])
    print(f"{CYAN}{divider}{RESET}")

    _section("OFFICE & PRODUCTIVITY SUITE")
    for k in ("21", "22", "23", "24", "25"):
        _item(k, TOOL_REGISTRY[k][0])
    print(f"{CYAN}{divider}{RESET}")

    _section("TOOLBOX MANAGEMENT")
    rep_cnt = len(report_exporter.get_session_reports())
    rep_label = (
        f"Export & View Diagnostic Reports ({rep_cnt} logged)"
        if rep_cnt
        else TOOL_REGISTRY["r"][0]
    )
    _item("R", rep_label)
    _item("T", f"Banner Theme Switcher (Active: {get_banner_theme().upper()})")
    _item("D", TOOL_REGISTRY["d"][0])
    _item("0", "Exit Toolbox", label_color=CYAN)
    print(f"{CYAN}{BOLD}{top_bottom}{RESET}\n")


def resolve_command(raw_input):
    """
    Resolve user menu input by exact key (1-15, R, D) or Quick Search keyword.
    Returns (status, matches):
      status == 'exact' -> matches = [(key, label, handler)]
      status == 'multi' -> matches = [(key, label, handler), ...]
      status == 'none'  -> matches = []
    """
    q = raw_input.strip().lower()
    if not q:
        return "none", []

    # Normalize leading zeros like '01' -> '1'
    key_norm = str(int(q)) if q.isdigit() else q
    if key_norm in TOOL_REGISTRY:
        label, fn, _ = TOOL_REGISTRY[key_norm]
        return "exact", [(key_norm, label, fn)]

    # Exact keyword match first
    exact_kw = []
    for k, (label, fn, kws) in TOOL_REGISTRY.items():
        if q in kws:
            exact_kw.append((k, label, fn))
    if len(exact_kw) == 1:
        return "exact", exact_kw
    if len(exact_kw) > 1:
        return "multi", exact_kw

    # Substring match across keywords or label
    fuzzy = []
    for k, (label, fn, kws) in TOOL_REGISTRY.items():
        if q in label.lower() or any(q in kw for kw in kws):
            fuzzy.append((k, label, fn))
    if len(fuzzy) == 1:
        return "exact", fuzzy
    if len(fuzzy) > 1:
        return "multi", fuzzy
    return "none", []


def main():
    """Main entry loop for JORDI Diagnostic & Utility Toolbox."""
    set_window_title("JORDI All-in-One Toolbox | Created By: Jordi Si Kasep Soleh")
    # Automatically request Administrator privileges (Windows UAC) by default
    ensure_admin(script_path=None if is_frozen() else __file__)
    try:
        os.chdir(PROJECT_DIR)
    except OSError:
        pass

    try:
        while True:
            clear_screen()
            display_banner("ALL-IN-ONE DIAGNOSTIC & UTILITY TOOLBOX")
            _display_main_menu()

            choice = prompt_input("Select [1-25, R, T, D, 0] or keyword (e.g. 'excel', 'invoice', 'pdf')").lower()

            if choice in ("0", "exit", "quit", "q"):
                display_goodbye()
                break

            status, matches = resolve_command(choice)
            if status == "exact":
                key, label, action = matches[0]
                if not choice.isdigit() and choice not in ("r", "t", "d"):
                    print(f"{GREEN}{BOLD}[*]{RESET} {WHITE}Quick Match [{key.upper()}]:{RESET} {CYAN}{label}{RESET}")
                    time.sleep(0.45)
                action()
            elif status == "multi":
                print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Multiple tools match '{choice}':{RESET}")
                for k, label, _ in matches:
                    print(f"    {RED}{BOLD}[{k.upper():>2}]{RESET} {WHITE}{label}{RESET}")
                pick = prompt_input("\nSelect matching code (or Enter to cancel)").strip().lower()
                if pick:
                    st2, m2 = resolve_command(pick)
                    if st2 == "exact":
                        m2[0][2]()
            else:
                print(
                    f"{YELLOW}[!] No tool matches '{choice}'. "
                    f"Use 1-20, R, T, D, 0, or a keyword like 'drop', 'pdf', 'stego', 'pasfoto'.{RESET}"
                )
                time.sleep(1.1)
    except (KeyboardInterrupt, EOFError):
        print()
        display_goodbye()


if __name__ == "__main__":
    main()
