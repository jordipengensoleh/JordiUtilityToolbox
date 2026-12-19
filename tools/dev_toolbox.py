#!/usr/bin/env python3
"""
[20] Developer Swiss-Army & Automation Tools:
     - Encoder / Decoder (Base64, URL, Hex, JWT Inspector, JSON Beautifier)
     - Mini API & Discord/Telegram Webhook Tester
     - Smart Incremental Folder Auto-Backup (Change-Detected ZIP + Retention)
Created By: Jordi Si Kasep Soleh

100% Python stdlib — zero external dependencies, works on Windows & Android Termux.
"""

import base64
from datetime import datetime
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from tools.ui import (
    BOLD,
    CYAN,
    DEFAULT_HEADERS,
    GREEN,
    OPERATOR_NAME,
    RED,
    RESET,
    WHITE,
    WIB_TZ,
    YELLOW,
    clear_screen,
    copy_to_clipboard,
    display_banner,
    format_bytes,
    get_app_dir,
    get_wib_timestamp,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
)

PROJECT_ROOT = get_app_dir()
FOLDER_BACKUP_DIR = os.path.join(PROJECT_ROOT, "backups", "folder_backups")


def _clean_path(raw):
    return os.path.abspath(os.path.expanduser(raw.strip().strip('"').strip("'")))


# ==============================================================================
# [1] ENCODER / DECODER SWISS-ARMY (BASE64 / URL / HEX / JWT / JSON)
# ==============================================================================
def decode_jwt_token(token):
    """Decode JWT header and payload without verification; check exp/iat timestamps."""
    parts = token.strip().split(".")
    if len(parts) < 2:
        raise ValueError("Invalid JWT format (expected header.payload.signature).")

    def _b64url_json(seg):
        padded = seg + ("=" * ((4 - len(seg) % 4) % 4))
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        return json.loads(raw.decode("utf-8"))

    header = _b64url_json(parts[0])
    payload = _b64url_json(parts[1])

    exp_status = "No 'exp' claim"
    if isinstance(payload.get("exp"), (int, float)):
        exp_ts = float(payload["exp"])
        exp_str = datetime.fromtimestamp(exp_ts, WIB_TZ).strftime("%Y-%m-%d %H:%M:%S WIB")
        now = time.time()
        exp_status = f"EXPIRED ({exp_str})" if now > exp_ts else f"VALID until {exp_str}"

    return {
        "header": header,
        "payload": payload,
        "has_signature": len(parts) >= 3 and bool(parts[2]),
        "exp_status": exp_status,
    }


def _encoder_decoder_ui():
    while True:
        clear_screen()
        display_banner("DEV TOOLBOX :: ENCODER / DECODER SWISS-ARMY")
        print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Base64 Encode / Decode{RESET}")
        print(f"  {RED}{BOLD}[2]{RESET} {WHITE}URL Encode / Decode{RESET}")
        print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Hex Encode / Decode{RESET}")
        print(f"  {RED}{BOLD}[4]{RESET} {WHITE}JWT Token Inspector (Decode Header, Payload & Expiry){RESET}")
        print(f"  {RED}{BOLD}[5]{RESET} {WHITE}JSON Validator & Beautifier (Text or .JSON File){RESET}")
        print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

        ch = prompt_input("Select tool [0-5]").strip()
        if ch in ("0", "back", "exit"):
            return

        if ch in ("1", "2", "3"):
            print(f"  {RED}[1]{RESET} Encode   {RED}[2]{RESET} Decode")
            dir_c = prompt_input("Mode [1-2, default=1]").strip() or "1"
            raw = prompt_input("Enter text")
            if not raw:
                continue
            try:
                if ch == "1":
                    res = (
                        base64.b64encode(raw.encode("utf-8")).decode("ascii")
                        if dir_c == "1"
                        else base64.b64decode(raw + "=" * ((4 - len(raw) % 4) % 4)).decode("utf-8", errors="replace")
                    )
                    lbl = "Base64 " + ("Encoded" if dir_c == "1" else "Decoded")
                elif ch == "2":
                    res = urllib.parse.quote(raw, safe="") if dir_c == "1" else urllib.parse.unquote(raw)
                    lbl = "URL " + ("Encoded" if dir_c == "1" else "Decoded")
                else:
                    res = (
                        raw.encode("utf-8").hex()
                        if dir_c == "1"
                        else bytes.fromhex(raw.replace(" ", "")).decode("utf-8", errors="replace")
                    )
                    lbl = "Hex " + ("Encoded" if dir_c == "1" else "Decoded")

                render_card(f"[ {lbl.upper()} ]", [("Result", res, f"{GREEN}{BOLD}")], GREEN)
                if prompt_yes_no("Copy result to clipboard?", default=True):
                    if copy_to_clipboard(res):
                        print(f"{GREEN}[+] Copied!{RESET}\n")
            except Exception as exc:
                print(f"{RED}[!] Conversion error: {exc}{RESET}\n")
            pause_and_return()

        elif ch == "4":
            tok = prompt_input("Paste JWT token (eyJ...)")
            if not tok:
                continue
            try:
                info = decode_jwt_token(tok)
                col = RED if "EXPIRED" in info["exp_status"] else GREEN
                render_card(
                    "[ JWT TOKEN INSPECTOR ]",
                    [
                        ("Algorithm", str(info["header"].get("alg", "-")), CYAN),
                        ("Type", str(info["header"].get("typ", "-")), WHITE),
                        ("Expiry", info["exp_status"], f"{col}{BOLD}"),
                        ("Signature", "Present" if info["has_signature"] else "Missing (Unsigned)", WHITE),
                    ],
                    col,
                )
                print(f"{CYAN}{BOLD}Header JSON:{RESET}\n{WHITE}{json.dumps(info['header'], indent=2)}{RESET}\n")
                print(f"{CYAN}{BOLD}Payload JSON:{RESET}\n{GREEN}{json.dumps(info['payload'], indent=2)}{RESET}\n")
            except Exception as exc:
                print(f"{RED}[!] Invalid JWT: {exc}{RESET}\n")
            pause_and_return()

        elif ch == "5":
            raw = prompt_input("Paste JSON string OR path to .json file").strip()
            if not raw:
                continue
            src_file = None
            cand_path = _clean_path(raw)
            if os.path.isfile(cand_path):
                src_file = cand_path
                with open(src_file, "r", encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            else:
                text = raw
            try:
                obj = json.loads(text)
                pretty = json.dumps(obj, indent=2, ensure_ascii=False)
                print(f"\n{GREEN}{BOLD}[+] Valid JSON!{RESET} ({len(pretty)} chars)\n")
                preview = pretty[:2500] + ("\n... (truncated)" if len(pretty) > 2500 else "")
                print(f"{WHITE}{preview}{RESET}\n")
                if src_file and prompt_yes_no("Save beautified JSON to '<name>_pretty.json'?", default=False):
                    stem, _ = os.path.splitext(src_file)
                    out_p = f"{stem}_pretty.json"
                    with open(out_p, "w", encoding="utf-8") as fout:
                        fout.write(pretty + "\n")
                    print(f"{GREEN}[+] Saved: {out_p}{RESET}\n")
                elif not src_file and prompt_yes_no("Copy beautified JSON to clipboard?", default=False):
                    copy_to_clipboard(pretty)
            except json.JSONDecodeError as exc:
                print(f"{RED}[!] Invalid JSON at line {exc.lineno}, col {exc.colno}: {exc.msg}{RESET}\n")
            pause_and_return()


# ==============================================================================
# [2] API / WEBHOOK TESTER (MINI POSTMAN)
# ==============================================================================
def send_http_request(method, url, headers=None, json_body=None, timeout=12):
    """Send HTTP request via urllib and return structured response dict."""
    req_headers = {"User-Agent": DEFAULT_HEADERS["User-Agent"]}
    if headers:
        req_headers.update(headers)
    data = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method.upper())
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            ms = (time.perf_counter() - t0) * 1000.0
            return {
                "ok": True,
                "status": resp.getcode(),
                "reason": getattr(resp, "reason", "OK"),
                "latency_ms": ms,
                "headers": dict(resp.headers.items()),
                "body": raw.decode("utf-8", errors="replace"),
                "size": len(raw),
            }
    except urllib.error.HTTPError as err:
        raw = err.read() if err.fp else b""
        ms = (time.perf_counter() - t0) * 1000.0
        return {
            "ok": False,
            "status": err.code,
            "reason": err.reason or "HTTP Error",
            "latency_ms": ms,
            "headers": dict(err.headers.items()) if err.headers else {},
            "body": raw.decode("utf-8", errors="replace"),
            "size": len(raw),
        }


def _api_webhook_ui():
    while True:
        clear_screen()
        display_banner("DEV TOOLBOX :: API & WEBHOOK TESTER")
        print(f"  {RED}{BOLD}[1]{RESET} {WHITE}HTTP API Request Tester (GET / POST / PUT / DELETE){RESET}")
        print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Send Discord Webhook Message{RESET}")
        print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Send Telegram Bot Message{RESET}")
        print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

        ch = prompt_input("Select mode [0-3]").strip()
        if ch in ("0", "back", "exit"):
            return

        if ch == "1":
            method = (prompt_input("HTTP Method [GET/POST/PUT/DELETE, default=GET]") or "GET").upper()
            url = prompt_input("Endpoint URL (e.g. https://httpbin.org/get)")
            if not url:
                continue
            if not url.lower().startswith(("http://", "https://")):
                url = "https://" + url

            hdrs = {}
            auth = prompt_input("Optional Authorization header (e.g. 'Bearer xxx' or Enter to skip)")
            if auth:
                hdrs["Authorization"] = auth

            body_obj = None
            if method in ("POST", "PUT", "PATCH"):
                raw_json = prompt_input("Optional JSON body (e.g. {\"key\":\"val\"} or Enter to skip)")
                if raw_json:
                    try:
                        body_obj = json.loads(raw_json)
                    except json.JSONDecodeError as exc:
                        print(f"{RED}[!] Invalid JSON body: {exc}{RESET}\n")
                        pause_and_return()
                        continue

            print(f"\n{CYAN}[*]{RESET} {WHITE}Sending {method} {url}...{RESET}")
            try:
                res = send_http_request(method, url, headers=hdrs, json_body=body_obj)
                col = GREEN if 200 <= res["status"] < 300 else (YELLOW if res["status"] < 400 else RED)
                render_card(
                    f"[ HTTP {res['status']} {res['reason']} ]",
                    [
                        ("Method & URL", f"{method} {url}", WHITE),
                        ("Latency", f"{res['latency_ms']:.1f} ms", CYAN),
                        ("Response Size", format_bytes(res["size"]), WHITE),
                        ("Content-Type", res["headers"].get("Content-Type", "-"), CYAN),
                    ],
                    col,
                )
                body_text = res["body"]
                try:
                    body_text = json.dumps(json.loads(body_text), indent=2, ensure_ascii=False)
                except Exception:
                    pass
                print(f"{CYAN}{BOLD}Response Body:{RESET}\n{WHITE}{body_text[:2000]}{RESET}\n")
            except Exception as exc:
                print(f"{RED}[!] Request failed: {exc}{RESET}\n")
            pause_and_return()

        elif ch == "2":
            wh_url = prompt_input("Discord Webhook URL")
            if not wh_url:
                continue
            msg = prompt_input("Message content")
            if not msg:
                continue
            uname = prompt_input("Bot display name [default=JORDI Toolbox]") or "JORDI Toolbox"
            try:
                res = send_http_request("POST", wh_url, json_body={"username": uname, "content": msg})
                if 200 <= res["status"] < 300:
                    print(f"\n{GREEN}{BOLD}[+] Discord message delivered! (HTTP {res['status']}){RESET}\n")
                else:
                    print(f"\n{RED}[!] Discord returned HTTP {res['status']}: {res['body'][:160]}{RESET}\n")
            except Exception as exc:
                print(f"{RED}[!] Failed: {exc}{RESET}\n")
            pause_and_return()

        elif ch == "3":
            token = prompt_input("Telegram Bot Token (12345:ABC...)")
            chat_id = prompt_input("Target Chat ID")
            msg = prompt_input("Message text")
            if not (token and chat_id and msg):
                continue
            tg_url = f"https://api.telegram.org/bot{token}/sendMessage"
            try:
                res = send_http_request("POST", tg_url, json_body={"chat_id": chat_id, "text": msg})
                if 200 <= res["status"] < 300:
                    print(f"\n{GREEN}{BOLD}[+] Telegram message sent!{RESET}\n")
                else:
                    print(f"\n{RED}[!] Telegram returned HTTP {res['status']}: {res['body'][:180]}{RESET}\n")
            except Exception as exc:
                print(f"{RED}[!] Failed: {exc}{RESET}\n")
            pause_and_return()


# ==============================================================================
# [3] SMART INCREMENTAL FOLDER AUTO-BACKUP
# ==============================================================================
def _scan_folder_manifest(folder):
    """Build {rel_path: {'size': int, 'mtime': int, 'sha256': str}} snapshot of a folder."""
    manifest = {}
    base = os.path.abspath(folder)
    for root, dirs, files in os.walk(base):
        # Skip heavy virtualenv / git / pycache folders automatically
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "node_modules", ".venv", "venv")]
        for fn in files:
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, base).replace("\\", "/")
            try:
                st = os.stat(full)
                h = hashlib.sha256()
                with open(full, "rb") as fh:
                    while True:
                        chunk = fh.read(65536)
                        if not chunk:
                            break
                        h.update(chunk)
                manifest[rel] = {
                    "size": st.st_size,
                    "mtime": int(st.st_mtime),
                    "sha256": h.hexdigest(),
                }
            except OSError:
                continue
    return manifest


def run_smart_backup(src_folder, backup_root=None, keep_last=5, force=False):
    """
    Create a timestamped ZIP backup ONLY if files changed since the last manifest.
    Returns dict with diff counts, zip_path (or None if skipped), and pruned count.
    """
    src_abs = os.path.abspath(src_folder)
    if not os.path.isdir(src_abs):
        raise ValueError(f"Source folder not found: {src_abs}")

    out_root = os.path.abspath(backup_root or FOLDER_BACKUP_DIR)
    os.makedirs(out_root, exist_ok=True)

    slug = re.sub(r"[^a-zA-Z0-9]+", "_", os.path.basename(src_abs)).strip("_") or "backup"
    manifest_path = os.path.join(out_root, f"{slug}_manifest.json")

    prev = {}
    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as fh:
                prev = json.load(fh).get("files", {})
        except Exception:
            prev = {}

    curr = _scan_folder_manifest(src_abs)
    added = [k for k in curr if k not in prev]
    removed = [k for k in prev if k not in curr]
    modified = [k for k in curr if k in prev and curr[k]["sha256"] != prev[k].get("sha256")]
    unchanged = len(curr) - len(added) - len(modified)

    changed = bool(added or removed or modified)
    if not changed and not force and prev:
        return {
            "skipped": True,
            "zip_path": None,
            "zip_size": 0,
            "added": 0,
            "modified": 0,
            "removed": 0,
            "unchanged": unchanged,
            "pruned": 0,
        }

    stamp = datetime.now(WIB_TZ).strftime("%Y%m%d_%H%M%S")
    zip_name = f"{slug}_{stamp}.zip"
    zip_path = os.path.join(out_root, zip_name)
    if os.path.exists(zip_path):
        zip_path = os.path.join(out_root, f"{slug}_{stamp}_{int(time.time() % 1000)}.zip")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in sorted(curr.keys()):
            full = os.path.join(src_abs, rel.replace("/", os.sep))
            if os.path.isfile(full):
                zf.write(full, arcname=rel)

    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "source": src_abs,
                "updated_at": get_wib_timestamp(),
                "latest_zip": os.path.basename(zip_path),
                "files": curr,
            },
            fh,
            indent=2,
        )

    # Retention pruning: keep newest `keep_last` backups for this slug
    pruned = 0
    if keep_last and keep_last > 0:
        existing = sorted(
            [
                os.path.join(out_root, fn)
                for fn in os.listdir(out_root)
                if fn.startswith(f"{slug}_") and fn.endswith(".zip")
            ],
            key=os.path.getmtime,
            reverse=True,
        )
        for old_zip in existing[keep_last:]:
            try:
                os.remove(old_zip)
                pruned += 1
            except OSError:
                pass

    return {
        "skipped": False,
        "zip_path": zip_path,
        "zip_size": os.path.getsize(zip_path),
        "added": len(added),
        "modified": len(modified),
        "removed": len(removed),
        "unchanged": unchanged,
        "pruned": pruned,
    }


def _smart_backup_ui():
    clear_screen()
    display_banner("DEV TOOLBOX :: SMART INCREMENTAL AUTO-BACKUP")
    print(
        f"{CYAN}[*]{RESET} {WHITE}Compares SHA-256 hashes against last backup: skips if nothing changed,\n"
        f"    otherwise packs a timestamped .ZIP and keeps only the latest N backups!{RESET}\n"
    )
    raw_src = prompt_input("Source folder to backup (0 to cancel)")
    if not raw_src or raw_src == "0":
        return
    src = _clean_path(raw_src)
    if not os.path.isdir(src):
        print(f"{RED}[!] Folder not found.{RESET}\n")
        pause_and_return()
        return

    raw_dst = prompt_input(f"Backup destination (Enter for {FOLDER_BACKUP_DIR})").strip().strip('"')
    dst = _clean_path(raw_dst) if raw_dst else FOLDER_BACKUP_DIR
    keep_s = prompt_input("Keep last N backups [default=5]").strip()
    keep_n = int(keep_s) if keep_s.isdigit() and 1 <= int(keep_s) <= 50 else 5

    print(f"\n{CYAN}[*]{RESET} {WHITE}Scanning changes & computing SHA-256 manifest...{RESET}")
    try:
        res = run_smart_backup(src, backup_root=dst, keep_last=keep_n, force=False)
        if res["skipped"]:
            render_card(
                "[ SMART BACKUP :: UP TO DATE ]",
                [
                    ("Status", "NO CHANGES DETECTED (SKIPPED)", f"{GREEN}{BOLD}"),
                    ("Unchanged", f"{res['unchanged']} file(s) identical to last backup", CYAN),
                    ("Backup Dir", dst, WHITE),
                ],
                CYAN,
            )
            if prompt_yes_no("Force create a new snapshot anyway?", default=False):
                res = run_smart_backup(src, backup_root=dst, keep_last=keep_n, force=True)
        if not res["skipped"]:
            render_card(
                "[ SMART BACKUP COMPLETE ]",
                [
                    ("Backup ZIP", res["zip_path"], f"{GREEN}{BOLD}"),
                    ("ZIP Size", format_bytes(res["zip_size"]), WHITE),
                    ("Diff Summary", f"+{res['added']} added | ~{res['modified']} mod | -{res['removed']} del | ={res['unchanged']} same", CYAN),
                    ("Old Pruned", f"{res['pruned']} old archive(s) removed (retention={keep_n})", WHITE),
                    ("Timestamp", get_wib_timestamp(), CYAN),
                ],
                GREEN,
            )
    except Exception as exc:
        print(f"{RED}[!] Backup failed: {exc}{RESET}\n")
    pause_and_return()


# ==============================================================================
# MODULE ENTRYPOINT
# ==============================================================================
def run():
    """Interactive Developer Swiss-Army & Backup hub."""
    try:
        while True:
            clear_screen()
            display_banner("DEV SWISS-ARMY, API TESTER & AUTO-BACKUP")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Encoder / Decoder Swiss-Army (Base64 / URL / Hex / JWT / JSON){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}HTTP API & Discord / Telegram Webhook Tester{RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Smart Incremental Folder Auto-Backup (Change-Detected ZIP){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select dev tool [0-3]").lower()
            if choice == "1":
                _encoder_decoder_ui()
            elif choice == "2":
                _api_webhook_ui()
            elif choice == "3":
                _smart_backup_ui()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
