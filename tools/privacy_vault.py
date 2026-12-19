#!/usr/bin/env python3
"""
[12] Privacy & Security Vault: EXIF Metadata Stripper, Authenticated File
     Encryptor/Decryptor, Secure File Shredder, and Checksum Verifier
Created By: Jordi Si Kasep Soleh

Authenticated file encryption and hashing work 100% with Python stdlib;
EXIF inspection & stripping uses Pillow.
"""

import getpass
import hashlib
import hmac
import os
import secrets
import shutil
import sys
import tempfile
import time
import zipfile

try:
    from PIL import ExifTags, Image, ImageOps  # type: ignore

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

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
    copy_to_clipboard,
    display_banner,
    format_bytes,
    get_wib_timestamp,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    render_table,
)

ENC_MAGIC = b"JENC01"
SALT_SIZE = 16
NONCE_SIZE = 16
TAG_SIZE = 32
HEADER_SIZE = len(ENC_MAGIC) + SALT_SIZE + NONCE_SIZE  # 38 bytes
PBKDF2_ITERS = 200_000
STREAM_CHUNK = 65536  # 64 KB (multiple of 32 bytes)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}


def _clean_path(raw):
    return raw.strip().strip('"').strip("'")


def _prompt_secret(label):
    """Read password with hidden echo when interactive."""
    prompt = f"{RED}{BOLD}[>]{RESET} {WHITE}{BOLD}{label}{RESET} {CYAN}{BOLD}:{RESET} "
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return input(prompt).strip()


# ==============================================================================
# [1] EXIF / METADATA INSPECTOR & STRIPPER
# ==============================================================================
def _dms_to_deg(dms, ref):
    """Convert EXIF GPS (deg, min, sec) tuple to decimal degrees."""
    try:
        d = float(dms[0])
        m = float(dms[1])
        s = float(dms[2])
        val = d + (m / 60.0) + (s / 3600.0)
        if str(ref).upper() in ("S", "W"):
            val = -val
        return val
    except Exception:
        return None


def inspect_image_metadata(image_path):
    """Inspect EXIF, GPS, and embedded info keys on an image file."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")

    tags = {}
    gps_coords = None
    info_keys = []

    with Image.open(image_path) as img:
        fmt = img.format or "Unknown"
        size = img.size
        mode = img.mode
        info_keys = [k for k in img.info.keys() if k not in ("jfif", "jfif_version", "jfif_unit", "jfif_density")]

        exif = img.getexif()
        if exif:
            for tag_id, val in exif.items():
                name = ExifTags.TAGS.get(tag_id, f"Tag_{tag_id}")
                if isinstance(val, bytes):
                    val_str = f"<{len(val)} bytes>"
                else:
                    val_str = str(val).strip()
                if val_str:
                    tags[name] = val_str[:80]

            # Check GPS IFD (0x8825)
            try:
                gps_ifd = exif.get_ifd(0x8825)
                if gps_ifd:
                    gps_named = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
                    lat = _dms_to_deg(gps_named.get("GPSLatitude"), gps_named.get("GPSLatitudeRef"))
                    lon = _dms_to_deg(gps_named.get("GPSLongitude"), gps_named.get("GPSLongitudeRef"))
                    if lat is not None and lon is not None:
                        gps_coords = (round(lat, 6), round(lon, 6))
            except Exception:
                pass

    return {
        "format": fmt,
        "dimensions": f"{size[0]}x{size[1]}",
        "mode": mode,
        "exif_tags": tags,
        "gps": gps_coords,
        "info_keys": info_keys,
    }


def strip_image_metadata(src_path, dst_path):
    """Create a metadata-free copy of an image while preserving visual orientation."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")

    ext = os.path.splitext(dst_path)[1].lower()
    with Image.open(src_path) as img:
        # Bake EXIF rotation into actual pixels BEFORE stripping EXIF!
        img = ImageOps.exif_transpose(img)
        if ext in (".jpg", ".jpeg") and img.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            rgba = img.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            clean = bg
        else:
            clean = img.copy()

        # Re-create fresh pixel image from raw bytes to drop all EXIF / XMP / PNG text chunks
        fresh = Image.frombytes(clean.mode, clean.size, clean.tobytes())

        save_kwargs = {}
        if ext in (".jpg", ".jpeg"):
            save_kwargs = {"format": "JPEG", "quality": 95, "optimize": True}
        elif ext == ".png":
            save_kwargs = {"format": "PNG", "optimize": True}
        elif ext == ".webp":
            save_kwargs = {"format": "WEBP", "quality": 95}

        fresh.save(dst_path, **save_kwargs)


def _exif_tool():
    if not HAS_PILLOW:
        clear_screen()
        display_banner("PRIVACY VAULT :: EXIF METADATA STRIPPER")
        print(f"{YELLOW}[!] Pillow is required. Install it via Dependency Manager [D].{RESET}\n")
        pause_and_return()
        return

    clear_screen()
    display_banner("PRIVACY VAULT :: EXIF METADATA INSPECTOR & STRIPPER")
    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Inspect Image Metadata (Camera / Date / GPS Check){RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Strip Metadata from Single Image or Entire Folder{RESET}")
    print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

    ch = prompt_input("Select mode [0-2]").strip()
    if ch == "1":
        path = _clean_path(prompt_input("Image file path"))
        if not path or not os.path.isfile(path):
            print(f"{RED}[!] File not found.{RESET}\n")
            pause_and_return()
            return
        try:
            meta = inspect_image_metadata(path)
        except Exception as exc:
            print(f"{RED}[!] Unable to read image: {exc}{RESET}\n")
            pause_and_return()
            return

        gps_text = (
            f"EXPOSED! ({meta['gps'][0]}, {meta['gps'][1]})"
            if meta["gps"]
            else "None detected (Safe)"
        )
        gps_col = f"{RED}{BOLD}" if meta["gps"] else f"{GREEN}{BOLD}"
        render_card(
            "[ IMAGE PRIVACY & METADATA SUMMARY ]",
            [
                ("File", os.path.basename(path), WHITE),
                ("Format", f"{meta['format']} | {meta['dimensions']} | {meta['mode']}", CYAN),
                ("EXIF Tags", str(len(meta["exif_tags"])), YELLOW if meta["exif_tags"] else GREEN),
                ("GPS Location", gps_text, gps_col),
                ("Extra Chunks", ", ".join(meta["info_keys"]) or "None", WHITE),
            ],
            RED if meta["gps"] else (YELLOW if meta["exif_tags"] else GREEN),
        )

        if meta["exif_tags"]:
            t_rows = [([k, v], WHITE) for k, v in list(meta["exif_tags"].items())[:25]]
            render_table(
                "[ DETECTED EXIF TAGS ]",
                ["Tag Name", "Value"],
                t_rows,
                [22, 38],
                border_color=CYAN,
            )
            if prompt_yes_no("Strip all metadata into a clean copy now?", default=True):
                base, ext = os.path.splitext(path)
                out_path = f"{base}_clean{ext}"
                strip_image_metadata(path, out_path)
                print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}Clean image saved:{RESET} {CYAN}{out_path}{RESET}\n")
        pause_and_return()

    elif ch == "2":
        target = _clean_path(prompt_input("Image file or Folder path"))
        if not target or not os.path.exists(target):
            print(f"{RED}[!] Path not found.{RESET}\n")
            pause_and_return()
            return

        files = []
        if os.path.isfile(target):
            files = [target]
            default_out = os.path.dirname(os.path.abspath(target))
        else:
            for name in sorted(os.listdir(target)):
                full = os.path.join(target, name)
                if os.path.isfile(full) and os.path.splitext(name)[1].lower() in IMAGE_EXTS:
                    files.append(full)
            default_out = os.path.join(target, "clean_no_exif")

        if not files:
            print(f"{YELLOW}[!] No supported images found.{RESET}\n")
            pause_and_return()
            return

        overwrite = prompt_yes_no(
            f"Found {len(files)} image(s). Overwrite originals in-place? (No = save clean copies)",
            default=False,
        )
        if not overwrite and len(files) > 1:
            os.makedirs(default_out, exist_ok=True)

        cleaned = 0
        errors = 0
        for fpath in files:
            try:
                if overwrite:
                    tmp = fpath + ".tmp_clean" + os.path.splitext(fpath)[1]
                    strip_image_metadata(fpath, tmp)
                    os.replace(tmp, fpath)
                elif len(files) == 1:
                    base, ext = os.path.splitext(fpath)
                    strip_image_metadata(fpath, f"{base}_clean{ext}")
                else:
                    strip_image_metadata(fpath, os.path.join(default_out, os.path.basename(fpath)))
                cleaned += 1
            except Exception as exc:
                errors += 1
                print(f"{RED}[!] Failed on {os.path.basename(fpath)}: {exc}{RESET}")

        render_card(
            "[ METADATA STRIPPING COMPLETE ]",
            [
                ("Images Cleaned", str(cleaned), f"{GREEN}{BOLD}"),
                ("Errors", str(errors), RED if errors else GREEN),
                ("Mode", "Overwritten In-Place" if overwrite else f"Saved Clean Copies ({default_out})", CYAN),
            ],
            GREEN if cleaned else RED,
        )
        pause_and_return()


# ==============================================================================
# [2] AUTHENTICATED FILE ENCRYPTOR & DECRYPTOR (ZERO EXTERNAL DEPS)
# ==============================================================================
def _derive_keys(password, salt):
    """Derive independent 32-byte encryption and MAC keys using PBKDF2-HMAC-SHA256."""
    material = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERS,
        dklen=64,
    )
    return material[:32], material[32:]


def _keystream_chunk(enc_key, nonce, start_block, length):
    """Generate `length` bytes of PRF-CTR keystream using HMAC-SHA256."""
    blocks = (length + 31) // 32
    out = bytearray()
    for blk in range(start_block, start_block + blocks):
        out.extend(
            hmac.new(
                enc_key,
                nonce + blk.to_bytes(8, "big"),
                hashlib.sha256,
            ).digest()
        )
    return bytes(out[:length]), start_block + blocks


def _xor_bytes(data, keystream):
    n = len(data)
    return (
        int.from_bytes(data, "big") ^ int.from_bytes(keystream, "big")
    ).to_bytes(n, "big")


def encrypt_file(src_path, dst_path, password):
    """Encrypt src_path into authenticated dst_path (.jordienc)."""
    salt = secrets.token_bytes(SALT_SIZE)
    nonce = secrets.token_bytes(NONCE_SIZE)
    enc_key, mac_key = _derive_keys(password, salt)

    header = ENC_MAGIC + salt + nonce
    mac = hmac.new(mac_key, header, hashlib.sha256)
    block_idx = 0
    total_written = 0

    with open(src_path, "rb") as fin, open(dst_path, "wb") as fout:
        fout.write(header)
        while True:
            chunk = fin.read(STREAM_CHUNK)
            if not chunk:
                break
            ks, block_idx = _keystream_chunk(enc_key, nonce, block_idx, len(chunk))
            ct = _xor_bytes(chunk, ks)
            mac.update(ct)
            fout.write(ct)
            total_written += len(ct)
        fout.write(mac.digest())

    return total_written


def decrypt_file(src_path, dst_path, password):
    """Verify HMAC and decrypt authenticated .jordienc file into dst_path."""
    file_size = os.path.getsize(src_path)
    if file_size < HEADER_SIZE + TAG_SIZE:
        raise ValueError("File is too small or not a valid JORDI encrypted file.")

    payload_len = file_size - HEADER_SIZE - TAG_SIZE

    with open(src_path, "rb") as fin:
        header = fin.read(HEADER_SIZE)
        if header[: len(ENC_MAGIC)] != ENC_MAGIC:
            raise ValueError("Invalid header: not a JORDI encrypted (.jordienc) file.")

        salt = header[len(ENC_MAGIC) : len(ENC_MAGIC) + SALT_SIZE]
        nonce = header[len(ENC_MAGIC) + SALT_SIZE :]
        enc_key, mac_key = _derive_keys(password, salt)

        # Pass 1: Verify Encrypt-then-MAC integrity BEFORE writing plaintext!
        mac = hmac.new(mac_key, header, hashlib.sha256)
        remaining = payload_len
        while remaining > 0:
            ct = fin.read(min(STREAM_CHUNK, remaining))
            if not ct:
                break
            mac.update(ct)
            remaining -= len(ct)
        stored_tag = fin.read(TAG_SIZE)

        if not hmac.compare_digest(mac.digest(), stored_tag):
            raise ValueError("Authentication failed: wrong password or file was tampered with!")

        # Pass 2: Authenticated! Decrypt stream into destination
        fin.seek(HEADER_SIZE)
        block_idx = 0
        remaining = payload_len
        with open(dst_path, "wb") as fout:
            while remaining > 0:
                ct = fin.read(min(STREAM_CHUNK, remaining))
                if not ct:
                    break
                ks, block_idx = _keystream_chunk(enc_key, nonce, block_idx, len(ct))
                fout.write(_xor_bytes(ct, ks))
                remaining -= len(ct)

    return payload_len


def encrypt_folder(folder_path, dst_path, password):
    """Archive a folder into a temporary ZIP and encrypt it into dst_path (.zip.jordienc)."""
    if not os.path.isdir(folder_path):
        raise ValueError("Target is not a valid folder.")

    fd, tmp_zip = tempfile.mkstemp(prefix="jordi_vault_", suffix=".zip")
    os.close(fd)
    file_count = 0
    try:
        base_dir = os.path.abspath(folder_path)
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for root, _, files in os.walk(base_dir):
                for fname in files:
                    full = os.path.join(root, fname)
                    rel = os.path.relpath(full, os.path.dirname(base_dir))
                    zf.write(full, arcname=rel)
                    file_count += 1
        nbytes = encrypt_file(tmp_zip, dst_path, password)
        return nbytes, file_count
    finally:
        if os.path.exists(tmp_zip):
            try:
                os.remove(tmp_zip)
            except OSError:
                pass


def _file_locker_tool():
    clear_screen()
    display_banner("PRIVACY VAULT :: FILE & FOLDER ENCRYPTOR")
    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Encrypt a File or Folder (Lock -> .jordienc){RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Decrypt a File / Folder Archive (Unlock .jordienc){RESET}")
    print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

    mode = prompt_input("Select mode [0-2]").strip()
    if mode == "1":
        src = _clean_path(prompt_input("File or Folder path to encrypt"))
        if not src or not os.path.exists(src):
            print(f"{RED}[!] Path not found: {src}{RESET}\n")
            pause_and_return()
            return

        is_dir = os.path.isdir(src)
        if not is_dir and not os.path.isfile(src):
            print(f"{RED}[!] Unsupported path type.{RESET}\n")
            pause_and_return()
            return

        pw1 = _prompt_secret("Set Password")
        if len(pw1) < 4:
            print(f"{YELLOW}[!] Password should be at least 4 characters.{RESET}\n")
            pause_and_return()
            return
        pw2 = _prompt_secret("Confirm Password")
        if pw1 != pw2:
            print(f"{RED}[!] Passwords do not match.{RESET}\n")
            pause_and_return()
            return

        clean_src = src.rstrip("\\/")
        dst = f"{clean_src}.zip.jordienc" if is_dir else f"{src}.jordienc"
        print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Deriving keys (PBKDF2 200k) & encrypting...{RESET}")
        t0 = time.perf_counter()
        try:
            if is_dir:
                nbytes, fcount = encrypt_folder(src, dst, pw1)
                orig_label = f"{format_bytes(nbytes)} ({fcount} files packed)"
            else:
                nbytes = encrypt_file(src, dst, pw1)
                orig_label = format_bytes(nbytes)
        except Exception as exc:
            print(f"{RED}[!] Encryption failed: {exc}{RESET}\n")
            pause_and_return()
            return

        render_card(
            "[ ENCRYPTED & AUTHENTICATED ]",
            [
                ("Output File", dst, f"{GREEN}{BOLD}"),
                ("Archive Size" if is_dir else "Original Size", orig_label, WHITE),
                ("Protection", "PBKDF2-SHA256 + CTR-HMAC-SHA256", CYAN),
                ("Duration", f"{time.perf_counter() - t0:.2f}s", WHITE),
            ],
            GREEN,
        )
        if not is_dir:
            if prompt_yes_no("Securely shred the original unencrypted file?", default=False):
                shred_file(src, passes=3)
                print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}Original file securely shredded.{RESET}\n")
        else:
            if prompt_yes_no("Delete original unencrypted folder?", default=False):
                shutil.rmtree(src, ignore_errors=True)
                print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}Original folder removed.{RESET}\n")
        pause_and_return()

    elif mode == "2":
        src = _clean_path(prompt_input("Path to .jordienc file"))
        if not src or not os.path.isfile(src):
            print(f"{RED}[!] File not found.{RESET}\n")
            pause_and_return()
            return
        pw = _prompt_secret("Enter Password")
        if src.lower().endswith(".jordienc"):
            default_dst = src[:-9]
        else:
            default_dst = src + ".decrypted"
        if os.path.exists(default_dst):
            base, ext = os.path.splitext(default_dst)
            default_dst = f"{base}_unlocked{ext}"

        print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Verifying HMAC & decrypting...{RESET}")
        t0 = time.perf_counter()
        try:
            nbytes = decrypt_file(src, default_dst, pw)
        except Exception as exc:
            print(f"{RED}{BOLD}[!] Decryption Failed:{RESET} {YELLOW}{exc}{RESET}\n")
            pause_and_return()
            return

        render_card(
            "[ FILE DECRYPTED SUCCESSFULLY ]",
            [
                ("Restored File", default_dst, f"{GREEN}{BOLD}"),
                ("Restored Size", format_bytes(nbytes), WHITE),
                ("Integrity", "HMAC-SHA256 VERIFIED", GREEN),
                ("Duration", f"{time.perf_counter() - t0:.2f}s", WHITE),
            ],
            GREEN,
        )
        if default_dst.lower().endswith(".zip") and zipfile.is_zipfile(default_dst):
            if prompt_yes_no("Detected encrypted folder archive (.zip). Extract now?", default=True):
                extract_dir = os.path.dirname(os.path.abspath(default_dst))
                with zipfile.ZipFile(default_dst, "r") as zf:
                    zf.extractall(extract_dir)
                print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}Extracted into:{RESET} {CYAN}{extract_dir}{RESET}\n")
        pause_and_return()


# ==============================================================================
# [3] SECURE FILE SHREDDER
# ==============================================================================
def shred_file(file_path, passes=3):
    """Overwrite file content with random/zero passes, rename randomly, then unlink."""
    if not os.path.isfile(file_path) or os.path.islink(file_path):
        raise ValueError("Target must be a regular file (not a folder or symlink).")

    size = os.path.getsize(file_path)
    with open(file_path, "r+b") as fh:
        for p in range(max(1, passes)):
            fh.seek(0)
            remaining = size
            use_zeros = (p % 2 == 1)
            while remaining > 0:
                blk = min(STREAM_CHUNK, remaining)
                fh.write(b"\x00" * blk if use_zeros else os.urandom(blk))
                remaining -= blk
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass

    # Obfuscate filename in directory entry before deleting
    parent = os.path.dirname(os.path.abspath(file_path))
    rand_name = os.path.join(parent, f".shred_{secrets.token_hex(8)}.tmp")
    try:
        os.rename(file_path, rand_name)
        target_unlink = rand_name
    except OSError:
        target_unlink = file_path
    os.remove(target_unlink)
    return size


def _shredder_tool():
    clear_screen()
    display_banner("PRIVACY VAULT :: SECURE FILE SHREDDER")
    print(
        f"{YELLOW}{BOLD}[!]{RESET} {WHITE}WARNING: Shredded files are overwritten and "
        f"CANNOT be recovered from Recycle Bin!{RESET}"
    )
    print(
        f"{CYAN}{BOLD}[*]{RESET} {WHITE}Note: On modern SSDs/flash storage, wear-leveling "
        f"may retain old blocks; full-disk encryption is best for hardware-level security.{RESET}\n"
    )

    path = _clean_path(prompt_input("File path to permanently shred (0 to cancel)"))
    if not path or path == "0":
        return
    if not os.path.isfile(path) or os.path.islink(path):
        print(f"{RED}[!] Regular file not found at '{path}'.{RESET}\n")
        pause_and_return()
        return

    sz = os.path.getsize(path)
    passes_raw = prompt_input("Overwrite passes [1-7, default=3]").strip()
    passes = int(passes_raw) if passes_raw.isdigit() and 1 <= int(passes_raw) <= 7 else 3

    print(f"\n{RED}{BOLD}Target:{RESET} {WHITE}{path}{RESET} ({format_bytes(sz)}) | Passes: {passes}")
    confirm = prompt_input("Type SHRED to confirm permanent destruction")
    if confirm != "SHRED":
        print(f"{YELLOW}[*] Shredding cancelled.{RESET}\n")
        pause_and_return()
        return

    try:
        shred_file(path, passes=passes)
        render_card(
            "[ FILE PERMANENTLY SHREDDED ]",
            [
                ("File", os.path.basename(path), RED),
                ("Size Wiped", format_bytes(sz), WHITE),
                ("Passes", f"{passes} (Random + Zero + Rename)", GREEN),
                ("Time", get_wib_timestamp(), CYAN),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] Shredding failed: {exc}{RESET}\n")
    pause_and_return()


# ==============================================================================
# [4] FILE HASH / CHECKSUM CALCULATOR & VERIFIER
# ==============================================================================
def compute_file_hashes(file_path):
    """Compute MD5, SHA-1, SHA-256, and SHA-512 in one streaming pass."""
    algos = {
        "MD5": hashlib.md5(),
        "SHA-1": hashlib.sha1(),
        "SHA-256": hashlib.sha256(),
        "SHA-512": hashlib.sha512(),
    }
    total = 0
    with open(file_path, "rb") as fh:
        while True:
            chunk = fh.read(STREAM_CHUNK)
            if not chunk:
                break
            total += len(chunk)
            for h in algos.values():
                h.update(chunk)
    return {name: h.hexdigest() for name, h in algos.items()}, total


def verify_checksum(hashes, expected_hex):
    """Compare expected hex string against computed hashes; returns (algo_name, matched)."""
    cleaned = expected_hex.strip().lower().replace(" ", "")
    length_map = {32: "MD5", 40: "SHA-1", 64: "SHA-256", 128: "SHA-512"}
    algo = length_map.get(len(cleaned))
    if not algo:
        return None, False
    return algo, hmac.compare_digest(hashes[algo].lower(), cleaned)


def _hash_verifier_tool():
    clear_screen()
    display_banner("PRIVACY VAULT :: FILE HASH & CHECKSUM VERIFIER")
    path = _clean_path(prompt_input("File path to hash (0 to cancel)"))
    if not path or path == "0":
        return
    if not os.path.isfile(path):
        print(f"{RED}[!] File not found.{RESET}\n")
        pause_and_return()
        return

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Computing MD5 / SHA-1 / SHA-256 / SHA-512...{RESET}")
    t0 = time.perf_counter()
    hashes, size_b = compute_file_hashes(path)
    elapsed = time.perf_counter() - t0

    render_card(
        "[ FILE CHECKSUM DIGESTS ]",
        [
            ("File", os.path.basename(path), WHITE),
            ("Size", f"{format_bytes(size_b)} ({elapsed:.2f}s)", CYAN),
            ("MD5", hashes["MD5"], WHITE),
            ("SHA-1", hashes["SHA-1"], WHITE),
            ("SHA-256", hashes["SHA-256"], f"{GREEN}{BOLD}"),
            ("SHA-512", hashes["SHA-512"], CYAN),
        ],
        CYAN,
    )

    expected = prompt_input("Paste expected hash to verify (or Enter to skip)")
    if expected:
        algo, matched = verify_checksum(hashes, expected)
        if algo is None:
            print(
                f"{YELLOW}[!] Unrecognized hash length ({len(expected.strip())} hex chars). "
                f"Expected MD5(32), SHA-1(40), SHA-256(64), or SHA-512(128).{RESET}\n"
            )
        elif matched:
            render_card(
                "[ CHECKSUM VERIFICATION :: MATCH! ]",
                [
                    ("Algorithm", algo, CYAN),
                    ("Verdict", "AUTHENTIC & INTACT (100% MATCH)", f"{GREEN}{BOLD}"),
                ],
                GREEN,
            )
        else:
            render_card(
                "[ CHECKSUM VERIFICATION :: MISMATCH! ]",
                [
                    ("Algorithm", algo, CYAN),
                    ("Verdict", "MISMATCH! File may be corrupted or modified.", f"{RED}{BOLD}"),
                    ("Expected", expected.strip().lower(), YELLOW),
                    ("Computed", hashes[algo], RED),
                ],
                RED,
            )

    if prompt_yes_no("Copy SHA-256 hash to clipboard?", default=False):
        if copy_to_clipboard(hashes["SHA-256"]):
            print(f"{GREEN}[+] SHA-256 copied to clipboard!{RESET}\n")
        else:
            print(f"{YELLOW}[!] Clipboard utility unavailable on this terminal.{RESET}\n")
    pause_and_return()


# ==============================================================================
# MODULE ENTRYPOINT
# ==============================================================================
def run():
    """Interactive Privacy & Security Vault hub."""
    try:
        while True:
            clear_screen()
            display_banner("PRIVACY & SECURITY VAULT")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}EXIF / Metadata Inspector & Stripper (Remove GPS/Camera Data){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}File Encryptor & Decryptor (Authenticated Password Locker){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Secure File Shredder (Multi-Pass Overwrite & Wipe){RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}File Hash / Checksum Calculator & Verifier (MD5/SHA-256){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select vault tool [0-4]").lower()
            if choice == "1":
                _exif_tool()
            elif choice == "2":
                _file_locker_tool()
            elif choice == "3":
                _shredder_tool()
            elif choice == "4":
                _hash_verifier_tool()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
