#!/usr/bin/env python3
"""
[18] Cyber Secrets & Security Tools:
     - PNG Image Steganography (LSB + Optional Authenticated Encryption)
     - Saved Wi-Fi Password Viewer + Instant QR (Windows)
     - Password Data Breach / Leak Checker (HaveIBeenPwned k-Anonymity)
Created By: Jordi Si Kasep Soleh
"""

import getpass
import hashlib
import hmac
import os
import re
import secrets
import struct
import subprocess
import sys
import time
import urllib.request

try:
    from PIL import Image  # type: ignore

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

from tools.privacy_vault import _derive_keys, _keystream_chunk, _xor_bytes
from tools.quick_utils import (
    _escape_wifi_field,
    _prompt_and_save_qr_png,
    encode_qr_matrix,
    render_qr_terminal,
)
from tools.ui import (
    BOLD,
    CYAN,
    DEFAULT_HEADERS,
    GREEN,
    NO_WINDOW_FLAGS,
    OPERATOR_NAME,
    RED,
    RESET,
    WHITE,
    YELLOW,
    clear_screen,
    copy_to_clipboard,
    display_banner,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    render_table,
)

STEGO_MAGIC = b"JSTG"


def _clean_path(raw):
    return os.path.abspath(os.path.expanduser(raw.strip().strip('"').strip("'")))


def _prompt_secret(label):
    prompt = f"{RED}{BOLD}[>]{RESET} {WHITE}{BOLD}{label}{RESET} {CYAN}{BOLD}:{RESET} "
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return input(prompt).strip()


# ==============================================================================
# [1] PNG IMAGE STEGANOGRAPHY (LSB + OPTIONAL ENCRYPTION)
# ==============================================================================
def _encrypt_blob(plaintext_bytes, password):
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(password, salt)
    ks, _ = _keystream_chunk(enc_key, nonce, 0, len(plaintext_bytes))
    ct = _xor_bytes(plaintext_bytes, ks)
    tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
    return salt + nonce + ct + tag


def _decrypt_blob(blob, password):
    if len(blob) < 64:
        raise ValueError("Corrupted encrypted stego payload.")
    salt = blob[:16]
    nonce = blob[16:32]
    ct = blob[32:-32]
    tag = blob[-32:]
    enc_key, mac_key = _derive_keys(password, salt)
    expected = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, tag):
        raise ValueError("Wrong password or corrupted hidden message!")
    ks, _ = _keystream_chunk(enc_key, nonce, 0, len(ct))
    return _xor_bytes(ct, ks)


def stego_hide_message(src_img_path, dst_png_path, message, password=""):
    """Embed a UTF-8 secret message into the LSBs of an RGB image and save lossless PNG."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")

    raw_msg = message.encode("utf-8")
    if password:
        flags = 1
        payload = _encrypt_blob(raw_msg, password)
    else:
        flags = 0
        payload = raw_msg

    packet = STEGO_MAGIC + bytes([flags]) + struct.pack(">I", len(payload)) + payload

    with Image.open(src_img_path) as img:
        rgb = img.convert("RGB")
        w, h = rgb.size
        buf = bytearray(rgb.tobytes())

    needed_bits = len(packet) * 8
    if needed_bits > len(buf):
        max_bytes = (len(buf) // 8) - 16
        raise ValueError(
            f"Image too small for this message (capacity ~{max_bytes} bytes, needed {len(packet)} bytes)."
        )

    bit_pos = 0
    for byte_val in packet:
        for shift in range(7, -1, -1):
            bit = (byte_val >> shift) & 1
            buf[bit_pos] = (buf[bit_pos] & 0xFE) | bit
            bit_pos += 1

    out_img = Image.frombytes("RGB", (w, h), bytes(buf))
    out_img.save(dst_png_path, format="PNG")
    return len(raw_msg), (len(buf) // 8) - 9


def stego_reveal_message(stego_png_path, password=""):
    """Extract hidden UTF-8 message from a stego PNG image."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")

    with Image.open(stego_png_path) as img:
        rgb = img.convert("RGB")
        buf = rgb.tobytes()

    if len(buf) < 72:
        raise ValueError("Image does not contain a JORDI hidden message.")

    def _read_bytes(start_bit, count):
        out = bytearray(count)
        pos = start_bit
        for i in range(count):
            val = 0
            for _ in range(8):
                val = (val << 1) | (buf[pos] & 1)
                pos += 1
            out[i] = val
        return bytes(out)

    header = _read_bytes(0, 9)
    if header[:4] != STEGO_MAGIC:
        raise ValueError("No JORDI hidden message detected inside this image.")

    flags = header[4]
    payload_len = struct.unpack(">I", header[5:9])[0]
    if 72 + payload_len * 8 > len(buf):
        raise ValueError("Hidden message header is corrupted or truncated.")

    payload = _read_bytes(72, payload_len)
    if flags == 1:
        if not password:
            return None, True  # Signal caller that password is required
        raw = _decrypt_blob(payload, password)
    else:
        raw = payload

    return raw.decode("utf-8", errors="replace"), bool(flags == 1)


def _stego_ui():
    if not HAS_PILLOW:
        print(f"{YELLOW}[!] Pillow is required. Install via Menu [D].{RESET}\n")
        pause_and_return()
        return

    clear_screen()
    display_banner("CYBER SECRETS :: PNG IMAGE STEGANOGRAPHY")
    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Hide Secret Message Inside an Image (Output -> Lossless .PNG){RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Reveal Hidden Message from a Stego .PNG Image{RESET}")
    print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

    mode = prompt_input("Select mode [0-2]").strip()
    if mode == "1":
        raw = prompt_input("Cover image path (.png / .jpg)")
        if not raw or raw == "0":
            return
        src = _clean_path(raw)
        if not os.path.isfile(src):
            print(f"{RED}[!] Image not found.{RESET}\n")
            pause_and_return()
            return
        msg = prompt_input("Secret message to hide")
        if not msg:
            return
        pw = ""
        if prompt_yes_no("Encrypt hidden message with a password too?", default=True):
            pw = _prompt_secret("Set Secret Password")
            if not pw:
                return
        stem, _ = os.path.splitext(src)
        dst = f"{stem}_secret.png"
        try:
            nbytes, cap = stego_hide_message(src, dst, msg, password=pw)
            render_card(
                "[ SECRET MESSAGE EMBEDDED IN PNG ]",
                [
                    ("Output PNG", dst, f"{GREEN}{BOLD}"),
                    ("Message Size", f"{nbytes} bytes (Image max: {cap:,} B)", CYAN),
                    ("Encrypted", "YES (PBKDF2 + HMAC)" if pw else "NO (Plain LSB)", GREEN if pw else YELLOW),
                    ("Important", "Keep as .PNG! Do not re-save as JPG or send compressed via WA.", YELLOW),
                ],
                GREEN,
            )
        except Exception as exc:
            print(f"{RED}[!] Failed: {exc}{RESET}\n")
        pause_and_return()

    elif mode == "2":
        raw = prompt_input("Stego .PNG image path")
        if not raw or raw == "0":
            return
        src = _clean_path(raw)
        if not os.path.isfile(src):
            print(f"{RED}[!] Image not found.{RESET}\n")
            pause_and_return()
            return
        try:
            text, is_enc = stego_reveal_message(src, password="")
            if text is None and is_enc:
                pw = _prompt_secret("Hidden message is encrypted! Enter Password")
                text, is_enc = stego_reveal_message(src, password=pw)
            render_card(
                "[ HIDDEN MESSAGE REVEALED ]",
                [
                    ("Source Image", os.path.basename(src), CYAN),
                    ("Encrypted", "YES (Verified)" if is_enc else "NO", GREEN),
                    ("Secret Text", text, f"{GREEN}{BOLD}"),
                ],
                GREEN,
            )
            if prompt_yes_no("Copy revealed message to clipboard?", default=False):
                if copy_to_clipboard(text):
                    print(f"{GREEN}[+] Copied to clipboard!{RESET}\n")
        except Exception as exc:
            print(f"{RED}[!] Reveal failed: {exc}{RESET}\n")
        pause_and_return()


# ==============================================================================
# [2] SAVED WI-FI PASSWORD VIEWER + INSTANT QR (WINDOWS)
# ==============================================================================
def get_saved_wifi_profiles():
    """Return list of (ssid, password_or_dash) saved on Windows via netsh wlan."""
    if os.name != "nt":
        return None, "Saved Wi-Fi profile extraction is only supported on Windows."

    try:
        proc = subprocess.run(
            ["netsh", "wlan", "show", "profiles"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=NO_WINDOW_FLAGS,
        )
    except Exception as exc:
        return None, str(exc)

    if proc.returncode != 0:
        return None, proc.stderr.strip() or "WLAN AutoConfig service unavailable or no Wi-Fi adapter."

    profiles = []
    # Matches English ("All User Profile : X"), Indonesian ("Profil Semua Pengguna : X"), etc.
    for line in proc.stdout.splitlines():
        if ":" in line and any(
            kw in line.lower() for kw in ("user profile", "profil semua", "profil pengguna", "all user")
        ):
            ssid = line.split(":", 1)[1].strip()
            if ssid and ssid not in profiles:
                profiles.append(ssid)

    results = []
    for ssid in profiles:
        pw = "(Open / Protected)"
        try:
            p2 = subprocess.run(
                ["netsh", "wlan", "show", "profile", f"name={ssid}", "key=clear"],
                capture_output=True,
                text=True,
                timeout=6,
                creationflags=NO_WINDOW_FLAGS,
            )
            for ln in p2.stdout.splitlines():
                if ":" in ln and any(
                    kw in ln.lower() for kw in ("key content", "konten kunci", "isi kunci", "contenu de la")
                ):
                    pw = ln.split(":", 1)[1].strip()
                    break
        except Exception:
            pw = "(Error reading)"
        results.append((ssid, pw))
    return results, None


def _saved_wifi_ui():
    clear_screen()
    display_banner("CYBER SECRETS :: SAVED WI-FI PASSWORDS & QR")
    if os.name != "nt":
        print(
            f"{YELLOW}[!] Viewing saved system Wi-Fi passwords requires Windows (netsh wlan).\n"
            f"    On Android Termux, non-root apps cannot read /data/misc/wifi.{RESET}\n"
        )
        pause_and_return()
        return

    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Reading saved Windows Wi-Fi profiles...{RESET}")
    profiles, err = get_saved_wifi_profiles()
    if err:
        print(f"{RED}[!] {err}{RESET}\n")
        pause_and_return()
        return
    if not profiles:
        print(f"{YELLOW}[!] No saved Wi-Fi profiles found on this PC.{RESET}\n")
        pause_and_return()
        return

    rows = [
        ([str(i), ssid, pw], GREEN if not pw.startswith("(") else YELLOW)
        for i, (ssid, pw) in enumerate(profiles, 1)
    ]
    render_table(
        f"[ SAVED WI-FI NETWORKS ({len(profiles)} FOUND) ]",
        ["#", "Wi-Fi Name (SSID)", "Password"],
        rows,
        [3, 28, 27],
        border_color=CYAN,
        footer=f"Select # to generate QR Code | {OPERATOR_NAME}",
    )

    pick = prompt_input(f"Enter # [1-{len(profiles)}] for QR/Copy (or 0 to go back)").strip()
    if pick.isdigit() and 1 <= int(pick) <= len(profiles):
        ssid, pw = profiles[int(pick) - 1]
        is_open = pw.startswith("(")
        sec = "nopass" if is_open else "WPA"
        pw_val = "" if is_open else pw
        payload = f"WIFI:T:{sec};S:{_escape_wifi_field(ssid)};P:{_escape_wifi_field(pw_val)};;"
        matrix = encode_qr_matrix(payload)
        print(f"\n  {GREEN}{BOLD}[+]{RESET} {WHITE}SSID:{RESET} {CYAN}{ssid}{RESET}  |  {WHITE}Pass:{RESET} {YELLOW}{pw}{RESET}\n")
        print(render_qr_terminal(matrix))
        print()
        if not is_open and prompt_yes_no("Copy Wi-Fi password to clipboard?", default=False):
            if copy_to_clipboard(pw):
                print(f"{GREEN}[+] Password copied!{RESET}")
        _prompt_and_save_qr_png(payload, matrix, default_slug=f"wifi_{ssid}")
        pause_and_return()


# ==============================================================================
# [3] PASSWORD LEAK / DATA BREACH CHECKER (HAVEIBEENPWNED K-ANONYMITY)
# ==============================================================================
def check_password_breach(password):
    """
    Check password against HaveIBeenPwned Pwned Passwords API using k-Anonymity.
    ONLY the first 5 characters of SHA-1 are transmitted; password NEVER leaves device!
    Returns integer leak count (0 = not found in breaches).
    """
    sha1 = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = sha1[:5], sha1[5:]
    url = f"https://api.pwnedpasswords.com/range/{prefix}"
    headers = {
        "User-Agent": DEFAULT_HEADERS["User-Agent"],
        "Add-Padding": "true",
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        body = resp.read().decode("utf-8", errors="replace")

    for line in body.splitlines():
        if ":" not in line:
            continue
        suf, cnt = line.strip().split(":", 1)
        if suf.upper() == suffix:
            return int(cnt)
    return 0


def _breach_checker_ui():
    clear_screen()
    display_banner("CYBER SECRETS :: PASSWORD BREACH CHECKER")
    print(
        f"{CYAN}{BOLD}[*]{RESET} {WHITE}Privacy Guaranteed (k-Anonymity): Only the first 5 chars of SHA-1\n"
        f"    are sent to HaveIBeenPwned. Your actual password NEVER leaves this device.{RESET}\n"
    )
    pw = _prompt_secret("Enter password to check (hidden, Enter to cancel)")
    if not pw:
        return

    print(f"\n{CYAN}[*]{RESET} {WHITE}Querying HaveIBeenPwned k-Anonymity database...{RESET}")
    try:
        leaks = check_password_breach(pw)
        if leaks == 0:
            render_card(
                "[ BREACH CHECK :: CLEAN / SAFE ]",
                [
                    ("Result", "NOT FOUND IN KNOWN DATA BREACHES", f"{GREEN}{BOLD}"),
                    ("Leak Count", "0 times", GREEN),
                    ("Method", "SHA-1 k-Anonymity (5-char prefix)", CYAN),
                ],
                GREEN,
            )
        else:
            render_card(
                "[ BREACH CHECK :: COMPROMISED! ]",
                [
                    ("Result", "PASSWORD LEAKED IN DATA BREACHES!", f"{RED}{BOLD}"),
                    ("Seen Count", f"{leaks:,} times in hacker dumps!", f"{RED}{BOLD}"),
                    ("Advice", "Stop using this password immediately & generate a new one via [15]!", YELLOW),
                ],
                RED,
            )
    except Exception as exc:
        print(f"{RED}[!] Breach check failed (check internet): {exc}{RESET}\n")
    pause_and_return()


# ==============================================================================
# MODULE ENTRYPOINT
# ==============================================================================
def run():
    """Interactive Cyber Secrets hub."""
    try:
        while True:
            clear_screen()
            display_banner("CYBER SECRETS & SECURITY SUITE")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}PNG Image Steganography (Hide / Reveal Secret Message Inside Photo){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Saved Wi-Fi Password Viewer + Instant QR Code (Windows){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Password Leak / Data Breach Checker (HaveIBeenPwned k-Anonymity){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select secret tool [0-3]").lower()
            if choice == "1":
                _stego_ui()
            elif choice == "2":
                _saved_wifi_ui()
            elif choice == "3":
                _breach_checker_ui()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
