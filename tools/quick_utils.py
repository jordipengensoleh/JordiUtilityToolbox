#!/usr/bin/env python3
"""
[15] Quick Utilities: Password Fortress (Generator & Entropy Analyzer)
     and Spec-Compliant Terminal & PNG QR Code Generator
Created By: Jordi Si Kasep Soleh

Zero extra dependencies required for both Password Fortress and ISO/IEC 18004
QR Code generation (Versions 1-10); uses Pillow for optional PNG export.
"""

import base64
import json
import math
import os
import re
import secrets
import string
import subprocess
import sys
import time

if os.name == "nt":
    import msvcrt

try:
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

from tools.ui import (
    BOLD,
    CYAN,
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
    format_duration,
    get_downloads_dir,
    get_wib_timestamp,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_bar,
    render_card,
    trigger_alert,
)

# ==============================================================================
# PART 1: PASSWORD FORTRESS (GENERATOR & STRENGTH ANALYZER)
# ==============================================================================
PASSPHRASE_WORDS = (
    "alpha", "amber", "anchor", "apex", "arctic", "arrow", "atlas", "aurora",
    "badge", "bamboo", "beacon", "blade", "blaze", "breeze", "bridge", "bronze",
    "canyon", "carbon", "castle", "cedar", "cipher", "citadel", "cloud", "cobalt",
    "comet", "compass", "copper", "coral", "cosmic", "crater", "crimson", "crystal",
    "cyber", "delta", "desert", "diamond", "dragon", "drift", "dynamo", "eagle",
    "echo", "eclipse", "ember", "emerald", "enigma", "falcon", "fiber", "fjord",
    "flame", "flint", "forest", "forge", "frost", "fusion", "galaxy", "garuda",
    "glacier", "granite", "griffin", "harbor", "hawk", "helium", "horizon", "hydra",
    "indigo", "ion", "iron", "island", "ivory", "jade", "jaguar", "jasper",
    "jolt", "jungle", "kestrel", "kinetic", "krypton", "lagoon", "laser", "legend",
    "lotus", "lunar", "lynx", "magnet", "mantis", "marble", "matrix", "meadow",
    "mercury", "meteor", "mirage", "monarch", "nebula", "neon", "nexus", "nimbus",
    "nova", "obsidian", "ocean", "omega", "onyx", "optic", "orbit", "orchid",
    "orion", "osprey", "oxide", "panda", "panther", "pebble", "phoenix", "photon",
    "plasma", "prism", "pulse", "python", "quantum", "quartz", "radar", "raptor",
    "raven", "reef", "ridge", "river", "rocket", "ruby", "saber", "safari",
)

AMBIGUOUS_CHARS = set("0O1lI|`'\"")
COMMON_WEAK_TOKENS = (
    "password", "admin", "qwerty", "123456", "letmein", "welcome", "indonesia",
    "rahasia", "bismillah", "sayang", "anjing", "jordi", "000000", "111111",
)


def generate_password(length=16, use_upper=True, use_lower=True, use_digits=True, use_symbols=True, no_ambiguous=True):
    """Generate a cryptographically secure random password."""
    length = max(6, min(128, int(length)))
    pools = []
    if use_lower:
        pools.append([c for c in string.ascii_lowercase if not no_ambiguous or c not in AMBIGUOUS_CHARS])
    if use_upper:
        pools.append([c for c in string.ascii_uppercase if not no_ambiguous or c not in AMBIGUOUS_CHARS])
    if use_digits:
        pools.append([c for c in string.digits if not no_ambiguous or c not in AMBIGUOUS_CHARS])
    if use_symbols:
        sym = "!@#$%^&*()-_=+[]{}?"
        pools.append([c for c in sym if not no_ambiguous or c not in AMBIGUOUS_CHARS])

    if not pools:
        pools = [list(string.ascii_lowercase), list(string.digits)]

    combined = [c for p in pools for c in p]
    chars = [secrets.choice(p) for p in pools[:length]]
    while len(chars) < length:
        chars.append(secrets.choice(combined))

    rng = secrets.SystemRandom()
    rng.shuffle(chars)
    return "".join(chars)


def generate_passphrase(word_count=4, separator="-", add_number=True):
    """Generate a high-entropy memorable passphrase."""
    word_count = max(3, min(10, int(word_count)))
    chosen = [secrets.choice(PASSPHRASE_WORDS).capitalize() for _ in range(word_count)]
    if add_number:
        chosen.append(str(secrets.randbelow(900) + 100))
    return separator.join(chosen)


def _format_crack_time(seconds):
    if seconds < 1:
        return "Instant (< 1 second)"
    units = [
        (31_536_000 * 1_000_000_000, "billion years"),
        (31_536_000 * 1_000_000, "million years"),
        (31_536_000 * 1_000, "thousand years"),
        (31_536_000, "years"),
        (86_400 * 30, "months"),
        (86_400, "days"),
        (3_600, "hours"),
        (60, "minutes"),
        (1, "seconds"),
    ]
    for div, label in units:
        if seconds >= div:
            val = seconds / div
            if val >= 1000 and label == "billion years":
                return "> 1 trillion years (Unbreakable)"
            return f"~{val:.1f} {label}"
    return "< 1 second"


def analyze_password_strength(pw):
    """Analyze password entropy, weaknesses, score (0-100), rating, and crack time."""
    if not pw:
        return {
            "length": 0,
            "pool": 0,
            "entropy": 0.0,
            "score": 0,
            "rating": "EMPTY",
            "color": RED,
            "crack_time": "Instant",
            "tips": ["Enter a non-empty password."],
        }

    has_lower = any(c.islower() for c in pw)
    has_upper = any(c.isupper() for c in pw)
    has_digit = any(c.isdigit() for c in pw)
    has_symbol = any(not c.isalnum() for c in pw)

    pool = 0
    if has_lower:
        pool += 26
    if has_upper:
        pool += 26
    if has_digit:
        pool += 10
    if has_symbol:
        pool += 32
    pool = max(pool, 1)

    entropy = len(pw) * math.log2(pool)
    penalties = 0.0
    tips = []

    if len(pw) < 12:
        tips.append("Increase length to at least 12-16 characters.")
    if not (has_lower and has_upper):
        tips.append("Mix uppercase and lowercase letters.")
    if not has_digit:
        tips.append("Add numbers.")
    if not has_symbol:
        tips.append("Add special symbols (!@#$%^&*).")

    lower_pw = pw.lower()
    for weak in COMMON_WEAK_TOKENS:
        if weak in lower_pw:
            penalties += 22.0
            tips.append(f"Avoid common word/pattern ('{weak}').")
            break

    if re.search(r"(.)\1{2,}", pw):
        penalties += 12.0
        tips.append("Avoid repeated identical characters (e.g. 'aaa', '111').")

    # Detect short alphabetical/numerical runs (abcd, 1234, qwerty)
    runs = ("abcdefghijklmnopqrstuvwxyz", "0123456789", "qwertyuiop", "asdfghjkl", "zxcvbnm")
    for seq in runs:
        for i in range(len(seq) - 3):
            sub = seq[i : i + 4]
            if sub in lower_pw or sub[::-1] in lower_pw:
                penalties += 15.0
                tips.append("Avoid keyboard or sequential patterns (e.g. 1234, abcd, qwerty).")
                break
        else:
            continue
        break

    effective_entropy = max(0.0, entropy - penalties)
    score = int(max(0, min(100, (effective_entropy / 90.0) * 100)))

    # Offline fast-hash brute force estimate at 10^10 guesses/sec
    guesses = 2.0 ** min(effective_entropy, 120.0)
    crack_secs = guesses / 1e10
    crack_text = _format_crack_time(crack_secs)

    if effective_entropy < 30:
        rating, color = "VERY WEAK", RED
    elif effective_entropy < 48:
        rating, color = "WEAK", RED
    elif effective_entropy < 64:
        rating, color = "MODERATE", YELLOW
    elif effective_entropy < 82:
        rating, color = "STRONG", GREEN
    else:
        rating, color = "FORTRESS (ULTRA STRONG)", GREEN

    return {
        "length": len(pw),
        "pool": pool,
        "entropy": round(effective_entropy, 1),
        "score": score,
        "rating": rating,
        "color": color,
        "crack_time": crack_text,
        "tips": tips or ["Excellent password hygiene!"],
    }


def _password_fortress_ui():
    while True:
        clear_screen()
        display_banner("QUICK UTILS :: PASSWORD FORTRESS")
        print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Generate Strong Random Password (Cryptographic){RESET}")
        print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Generate Memorable Passphrase (e.g. Cyber-Panda-Nova-742){RESET}")
        print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Analyze Password Strength & Entropy{RESET}")
        print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

        ch = prompt_input("Select mode [0-3]").strip()
        if ch == "1":
            len_raw = prompt_input("Password length (8-128) [default=16]").strip()
            length = int(len_raw) if len_raw.isdigit() and 8 <= int(len_raw) <= 128 else 16
            use_sym = prompt_yes_no("Include symbols (!@#$...)?", default=True)
            no_amb = prompt_yes_no("Exclude ambiguous chars (0, O, 1, l, I)?", default=True)
            cnt_raw = prompt_input("How many passwords to generate? [1-5, default=1]").strip()
            count = int(cnt_raw) if cnt_raw.isdigit() and 1 <= int(cnt_raw) <= 5 else 1

            generated = [
                generate_password(length=length, use_symbols=use_sym, no_ambiguous=no_amb)
                for _ in range(count)
            ]
            analysis = analyze_password_strength(generated[0])
            rows = [(f"Password #{i + 1}", p, f"{GREEN}{BOLD}") for i, p in enumerate(generated)]
            rows.extend(
                [
                    ("Entropy", f"{analysis['entropy']} bits ({analysis['rating']})", analysis["color"]),
                    ("Est. Crack", analysis["crack_time"], CYAN),
                ]
            )
            render_card("[ GENERATED CRYPTOGRAPHIC PASSWORD(S) ]", rows, GREEN)
            if prompt_yes_no("Copy Password #1 to clipboard?", default=True):
                if copy_to_clipboard(generated[0]):
                    print(f"{GREEN}[+] Copied to clipboard!{RESET}\n")
                else:
                    print(f"{YELLOW}[!] Clipboard utility unavailable.{RESET}\n")
            pause_and_return()

        elif ch == "2":
            wc_raw = prompt_input("Word count (3-8) [default=4]").strip()
            wc = int(wc_raw) if wc_raw.isdigit() and 3 <= int(wc_raw) <= 8 else 4
            sep = prompt_input("Separator character [default='-']") or "-"
            add_num = prompt_yes_no("Append random 3-digit number?", default=True)
            phrase = generate_passphrase(word_count=wc, separator=sep, add_number=add_num)
            analysis = analyze_password_strength(phrase)
            render_card(
                "[ GENERATED MEMORABLE PASSPHRASE ]",
                [
                    ("Passphrase", phrase, f"{GREEN}{BOLD}"),
                    ("Entropy", f"{analysis['entropy']} bits ({analysis['rating']})", analysis["color"]),
                    ("Est. Crack", analysis["crack_time"], CYAN),
                ],
                GREEN,
            )
            if prompt_yes_no("Copy passphrase to clipboard?", default=True):
                if copy_to_clipboard(phrase):
                    print(f"{GREEN}[+] Copied to clipboard!{RESET}\n")
            pause_and_return()

        elif ch == "3":
            pw = prompt_input("Enter password to analyze (0 to cancel)")
            if not pw or pw == "0":
                continue
            res = analyze_password_strength(pw)
            print(f"\n  {CYAN}{BOLD}Strength Gauge:{RESET} {render_bar(res['score'], width=24)}")
            render_card(
                "[ PASSWORD STRENGTH ANALYSIS ]",
                [
                    ("Rating", res["rating"], f"{res['color']}{BOLD}"),
                    ("Length / Pool", f"{res['length']} chars | {res['pool']} charset size", WHITE),
                    ("Entropy", f"{res['entropy']} bits", CYAN),
                    ("Crack Time", f"{res['crack_time']} (@ 10B guesses/s)", WHITE),
                    ("Advice", " ".join(res["tips"]), YELLOW if res["score"] < 70 else GREEN),
                ],
                res["color"],
            )
            pause_and_return()
        elif ch in ("0", "back", "exit"):
            return


# ==============================================================================
# PART 2: SPEC-COMPLIANT PURE-PYTHON QR CODE ENCODER (ISO/IEC 18004, V1-V10)
# ==============================================================================
# Galois Field GF(256) with primitive polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11D)
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a, b):
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(degree):
    poly = [1]
    for i in range(degree):
        next_poly = [0] * (len(poly) + 1)
        factor = _GF_EXP[i]
        for j, coef in enumerate(poly):
            next_poly[j] ^= coef
            next_poly[j + 1] ^= _gf_mul(coef, factor)
        poly = next_poly
    return poly


def _rs_compute_ec(data_bytes, ec_count):
    gen = _rs_generator_poly(ec_count)
    buf = list(data_bytes) + [0] * ec_count
    for i in range(len(data_bytes)):
        coef = buf[i]
        if coef != 0:
            for j in range(1, len(gen)):
                buf[i + j] ^= _gf_mul(gen[j], coef)
    return bytes(buf[len(data_bytes) :])


# ISO/IEC 18004 table for Error Correction Level L (ec_bits = 0b01, ~7% recovery)
# version: (total_data_codewords, ec_codewords_per_block, ((num_blocks, data_cw_per_block), ...))
_QR_L_SPEC = {
    1: (19, 7, ((1, 19),)),
    2: (34, 10, ((1, 34),)),
    3: (55, 15, ((1, 55),)),
    4: (80, 20, ((1, 80),)),
    5: (108, 26, ((1, 108),)),
    6: (136, 18, ((2, 68),)),
    7: (156, 20, ((2, 78),)),
    8: (194, 24, ((2, 97),)),
    9: (232, 30, ((2, 116),)),
    10: (274, 18, ((2, 68), (2, 69))),
}

# ISO/IEC 18004 table for Error Correction Level H (ec_bits = 0b10, ~30% recovery - ideal for center logos!)
_QR_H_SPEC = {
    1: (9, 17, ((1, 9),)),
    2: (16, 28, ((1, 16),)),
    3: (26, 22, ((2, 13),)),
    4: (36, 16, ((4, 9),)),
    5: (46, 22, ((2, 11), (2, 12))),
    6: (60, 28, ((4, 15),)),
    7: (66, 26, ((4, 13), (1, 14))),
    8: (86, 26, ((4, 14), (2, 15))),
    9: (100, 24, ((4, 12), (4, 13))),
    10: (122, 28, ((6, 15), (2, 16))),
}

# Alignment pattern center coordinates for Versions 1-10
_QR_ALIGN_POS = {
    1: (),
    2: (6, 18),
    3: (6, 22),
    4: (6, 26),
    5: (6, 30),
    6: (6, 34),
    7: (6, 22, 38),
    8: (6, 24, 42),
    9: (6, 26, 46),
    10: (6, 28, 50),
}


def _bch_format_bits(ec_bits, mask):
    data = (ec_bits << 3) | mask
    rem = data << 10
    for i in range(4, -1, -1):
        if rem & (1 << (i + 10)):
            rem ^= 0x537 << i
    return ((data << 10) | rem) ^ 0x5412


def _bch_version_bits(version):
    rem = version << 12
    for i in range(5, -1, -1):
        if rem & (1 << (i + 12)):
            rem ^= 0x1F25 << i
    return (version << 12) | rem


def _mask_predicate(mask_id, r, c):
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask_id == 5:
        return ((r * c) % 2 + (r * c) % 3) == 0
    if mask_id == 6:
        return (((r * c) % 2 + (r * c) % 3) % 2) == 0
    return (((r + c) % 2 + (r * c) % 3) % 2) == 0


def _score_penalty(grid):
    size = len(grid)
    penalty = 0

    # Rule 1: 5+ consecutive same-color modules in row/col
    for line in grid:
        run = 1
        for i in range(1, size):
            if line[i] == line[i - 1]:
                run += 1
            else:
                if run >= 5:
                    penalty += 3 + (run - 5)
                run = 1
        if run >= 5:
            penalty += 3 + (run - 5)
    for c in range(size):
        run = 1
        for r in range(1, size):
            if grid[r][c] == grid[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    penalty += 3 + (run - 5)
                run = 1
        if run >= 5:
            penalty += 3 + (run - 5)

    # Rule 2: 2x2 same-color blocks
    for r in range(size - 1):
        for c in range(size - 1):
            v = grid[r][c]
            if v == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1]:
                penalty += 3

    # Rule 3: Finder-like 1:1:3:1:1 patterns
    pat1 = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
    pat2 = [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1]
    for r in range(size):
        for c in range(size - 10):
            seg = grid[r][c : c + 11]
            if seg == pat1 or seg == pat2:
                penalty += 40
    for c in range(size):
        for r in range(size - 10):
            seg = [grid[r + k][c] for k in range(11)]
            if seg == pat1 or seg == pat2:
                penalty += 40

    # Rule 4: Dark/light balance
    dark = sum(sum(row) for row in grid)
    total = size * size
    pct_diff = abs((dark * 100.0 / total) - 50.0)
    penalty += int(pct_diff // 5) * 10
    return penalty


def encode_qr_matrix(text, ecc="L"):
    """
    Encode UTF-8 text into a 2D QR 0-1 matrix (1=dark, 0=light).
    Supports ECC Level 'L' (up to 271 bytes) and Level 'H' (30% recovery for center logos, up to 119 bytes).
    """
    payload = text.encode("utf-8")
    ecc_u = str(ecc).upper()
    if ecc_u == "H":
        spec_table, ec_bits = _QR_H_SPEC, 0b10
    else:
        spec_table, ec_bits = _QR_L_SPEC, 0b01

    # Select smallest Version (1-10) that fits payload in Byte Mode
    version = None
    for v in range(1, 11):
        total_data_cw = spec_table[v][0]
        count_bits = 8 if v <= 9 else 16
        avail_bits = total_data_cw * 8
        needed_bits = 4 + count_bits + (len(payload) * 8)
        if needed_bits <= avail_bits:
            version = v
            break

    # If ECC-H didn't fit in V10 (payload > 119B), fall back cleanly to ECC-L
    if version is None and ecc_u == "H":
        spec_table, ec_bits = _QR_L_SPEC, 0b01
        for v in range(1, 11):
            total_data_cw = spec_table[v][0]
            count_bits = 8 if v <= 9 else 16
            if 4 + count_bits + (len(payload) * 8) <= total_data_cw * 8:
                version = v
                break

    if version is None:
        # Optional fallback to third-party `qrcode` if installed
        try:
            import qrcode  # type: ignore

            qr = qrcode.QRCode(border=0)
            qr.add_data(text)
            qr.make(fit=True)
            return [[1 if cell else 0 for cell in row] for row in qr.get_matrix()]
        except ImportError:
            raise ValueError(
                f"Payload too long ({len(payload)} bytes; built-in encoder supports up to 271 bytes)."
            )

    total_data_cw, ec_per_blk, groups = spec_table[version]
    count_bits = 8 if version <= 9 else 16

    # 1. Build data bit stream: Mode (0100) + Length + Payload + Terminator + Padding
    bits = []

    def _append_bits(val, nbits):
        for shift in range(nbits - 1, -1, -1):
            bits.append((val >> shift) & 1)

    _append_bits(0b0100, 4)
    _append_bits(len(payload), count_bits)
    for b in payload:
        _append_bits(b, 8)

    max_bits = total_data_cw * 8
    terminator = min(4, max_bits - len(bits))
    bits.extend([0] * terminator)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_cw = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for b in bits[i : i + 8]:
            byte_val = (byte_val << 1) | b
        data_cw.append(byte_val)

    pad_cycle = (0xEC, 0x11)
    p_idx = 0
    while len(data_cw) < total_data_cw:
        data_cw.append(pad_cycle[p_idx % 2])
        p_idx += 1

    # 2. Split into blocks, compute Reed-Solomon EC, and interleave
    data_blocks = []
    ec_blocks = []
    offset = 0
    for num_blocks, blk_len in groups:
        for _ in range(num_blocks):
            blk = bytes(data_cw[offset : offset + blk_len])
            offset += blk_len
            data_blocks.append(blk)
            ec_blocks.append(_rs_compute_ec(blk, ec_per_blk))

    interleaved = []
    max_data_len = max(len(b) for b in data_blocks)
    for i in range(max_data_len):
        for b in data_blocks:
            if i < len(b):
                interleaved.append(b[i])
    for i in range(ec_per_blk):
        for eb in ec_blocks:
            interleaved.append(eb[i])

    # 3. Initialize module grid & function mask
    size = 4 * version + 17
    base_grid = [[0] * size for _ in range(size)]
    is_func = [[False] * size for _ in range(size)]

    def _set_func(r, c, val):
        if 0 <= r < size and 0 <= c < size:
            base_grid[r][c] = 1 if val else 0
            is_func[r][c] = True

    # Finder patterns + 1-module white separator
    def _draw_finder(top, left):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = (
                        dr in (0, 6)
                        or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                else:
                    dark = False
                _set_func(r, c, dark)

    _draw_finder(0, 0)
    _draw_finder(0, size - 7)
    _draw_finder(size - 7, 0)

    # Timing patterns
    for i in range(8, size - 8):
        _set_func(6, i, (i % 2) == 0)
        _set_func(i, 6, (i % 2) == 0)

    # Alignment patterns
    centers = _QR_ALIGN_POS[version]
    for r_c in centers:
        for c_c in centers:
            if is_func[r_c][c_c]:
                continue  # Overlaps finder pattern
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    _set_func(r_c + dr, c_c + dc, dark)

    # Reserve Format Info areas + Dark Module
    for i in range(9):
        if i != 6:
            _set_func(8, i, 0)
            _set_func(i, 8, 0)
    for i in range(8):
        _set_func(8, size - 1 - i, 0)
    for i in range(7):
        _set_func(size - 1 - i, 8, 0)
    _set_func(4 * version + 9, 8, 1)  # Always-dark module

    # Version Info blocks (Versions 7-10)
    if version >= 7:
        vbits = _bch_version_bits(version)
        for i in range(18):
            bit = (vbits >> i) & 1
            a = size - 11 + (i % 3)
            b = i // 3
            _set_func(a, b, bit)
            _set_func(b, a, bit)

    # 4. Place data + EC bits in upward/downward zigzag columns
    bit_stream = []
    for byte_val in interleaved:
        for shift in range(7, -1, -1):
            bit_stream.append((byte_val >> shift) & 1)

    b_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1  # Skip vertical timing column
        rows_iter = range(size - 1, -1, -1) if upward else range(size)
        for row in rows_iter:
            for c_off in (0, -1):
                c = col + c_off
                if not is_func[row][c]:
                    val = bit_stream[b_idx] if b_idx < len(bit_stream) else 0
                    base_grid[row][c] = val
                    b_idx += 1
        upward = not upward
        col -= 2

    # 5. Evaluate all 8 masks and choose lowest penalty score
    best_grid = None
    best_score = None

    for mask_id in range(8):
        cand = [row[:] for row in base_grid]
        for r in range(size):
            for c in range(size):
                if not is_func[r][c] and _mask_predicate(mask_id, r, c):
                    cand[r][c] ^= 1

        # Write 15-bit Format Info (Level L = 0b01 or Level H = 0b10)
        fbits = _bch_format_bits(ec_bits, mask_id)
        # Top-left copy (MSB bit 14 -> LSB bit 0)
        tl_coords = [
            (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
            (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8),
        ]
        # Split copy (bottom-left MSB 14..8, top-right 7..0)
        br_coords = [
            (size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8),
            (size - 5, 8), (size - 6, 8), (size - 7, 8),
            (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5),
            (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1),
        ]
        for idx in range(15):
            bit = (fbits >> (14 - idx)) & 1
            r1, c1 = tl_coords[idx]
            r2, c2 = br_coords[idx]
            cand[r1][c1] = bit
            cand[r2][c2] = bit

        score = _score_penalty(cand)
        if best_score is None or score < best_score:
            best_score = score
            best_grid = cand

    return best_grid


def render_qr_terminal(matrix, quiet=2):
    """Render scannable compact QR code using Unicode half-blocks with high contrast."""
    size = len(matrix)
    padded_w = size + 2 * quiet
    padded = [[0] * padded_w for _ in range(quiet)]
    for row in matrix:
        padded.append([0] * quiet + list(row) + [0] * quiet)
    padded.extend([[0] * padded_w for _ in range(quiet)])

    # Ensure even height for vertical half-block pairing
    if len(padded) % 2 == 1:
        padded.append([0] * padded_w)

    # Check if stdout supports UTF-8 half-block characters
    enc = (getattr(sys.stdout, "encoding", "") or "").lower()
    use_unicode = "utf" in enc

    lines = []
    if use_unicode:
        # Black foreground (30) on Bright White background (107):
        # 1 = dark module (fg), 0 = light module (bg)
        for r in range(0, len(padded), 2):
            top = padded[r]
            bot = padded[r + 1]
            chars = []
            for t, b in zip(top, bot):
                if t and b:
                    chars.append("\u2588")  # Full block
                elif t and not b:
                    chars.append("\u2580")  # Upper half
                elif not t and b:
                    chars.append("\u2584")  # Lower half
                else:
                    chars.append(" ")
            lines.append("  \033[30;107m" + "".join(chars) + RESET)
    else:
        for row in padded:
            line = "".join("##" if cell else "  " for cell in row)
            lines.append("  \033[30;107m" + line + RESET)

    return "\n".join(lines)


def _parse_hex_rgb(hex_str, fallback=(0, 0, 0)):
    s = str(hex_str).strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    return fallback


def _load_qr_font(size_px):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/system/fonts/Roboto-Bold.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size_px)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size_px)
    except TypeError:
        return ImageFont.load_default()


def save_qr_png(matrix, out_path, scale=10, quiet=4):
    """Save crisp high-resolution classic black/white QR code PNG using Pillow."""
    return save_styled_qr_png(
        matrix,
        out_path,
        fg_color="#000000",
        bg_color="#FFFFFF",
        style="square",
        caption="",
        logo_path=None,
        scale=scale,
        quiet=quiet,
    )


def save_styled_qr_png(
    matrix,
    out_path,
    fg_color="#000000",
    bg_color="#FFFFFF",
    style="square",
    caption="",
    logo_path=None,
    scale=14,
    quiet=4,
):
    """
    Save a high-resolution custom-styled QR code PNG:
    - fg_color / bg_color: hex strings like '#000000', '#00E5FF'
    - style: 'square' | 'rounded' | 'dots' (finder corners stay sharp for instant scanning)
    - caption: optional centered text label rendered neatly below the QR code
    - logo_path: optional image file embedded cleanly in the center (use ECC-H matrix!)
    """
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")

    fg = _parse_hex_rgb(fg_color, (0, 0, 0))
    bg = _parse_hex_rgb(bg_color, (255, 255, 255))

    size = len(matrix)
    qr_px = (size + 2 * quiet) * scale
    caption_clean = str(caption or "").strip()
    extra_h = max(44, int(scale * 3.4)) if caption_clean else 0

    img = Image.new("RGB", (qr_px, qr_px + extra_h), bg)
    draw = ImageDraw.Draw(img)

    def _in_finder(r, c):
        return (
            (r < 7 and c < 7)
            or (r < 7 and c >= size - 7)
            or (r >= size - 7 and c < 7)
        )

    pad_dot = max(1, scale // 10)
    rad = max(2, scale // 3)

    for r in range(size):
        for c in range(size):
            if not matrix[r][c]:
                continue
            x0 = (c + quiet) * scale
            y0 = (r + quiet) * scale
            x1 = x0 + scale - 1
            y1 = y0 + scale - 1

            if style == "dots" and not _in_finder(r, c):
                draw.ellipse([x0 + pad_dot, y0 + pad_dot, x1 - pad_dot, y1 - pad_dot], fill=fg)
            elif style == "rounded" and not _in_finder(r, c):
                draw.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=fg)
            else:
                draw.rectangle([x0, y0, x1, y1], fill=fg)

    # Optional center logo with clean quiet badge
    if logo_path and os.path.isfile(logo_path):
        try:
            with Image.open(logo_path) as lg:
                lg = lg.convert("RGBA")
                max_logo = max(28, int((size * scale) * 0.21))
                lg.thumbnail((max_logo, max_logo), Image.Resampling.LANCZOS)
                lw, lh = lg.size
                pad_b = max(6, scale // 2)
                bx0 = (qr_px - lw) // 2 - pad_b
                by0 = (qr_px - lh) // 2 - pad_b
                bx1 = bx0 + lw + 2 * pad_b
                by1 = by0 + lh + 2 * pad_b
                draw.rounded_rectangle([bx0, by0, bx1, by1], radius=max(6, pad_b), fill=bg)
                img.paste(lg, ((qr_px - lw) // 2, (qr_px - lh) // 2), mask=lg.split()[-1])
        except Exception:
            pass

    # Optional bottom caption
    if caption_clean:
        font_sz = max(16, int(scale * 1.65))
        font = _load_qr_font(font_sz)
        bbox = draw.textbbox((0, 0), caption_clean, font=font)
        tw = bbox[2] - bbox[0]
        if tw > qr_px - 24 and font_sz > 12:
            font_sz = max(12, int(font_sz * (qr_px - 24) / max(1, tw)))
            font = _load_qr_font(font_sz)
            bbox = draw.textbbox((0, 0), caption_clean, font=font)
            tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = (qr_px - tw) // 2
        ty = qr_px + max(2, (extra_h - th) // 2 - scale // 2)
        draw.text((tx, ty), caption_clean, font=font, fill=fg)

    img.save(out_path, format="PNG")
    return out_path


def _escape_wifi_field(val):
    return re.sub(r'([\\;,:"])', r"\\\1", val)


# ==============================================================================
# PART 3: WINDOWS TEMPORARY GUEST WI-FI HOTSPOT + QR AUTO-OFF
# ==============================================================================
_PS_WINRT_PREAMBLE = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
$asTaskAction = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'
})[0]
function Await-Op($op, $resultType) {
    $t = $asTaskGeneric.MakeGenericMethod($resultType).Invoke($null, @($op))
    $t.Wait(-1) | Out-Null
    return $t.Result
}
function Await-Act($act) {
    $t = $asTaskAction.Invoke($null, @($act))
    $t.Wait(-1) | Out-Null
}
$profile = [Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime]::GetInternetConnectionProfile()
if (-not $profile) {
    @{ ok = $false; error = 'No active internet connection profile found (connect to Wi-Fi or Ethernet first).' } | ConvertTo-Json -Compress
    exit 0
}
$mgr = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]::CreateFromConnectionProfile($profile)
"""


def _run_hotspot_ps(body, extra_env=None, timeout=25):
    """Execute a WinRT PowerShell snippet via UTF-16LE EncodedCommand and return JSON dict."""
    if os.name != "nt":
        return {"ok": False, "error": "Windows Mobile Hotspot control is only available on Windows 10/11."}
    script = _PS_WINRT_PREAMBLE + "\n" + body
    b64 = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-EncodedCommand", b64],
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
            creationflags=NO_WINDOW_FLAGS,
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    raw_out = (proc.stdout or "").strip()
    if raw_out:
        last_line = raw_out.splitlines()[-1].strip()
        try:
            return json.loads(last_line)
        except json.JSONDecodeError:
            pass
    err = (proc.stderr or raw_out or f"PowerShell exited with code {proc.returncode}").strip()
    return {"ok": False, "error": err[:240]}


def get_windows_hotspot_info():
    """Read current Windows Mobile Hotspot state, SSID, passphrase, and client count."""
    body = r"""
try {
    $cfg = $mgr.GetCurrentAccessPointConfiguration()
    @{
        ok = $true
        state = [string]$mgr.TetheringOperationalState
        ssid = [string]$cfg.Ssid
        passphrase = [string]$cfg.Passphrase
        clients = [int]$mgr.ClientCount
        max_clients = [int]$mgr.MaxClientCount
    } | ConvertTo-Json -Compress
} catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
"""
    return _run_hotspot_ps(body)


def configure_windows_hotspot(ssid, passphrase):
    """Update Windows Mobile Hotspot SSID and passphrase safely via env vars."""
    body = r"""
try {
    $cfg = $mgr.GetCurrentAccessPointConfiguration()
    $cfg.Ssid = $env:JORDI_HS_SSID
    $cfg.Passphrase = $env:JORDI_HS_PASS
    Await-Act ($mgr.ConfigureAccessPointAsync($cfg))
    @{ ok = $true } | ConvertTo-Json -Compress
} catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
"""
    return _run_hotspot_ps(
        body,
        extra_env={"JORDI_HS_SSID": str(ssid), "JORDI_HS_PASS": str(passphrase)},
    )


def set_windows_hotspot_state(enable=True):
    """Start or stop Windows Mobile Hotspot and return result dict."""
    action = "StartTetheringAsync" if enable else "StopTetheringAsync"
    body = rf"""
try {{
    $resType = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]
    $res = Await-Op ($mgr.{action}()) $resType
    @{{
        ok = ($res.Status.ToString() -eq 'Success')
        status = [string]$res.Status
        detail = [string]$res.AdditionalErrorMessage
        state = [string]$mgr.TetheringOperationalState
    }} | ConvertTo-Json -Compress
}} catch {{
    @{{ ok = $false; error = $_.Exception.Message }} | ConvertTo-Json -Compress
}}
"""
    return _run_hotspot_ps(body, timeout=30)


def parse_duration_seconds(raw_text):
    """
    Parse duration like '5m', '10m', '90s', '1h', '1h30m', or bare '5' (minutes).
    Returns integer seconds clamped safely between 10s and 12h.
    """
    text = str(raw_text).strip().lower().replace(" ", "")
    if not text:
        raise ValueError("Duration cannot be empty.")

    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        secs = int(round(float(text) * 60))
    else:
        tokens = re.findall(r"(\d+(?:\.\d+)?)(h|hr|hrs|hour|hours|m|min|mins|minute|minutes|s|sec|secs|second|seconds)", text)
        reconstructed = "".join(a + b for a, b in tokens)
        if not tokens or reconstructed != text:
            raise ValueError(f"Invalid duration '{raw_text}'. Examples: 5m, 10m, 90s, 1h30m.")
        secs = 0
        for num_s, unit in tokens:
            val = float(num_s)
            if unit.startswith("h"):
                secs += int(round(val * 3600))
            elif unit.startswith("m"):
                secs += int(round(val * 60))
            else:
                secs += int(round(val))

    if secs < 10 or secs > 43200:
        raise ValueError("Duration must be between 10 seconds (10s) and 12 hours (12h).")
    return secs


def _fmt_mmss(seconds):
    total = max(0, int(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _windows_temp_hotspot_qr_ui():
    """Start a timed Windows Mobile Hotspot with scannable QR and guaranteed auto-off."""
    clear_screen()
    display_banner("WINDOWS TEMPORARY HOTSPOT + QR AUTO-OFF")

    if os.name != "nt":
        print(
            f"{YELLOW}[!] Automatic Mobile Hotspot control requires Windows 10/11.\n"
            f"    On Android/Linux, use Menu [2] -> Static Wi-Fi QR Code instead.{RESET}\n"
        )
        pause_and_return()
        return

    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Inspecting Windows Mobile Hotspot adapter...{RESET}")
    info = get_windows_hotspot_info()
    if not info.get("ok"):
        render_card(
            "[ HOTSPOT UNAVAILABLE ]",
            [
                ("Status", "CANNOT ACCESS MOBILE HOTSPOT", f"{RED}{BOLD}"),
                ("Reason", info.get("error", "Unknown error"), YELLOW),
                ("Tip", "Ensure Wi-Fi adapter is enabled and PC is connected to internet.", WHITE),
            ],
            RED,
        )
        pause_and_return()
        return

    orig_ssid = info["ssid"]
    orig_pass = info["passphrase"]
    orig_state = info["state"]
    max_clients = info.get("max_clients", 8)

    render_card(
        "[ CURRENT WINDOWS MOBILE HOTSPOT ]",
        [
            ("Current State", orig_state.upper(), GREEN if orig_state == "On" else CYAN),
            ("Default SSID", orig_ssid, WHITE),
            ("Max Guests", f"{max_clients} devices", WHITE),
        ],
        CYAN,
    )

    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Use Current Windows Hotspot SSID & Password (Fastest){RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Generate Temporary Guest SSID & Random Password (Auto-Restores){RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Custom Temporary SSID & Password (Auto-Restores){RESET}")
    print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Cancel{RESET}\n")

    cred_mode = prompt_input("Select Hotspot credentials [0-3, default=1]").strip() or "1"
    if cred_mode in ("0", "back", "exit"):
        return

    modified_creds = False
    if cred_mode == "1":
        active_ssid, active_pass = orig_ssid, orig_pass
    elif cred_mode == "2":
        tag = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(4))
        active_ssid = f"JORDI-GUEST-{tag}"
        active_pass = generate_password(length=10, use_symbols=False, no_ambiguous=True)
        modified_creds = True
    elif cred_mode == "3":
        active_ssid = prompt_input("Guest Wi-Fi Name (SSID)")
        if not active_ssid:
            return
        active_pass = prompt_input("Guest Password (8-63 characters)")
        if not (8 <= len(active_pass) <= 63):
            print(f"{RED}[!] WPA2 Hotspot password must be between 8 and 63 characters.{RESET}\n")
            pause_and_return()
            return
        modified_creds = True
    else:
        return

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Choose Auto-Off Duration (Hotspot turns OFF automatically when time ends):{RESET}")
    print(
        f"  {RED}[1]{RESET} 5 Minutes   {RED}[2]{RESET} 10 Minutes   "
        f"{RED}[3]{RESET} 15 Minutes   {RED}[4]{RESET} 30 Minutes   {RED}[5]{RESET} Custom"
    )
    dur_ch = prompt_input("Select duration [1-5, default=1]").strip() or "1"
    preset_secs = {"1": 300, "2": 600, "3": 900, "4": 1800}
    if dur_ch in preset_secs:
        duration_secs = preset_secs[dur_ch]
    elif dur_ch == "5":
        raw_dur = prompt_input("Custom duration (e.g. 2m, 7m, 90s, 1h)")
        try:
            duration_secs = parse_duration_seconds(raw_dur)
        except ValueError as exc:
            print(f"{RED}[!] {exc}{RESET}\n")
            pause_and_return()
            return
    else:
        return

    # Apply temporary credentials if requested (must stop first if already running)
    if modified_creds:
        if orig_state == "On":
            print(f"{CYAN}[*]{RESET} {WHITE}Stopping existing hotspot to apply temporary guest credentials...{RESET}")
            set_windows_hotspot_state(enable=False)
            time.sleep(0.8)
        print(f"{CYAN}[*]{RESET} {WHITE}Configuring temporary SSID '{active_ssid}'...{RESET}")
        cfg_res = configure_windows_hotspot(active_ssid, active_pass)
        if not cfg_res.get("ok"):
            print(f"{RED}[!] Failed to configure Hotspot: {cfg_res.get('error')}{RESET}\n")
            pause_and_return()
            return

    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Starting Windows Mobile Hotspot...{RESET}")
    start_res = set_windows_hotspot_state(enable=True)
    if not start_res.get("ok"):
        err_detail = start_res.get("detail") or start_res.get("error") or start_res.get("status")
        print(f"{RED}[!] Could not start Mobile Hotspot: {err_detail}{RESET}")
        if modified_creds:
            configure_windows_hotspot(orig_ssid, orig_pass)
        print()
        pause_and_return()
        return

    wifi_payload = f"WIFI:T:WPA;S:{_escape_wifi_field(active_ssid)};P:{_escape_wifi_field(active_pass)};;"
    matrix = encode_qr_matrix(wifi_payload)

    started_at = time.monotonic()
    end_time = started_at + duration_secs
    last_poll = 0.0
    clients_now = 0
    peak_clients = 0
    stopped_reason = "AUTO-OFF TIMER EXPIRED"
    png_saved_note = ""

    try:
        clear_screen()
        display_banner("GUEST WI-FI HOTSPOT ACTIVE (AUTO-OFF)")
        print(
            f"  {GREEN}{BOLD}[LIVE]{RESET} {WHITE}SSID:{RESET} {CYAN}{BOLD}{active_ssid}{RESET}  |  "
            f"{WHITE}Pass:{RESET} {YELLOW}{BOLD}{active_pass}{RESET}"
        )
        print(f"  {CYAN}{BOLD}[SCAN]{RESET} {WHITE}Point guest phone camera at the QR Code below to connect:{RESET}\n")
        print(render_qr_terminal(matrix))
        print(
            f"\n  {WHITE}Controls:{RESET} {GREEN}[+]{RESET} Extend +5 min   "
            f"{CYAN}[S]{RESET} Save QR PNG   {RED}[Q / Ctrl+C]{RESET} Stop Hotspot Now\n"
        )

        while True:
            now = time.monotonic()
            remaining = end_time - now
            if remaining <= 0:
                break

            # Poll connected client count every 5 seconds
            if now - last_poll >= 5.0:
                poll = get_windows_hotspot_info()
                if poll.get("ok"):
                    clients_now = poll.get("clients", clients_now)
                    peak_clients = max(peak_clients, clients_now)
                    if poll.get("state") == "Off":
                        stopped_reason = "TURNED OFF EXTERNALLY"
                        break
                last_poll = now

            t_col = RED if remaining <= 30 else (YELLOW if remaining <= 60 else GREEN)
            status_line = (
                f"\r  {t_col}{BOLD}[TIME LEFT: {_fmt_mmss(remaining)}]{RESET}  "
                f"{CYAN}Guests Connected: {WHITE}{BOLD}{clients_now}/{max_clients}{RESET}"
                f"{png_saved_note}      "
            )
            sys.stdout.write(status_line)
            sys.stdout.flush()

            # Responsive 0.15s input polling loop (total ~0.5s tick)
            tick_end = min(end_time, time.monotonic() + 0.5)
            user_quit = False
            while time.monotonic() < tick_end:
                if msvcrt.kbhit():
                    key = msvcrt.getwch()
                    k_low = key.lower()
                    if k_low == "q" or key == "\x1b":
                        stopped_reason = "STOPPED EARLY BY USER"
                        user_quit = True
                        break
                    elif key in ("+", "=", "e", "E"):
                        end_time += 300
                        png_saved_note = f"  {GREEN}(+5m added!){RESET}"
                        break
                    elif k_low == "s" and HAS_PILLOW:
                        dl_dir = get_downloads_dir()
                        os.makedirs(dl_dir, exist_ok=True)
                        out_png = os.path.join(dl_dir, f"jordi_hotspot_{time.strftime('%H%M%S')}.png")
                        try:
                            save_qr_png(matrix, out_png, scale=12, quiet=4)
                            png_saved_note = f"  {GREEN}(PNG Saved!){RESET}"
                        except Exception:
                            png_saved_note = f"  {RED}(PNG Error){RESET}"
                        break
                time.sleep(0.1)
            if user_quit:
                break

    except KeyboardInterrupt:
        stopped_reason = "STOPPED EARLY (CTRL+C)"
    finally:
        # GUARANTEED cleanup: always stop hotspot and restore original credentials!
        sys.stdout.write("\n\n")
        print(f"{RED}{BOLD}[*]{RESET} {WHITE}Turning OFF Windows Mobile Hotspot & disconnecting guests...{RESET}")
        stop_res = set_windows_hotspot_state(enable=False)
        restored_msg = "Unchanged (Default Used)"
        if modified_creds:
            time.sleep(0.6)
            r_cfg = configure_windows_hotspot(orig_ssid, orig_pass)
            restored_msg = (
                f"Restored '{orig_ssid}'" if r_cfg.get("ok") else f"Restore warning: {r_cfg.get('error')}"
            )

    active_elapsed = time.monotonic() - started_at
    clear_screen()
    display_banner("WINDOWS TEMPORARY HOTSPOT :: ENDED")
    trigger_alert("JORDI Hotspot", "Temporary Wi-Fi Hotspot has been turned OFF.")
    render_card(
        "[ TEMPORARY HOTSPOT STOPPED & QR EXPIRED ]",
        [
            ("Stop Reason", stopped_reason, f"{GREEN}{BOLD}" if "AUTO" in stopped_reason else YELLOW),
            ("Hotspot State", stop_res.get("state", "Off").upper(), GREEN if stop_res.get("ok") else RED),
            ("Active Time", format_duration(active_elapsed), WHITE),
            ("Peak Guests", f"{peak_clients} device(s)", CYAN),
            ("Hotspot Config", restored_msg, WHITE),
            ("Ended At", get_wib_timestamp(), CYAN),
        ],
        GREEN if stop_res.get("ok") else YELLOW,
    )
    pause_and_return()


def _prompt_and_save_qr_png(payload, matrix, default_slug="qr"):
    """Interactive PNG saver supporting Classic or Custom Styled (Color/Dots/Logo/Caption) PNG."""
    if not HAS_PILLOW:
        print(f"{YELLOW}[!] Install Pillow via Menu [D] to export QR Code as .PNG.{RESET}\n")
        return

    if not prompt_yes_no("Save QR Code as .PNG image?", default=True):
        return

    print(
        f"  {RED}[1]{RESET} Classic Black & White .PNG (Fast)   "
        f"{RED}[2]{RESET} {GREEN}Custom Styled .PNG (Color / Dots / Logo / Caption){RESET}"
    )
    mode = prompt_input("PNG Style [1-2, default=2]").strip() or "2"

    fg_hex, bg_hex = "#000000", "#FFFFFF"
    mod_style = "square"
    caption = ""
    logo_path = None
    active_matrix = matrix

    if mode == "2":
        print(
            f"\n{CYAN}[*]{RESET} {WHITE}Color Theme:{RESET}\n"
            f"  {RED}[1]{RESET} Classic (Black / White)   {RED}[2]{RESET} Cyber Neon (Cyan / Dark Navy)\n"
            f"  {RED}[3]{RESET} Crimson Pro (Red / White) {RED}[4]{RESET} Royal Navy (Blue / White)\n"
            f"  {RED}[5]{RESET} Emerald (Green / White)   {RED}[6]{RESET} Custom #HEX Colors"
        )
        tc = prompt_input("Select color [1-6, default=1]").strip() or "1"
        presets = {
            "1": ("#000000", "#FFFFFF"),
            "2": ("#00E5FF", "#0A1120"),
            "3": ("#C81E3C", "#FFFFFF"),
            "4": ("#0F2A6B", "#FFFFFF"),
            "5": ("#0B6E4F", "#FFFFFF"),
        }
        if tc in presets:
            fg_hex, bg_hex = presets[tc]
        elif tc == "6":
            fg_hex = prompt_input("Foreground color hex (e.g. #FF3B5C) [default=#000000]") or "#000000"
            bg_hex = prompt_input("Background color hex (e.g. #FFFFFF) [default=#FFFFFF]") or "#FFFFFF"

        print(
            f"\n{CYAN}[*]{RESET} {WHITE}Module Shape:{RESET}  "
            f"{RED}[1]{RESET} Sharp Squares   {RED}[2]{RESET} Rounded Squares   {RED}[3]{RESET} Smooth Dots"
        )
        sc = prompt_input("Select shape [1-3, default=2]").strip() or "2"
        mod_style = {"1": "square", "2": "rounded", "3": "dots"}.get(sc, "rounded")

        caption = prompt_input("Bottom caption label (e.g. 'SCAN ME!' or Enter to skip)")
        raw_logo = prompt_input("Center logo image path (.png/.jpg, or Enter to skip)").strip().strip('"').strip("'")
        if raw_logo:
            if os.path.isfile(raw_logo):
                logo_path = raw_logo
                # Re-encode with ECC Level H (30% recovery) so QR stays 100% scannable with center logo!
                try:
                    active_matrix = encode_qr_matrix(payload, ecc="H")
                except Exception:
                    pass
            else:
                print(f"{YELLOW}[!] Logo file not found ('{raw_logo}'); continuing without logo.{RESET}")

    dl_dir = get_downloads_dir()
    os.makedirs(dl_dir, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", default_slug.lower()).strip("_")[:20] or "qr"
    stamp = time.strftime("%Y%m%d_%H%M%S")
    default_png = os.path.join(dl_dir, f"jordi_{slug}_{stamp}.png")
    out_raw = prompt_input(f"Output .PNG path (Enter for {default_png})").strip().strip('"').strip("'")
    out_png = out_raw or default_png
    if not out_png.lower().endswith(".png"):
        out_png += ".png"

    try:
        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        save_styled_qr_png(
            active_matrix,
            out_png,
            fg_color=fg_hex,
            bg_color=bg_hex,
            style=mod_style,
            caption=caption,
            logo_path=logo_path,
            scale=14,
            quiet=4,
        )
        render_card(
            "[ QR CODE PNG SAVED ]",
            [
                ("Saved To", out_png, f"{GREEN}{BOLD}"),
                ("Style", f"{mod_style.title()} | FG {fg_hex} / BG {bg_hex}", CYAN),
                ("Extras", f"Logo: {'Yes (ECC-H)' if logo_path else 'No'} | Label: {caption or 'None'}", WHITE),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] Failed to save PNG: {exc}{RESET}\n")


def _qr_generator_ui():
    while True:
        clear_screen()
        display_banner("QUICK UTILS :: CUSTOM QR CODE GENERATOR (.PNG)")
        print(f"  {RED}{BOLD}[1]{RESET} {GREEN}{BOLD}Custom Link / URL QR Code (Color / Dots / Logo / Label -> .PNG){RESET}")
        print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Wi-Fi Auto-Connect QR Code (Static / Permanent -> .PNG){RESET}")
        print(f"  {RED}{BOLD}[3]{RESET} {WHITE}WhatsApp Quick Chat QR Code (wa.me link -> .PNG){RESET}")
        print(f"  {RED}{BOLD}[4]{RESET} {CYAN}Windows Temporary Guest Wi-Fi Hotspot + QR Auto-Off (5m/10m/Custom){RESET}")
        print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

        ch = prompt_input("Select QR type [0-4]").strip()
        payload = ""
        label = ""
        slug = "qr"

        if ch == "1":
            raw_link = prompt_input("Insert Link / URL or Text (max 271 bytes)")
            if not raw_link:
                continue
            # Auto-add https:// if user typed a bare domain like instagram.com/jordi
            if (
                " " not in raw_link
                and "." in raw_link
                and not raw_link.lower().startswith(("http://", "https://", "mailto:", "tel:", "wifi:"))
            ):
                if prompt_yes_no(f"Add 'https://' -> https://{raw_link}?", default=True):
                    raw_link = "https://" + raw_link
            payload = raw_link
            label = "Custom Link / Text"
            slug = "link_qr"
        elif ch == "2":
            ssid = prompt_input("Wi-Fi Name (SSID)")
            if not ssid:
                continue
            print(f"  {RED}[1]{RESET} WPA/WPA2/WPA3   {RED}[2]{RESET} WEP   {RED}[3]{RESET} Open (No Password)")
            sec_c = prompt_input("Security [1-3, default=1]").strip() or "1"
            sec = {"1": "WPA", "2": "WEP", "3": "nopass"}.get(sec_c, "WPA")
            pw = "" if sec == "nopass" else prompt_input("Wi-Fi Password")
            payload = f"WIFI:T:{sec};S:{_escape_wifi_field(ssid)};P:{_escape_wifi_field(pw)};;"
            label = f"Wi-Fi ({ssid})"
            slug = f"wifi_{ssid}"
        elif ch == "3":
            phone = re.sub(r"[^\d]", "", prompt_input("Phone number with country code (e.g. 628123456789)"))
            if not phone:
                continue
            msg = prompt_input("Optional pre-filled message (Enter to skip)")
            payload = f"https://wa.me/{phone}" + (f"?text={msg.replace(' ', '%20')}" if msg else "")
            label = f"WhatsApp (+{phone})"
            slug = f"wa_{phone}"
        elif ch == "4":
            _windows_temp_hotspot_qr_ui()
            continue
        elif ch in ("0", "back", "exit"):
            return
        else:
            continue

        if not payload:
            continue

        try:
            matrix = encode_qr_matrix(payload, ecc="L")
        except Exception as exc:
            print(f"{RED}[!] QR encoding failed: {exc}{RESET}\n")
            pause_and_return()
            continue

        ver = (len(matrix) - 17) // 4
        print(
            f"\n{GREEN}{BOLD}[+]{RESET} {WHITE}QR Code Ready ({label}) | "
            f"Version {ver} ({len(matrix)}x{len(matrix)} modules){RESET}\n"
        )
        print(render_qr_terminal(matrix))
        print()

        _prompt_and_save_qr_png(payload, matrix, default_slug=slug)
        pause_and_return()


# ==============================================================================
# MODULE ENTRYPOINT
# ==============================================================================
def run():
    """Interactive Quick Utilities hub."""
    try:
        while True:
            clear_screen()
            display_banner("QUICK UTILS :: PASSWORD FORTRESS & QR CODE")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Password Fortress (Generator, Passphrase & Strength Analyzer){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Terminal & PNG QR Code Generator (URL / Wi-Fi / WhatsApp){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {GREEN}{BOLD}Windows Temporary Guest Wi-Fi Hotspot + QR Auto-Off (5m/10m/Custom){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select utility [0-3]").lower()
            if choice == "1":
                _password_fortress_ui()
            elif choice == "2":
                _qr_generator_ui()
            elif choice == "3":
                _windows_temp_hotspot_qr_ui()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
