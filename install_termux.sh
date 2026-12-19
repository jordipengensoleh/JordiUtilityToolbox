#!/data/data/com.termux/files/usr/bin/bash
# ==============================================================================
# JORDI All-in-One Diagnostic & Utility Toolbox - Termux (Android) Setup Script
# Created By: Jordi Si Kasep Soleh
# ==============================================================================

set -e

echo "=================================================================="
echo "  JORDI DIAGNOSTIC TOOLBOX :: TERMUX (ANDROID) INSTALLER"
echo "  Created By : Jordi Si Kasep Soleh"
echo "=================================================================="
echo ""

echo "[1/4] Updating Termux package repositories..."
pkg update -y && pkg upgrade -y

echo ""
echo "[2/4] Installing Python, FFmpeg, Pillow, and system tools..."
pkg install -y python ffmpeg python-pillow inetutils || pkg install -y python ffmpeg python-pillow
pkg install -y python-psutil 2>/dev/null || echo "[!] python-psutil not in repo (built-in Android /proc fallback will be used)."

echo ""
echo "[3/4] Installing yt-dlp and pypdf via pip..."
python -m pip install --upgrade pip yt-dlp pypdf

echo ""
echo "[4/4] Setting up Android storage permission (/sdcard/Download access)..."
if command -v termux-setup-storage >/dev/null 2>&1; then
    termux-setup-storage || true
fi

echo ""
echo "=================================================================="
echo "  [+] Setup complete! Launch the toolbox anytime with:"
echo "      python toolbox.py"
echo "  [*] Optional: Install 'Termux:API' app + 'pkg install termux-api'"
echo "      to enable battery temperature, vibration & notifications."
echo "=================================================================="
