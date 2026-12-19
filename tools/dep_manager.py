#!/usr/bin/env python3
"""
[D] Dependency Manager & Package Installer Module
Created By: Jordi Si Kasep Soleh

Inspects optional packages and installs/updates them seamlessly on both
Windows (pip) and Android Termux (pkg + pip + termux-setup-storage).
"""

import importlib.util
import shutil
import subprocess
import sys
import time

from tools.ui import (
    BOLD,
    CYAN,
    GREEN,
    OPERATOR_NAME,
    RED,
    RESET,
    WHITE,
    YELLOW,
    clear_screen,
    display_banner,
    get_ffmpeg_path,
    is_frozen,
    is_termux,
    pause_and_return,
    prompt_input,
    render_table,
)

DEPENDENCIES = [
    ("Pillow", "PIL", "Img/EXIF/QR/Invoice/Stamp [7,12,14-19,22,24]"),
    ("psutil", "psutil", "SysMon/Netstat/Focus [4,10,11]"),
    ("yt-dlp", "yt_dlp", "Downloader/YT Subs [8,19]"),
    ("FFmpeg", "ffmpeg", "Video/Audio/GIF [7,8,14]"),
    ("pypdf", "pypdf", "PDF Pro/Stamp/Diff [7,17,22,23]"),
    ("openpyxl", "openpyxl", "Excel & CSV Wrangler [21]"),
    ("opencv-python-headless", "cv2", "Offline AI Portrait Pasfoto [19]"),
]


def _is_installed(pkg_name, import_name):
    if import_name == "ffmpeg":
        return get_ffmpeg_path() is not None
    return importlib.util.find_spec(import_name) is not None


def _run_cmd(cmd, label):
    """Execute an installer command and report result cleanly."""
    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}{label}:{RESET} {CYAN}{' '.join(cmd)}{RESET}\n")
    try:
        proc = subprocess.run(cmd)
        if proc.returncode == 0:
            print(f"\n{GREEN}{BOLD}[+]{RESET} {WHITE}Completed successfully!{RESET}")
            return True
        print(
            f"\n{RED}{BOLD}[!]{RESET} {YELLOW}Command exited with code {proc.returncode}. "
            f"Check output above.{RESET}"
        )
        return False
    except Exception as exc:
        print(f"\n{RED}{BOLD}[!]{RESET} {YELLOW}Execution failed: {exc}{RESET}")
        return False


def _install_packages(target_keys):
    """Install requested packages using Termux pkg/pip or Windows pip."""
    if is_frozen():
        print(
            f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Running in Standalone .EXE mode! "
            f"Core dependencies (Pillow, psutil, yt-dlp, FFmpeg, pypdf) are already bundled inside JORDI_Toolbox.exe.{RESET}\n"
        )
        pause_and_return()
        return

    if not target_keys:
        print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}All optional dependencies are already installed!{RESET}\n")
        pause_and_return()
        return

    termux_mode = is_termux() and shutil.which("pkg") is not None

    if termux_mode:
        pkg_map = {
            "Pillow": "python-pillow",
            "psutil": "python-psutil",
            "FFmpeg": "ffmpeg",
        }
        termux_pkgs = [pkg_map[k] for k in target_keys if k in pkg_map]
        pip_pkgs = [k for k in target_keys if k not in pkg_map]

        if termux_pkgs:
            _run_cmd(["pkg", "install", "-y", *termux_pkgs], "Installing Termux packages")
        if pip_pkgs:
            _run_cmd([sys.executable, "-m", "pip", "install", "--upgrade", *pip_pkgs], "Installing via pip")
    else:
        pip_names = ["imageio-ffmpeg" if k == "FFmpeg" else k for k in target_keys]
        _run_cmd(
            [sys.executable, "-m", "pip", "install", "--upgrade", *pip_names],
            "Installing via pip",
        )

    print()
    pause_and_return()


def _setup_termux_storage():
    """Run termux-setup-storage to grant Android /sdcard access."""
    if not shutil.which("termux-setup-storage"):
        print(f"{YELLOW}[!] 'termux-setup-storage' command is only available inside Termux.{RESET}\n")
        pause_and_return()
        return
    _run_cmd(["termux-setup-storage"], "Requesting Android storage permission")
    print()
    pause_and_return()


def run():
    """Interactive Dependency Manager menu."""
    footer = f"Managed by {OPERATOR_NAME}"

    try:
        while True:
            clear_screen()
            display_banner("TOOLBOX DEPENDENCY MANAGER")

            table_rows = []
            missing = []
            for pkg, mod, used_by in DEPENDENCIES:
                ok = _is_installed(pkg, mod)
                if not ok:
                    missing.append(pkg)
                status = "READY" if ok else "MISSING"
                color = f"{GREEN}{BOLD}" if ok else f"{RED}{BOLD}"
                table_rows.append(([pkg, used_by, status], color))

            render_table(
                "[ OPTIONAL PACKAGE STATUS ]",
                ["Package", "Used By Module", "Status"],
                table_rows,
                [14, 29, 9],
                border_color=CYAN,
                footer=footer,
            )

            ff_label = "Install / Upgrade FFmpeg (pkg)" if is_termux() else "Install / Upgrade FFmpeg (imageio-ffmpeg)"
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Install All Missing Packages ({len(missing)} missing){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Install / Upgrade Pillow (Image Compressor){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Install / Upgrade psutil (System Monitor){RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Install / Upgrade yt-dlp (Media Downloader){RESET}")
            print(f"  {RED}{BOLD}[5]{RESET} {WHITE}{ff_label}{RESET}")
            print(f"  {RED}{BOLD}[6]{RESET} {WHITE}Install / Upgrade pypdf (PDF Compressor & PDF Pro Suite){RESET}")
            print(f"  {RED}{BOLD}[7]{RESET} {WHITE}Optional: Install rembg (AI Portrait Background Remover [19]){RESET}")
            if is_termux():
                print(f"  {RED}{BOLD}[S]{RESET} {GREEN}Setup Android Storage (termux-setup-storage){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            prompt_lbl = "Select action [0-7, S]" if is_termux() else "Select action [0-7]"
            choice = prompt_input(prompt_lbl).lower()
            if choice == "1":
                _install_packages(missing)
            elif choice == "2":
                _install_packages(["Pillow"])
            elif choice == "3":
                _install_packages(["psutil"])
            elif choice == "4":
                _install_packages(["yt-dlp"])
            elif choice == "5":
                _install_packages(["FFmpeg"])
            elif choice == "6":
                _install_packages(["pypdf"])
            elif choice == "7":
                _install_packages(["rembg"])
            elif choice == "s" and is_termux():
                _setup_termux_storage()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
