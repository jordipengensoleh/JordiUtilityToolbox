#!/usr/bin/env python3
"""
[16] Instant Wi-Fi File Drop (PC <-> Phone Transfer via Local Web UI & QR)
Created By: Jordi Si Kasep Soleh

100% Python stdlib threaded HTTP file sharing server with Dark Neon web UI,
multi-file upload (no deprecated cgi module), instant download, quick text/link
drop, optional PIN gate, and scannable Terminal QR Code. Works on Windows & Termux!
"""

import html
import http.server
import os
import re
import secrets
import socket
import socketserver
import sys
import threading
import time
import urllib.parse

from tools.network_recon import get_local_ipv4
from tools.quick_utils import encode_qr_matrix, render_qr_terminal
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
    format_bytes,
    get_downloads_dir,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
)


def _find_free_port(preferred=8000):
    for port in (preferred, preferred + 1, preferred + 2, 8080, 8888, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("0.0.0.0", port))
                return s.getsockname()[1]
            except OSError:
                continue
    return 0


def _safe_filename(raw_name):
    base = os.path.basename(raw_name.replace("\\", "/")).strip()
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip(".")
    return cleaned or f"upload_{int(time.time())}.bin"


def _unique_path(folder, filename):
    dst = os.path.join(folder, filename)
    if not os.path.exists(dst):
        return dst, filename
    stem, ext = os.path.splitext(filename)
    idx = 1
    while True:
        cand_name = f"{stem}_{idx}{ext}"
        cand_path = os.path.join(folder, cand_name)
        if not os.path.exists(cand_path):
            return cand_path, cand_name
        idx += 1


def parse_multipart_files(content_type, body_bytes):
    """
    Pure-Python RFC 7578 multipart/form-data parser (Python 3.13+/3.15+ safe, zero `cgi`).
    Returns list of (field_name, filename_or_None, data_bytes).
    """
    m = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type or "", re.IGNORECASE)
    if not m:
        return []
    boundary = (m.group(1) or m.group(2)).encode("latin-1")
    delim = b"--" + boundary
    parts = body_bytes.split(delim)
    results = []

    for raw_part in parts[1:]:
        if raw_part.startswith(b"--"):
            break
        if raw_part.startswith(b"\r\n"):
            raw_part = raw_part[2:]
        if raw_part.endswith(b"\r\n"):
            raw_part = raw_part[:-2]
        sep = raw_part.find(b"\r\n\r\n")
        if sep == -1:
            continue
        hdr_blob = raw_part[:sep].decode("utf-8", errors="replace")
        payload = raw_part[sep + 4 :]

        disp_match = re.search(r"Content-Disposition:.*", hdr_blob, re.IGNORECASE)
        if not disp_match:
            continue
        disp = disp_match.group(0)
        name_m = re.search(r'name="([^"]*)"', disp)
        fn_m = re.search(r'filename="([^"]*)"', disp)
        field_name = name_m.group(1) if name_m else ""
        filename = fn_m.group(1) if fn_m else None
        results.append((field_name, filename, payload))
    return results


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _build_handler(shared_dir, pin_code, state_log):
    """Create a custom HTTPRequestHandler bound to shared_dir, optional PIN, and shared notes."""

    def _is_authorized(handler):
        if not pin_code:
            return True
        cookie = handler.headers.get("Cookie", "")
        if f"jordi_pin={pin_code}" in cookie:
            return True
        parsed = urllib.parse.urlparse(handler.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if qs.get("pin", [""])[0] == pin_code:
            return True
        return False

    def _render_login_page(err_msg=""):
        err_html = f'<div class="err">{html.escape(err_msg)}</div>' if err_msg else ""
        return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JORDI Wi-Fi Drop - PIN</title>
<style>
body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#070b14;color:#eef6ff;font-family:system-ui,sans-serif;padding:20px}}
.box{{background:#0f192d;border:1px solid #00e5ff;border-radius:14px;padding:28px;max-width:340px;width:100%;text-align:center;box-shadow:0 0 28px rgba(0,229,255,.15)}}
h2{{margin:0 0 8px;color:#00e5ff}}p{{margin:0 0 18px;color:#93a8c7;font-size:14px}}
input{{width:100%;padding:12px;border-radius:8px;border:1px solid #00e5ff55;background:#070b14;color:#fff;font-size:18px;text-align:center;letter-spacing:4px;box-sizing:border-box}}
button{{margin-top:14px;width:100%;padding:12px;border:0;border-radius:8px;background:#ff3b5c;color:#fff;font-weight:700;font-size:15px;cursor:pointer}}
.err{{background:#ff3b5c22;border:1px solid #ff3b5c;color:#ff94a8;padding:8px;border-radius:8px;margin-bottom:12px;font-size:13px}}
</style></head><body>
<div class="box"><h2>JORDI Wi-Fi Drop</h2><p>Masukkan PIN yang tampil di terminal</p>{err_html}
<form method="POST" action="/auth"><input name="pin" type="password" inputmode="numeric" autofocus placeholder="PIN" required>
<button type="submit">Buka Akses</button></form></div></body></html>"""

    def _render_main_page(notice=""):
        items = []
        try:
            for name in sorted(os.listdir(shared_dir), key=lambda x: x.lower()):
                full = os.path.join(shared_dir, name)
                if os.path.isfile(full):
                    sz = format_bytes(os.path.getsize(full))
                    href = "/download/" + urllib.parse.quote(name)
                    items.append(
                        f'<tr><td class="fn">{html.escape(name)}</td>'
                        f'<td class="sz">{sz}</td>'
                        f'<td><a class="dl-btn" href="{href}" download>Download</a></td></tr>'
                    )
        except OSError:
            pass

        rows_html = "".join(items) or '<tr><td colspan="3" style="text-align:center;color:#8fa6c9">Belum ada file di folder ini.</td></tr>'
        notes_html = "".join(
            f'<div class="note-item"><span class="note-time">{html.escape(ts)}</span>'
            f'<div class="note-txt">{html.escape(txt)}</div></div>'
            for ts, txt in reversed(state_log["notes"][-10:])
        ) or '<div style="color:#8fa6c9;font-size:13px">Belum ada teks/link terkirim.</div>'

        notice_html = f'<div class="notice">{html.escape(notice)}</div>' if notice else ""

        return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JORDI Instant Wi-Fi File Drop</title>
<style>
:root{{--bg:#070b14;--panel:#0f192d;--cyan:#00e5ff;--red:#ff3b5c;--green:#2ee59d;--text:#eef5ff;--muted:#93a8c7}}
*{{box-sizing:border-box}}body{{margin:0;padding:18px 14px 48px;background:radial-gradient(circle at top,#122244,#070b14 60%);color:var(--text);font-family:system-ui,-apple-system,sans-serif}}
.wrap{{max-width:860px;margin:0 auto}}
.hdr{{background:var(--panel);border:1px solid var(--cyan);border-radius:14px;padding:18px 20px;margin-bottom:18px;box-shadow:0 0 24px rgba(0,229,255,.12)}}
.hdr h1{{margin:0 0 4px;font-size:20px;color:#fff}}.hdr h1 span{{color:var(--cyan)}}.hdr p{{margin:0;font-size:13px;color:var(--muted);word-break:break-all}}
.card{{background:var(--panel);border:1px solid rgba(0,229,255,.28);border-radius:12px;padding:16px 18px;margin-bottom:16px}}
.card h2{{margin:0 0 12px;font-size:15px;color:var(--cyan);letter-spacing:.5px}}
.notice{{background:rgba(46,229,157,.14);border:1px solid var(--green);color:#c2ffe5;padding:10px 14px;border-radius:9px;margin-bottom:14px;font-size:13.5px}}
.drop-zone{{border:2px dashed rgba(0,229,255,.5);border-radius:10px;padding:18px;text-align:center;background:rgba(0,229,255,.04)}}
input[type=file]{{width:100%;color:var(--text);margin-bottom:10px}}
.btn{{background:var(--red);color:#fff;border:0;padding:10px 18px;border-radius:8px;font-weight:700;font-size:14px;cursor:pointer}}
.btn-cyan{{background:#00b8d4;color:#05101a}}
.prog{{display:none;margin-top:10px;background:#070b14;border-radius:6px;overflow:hidden;height:18px;border:1px solid #00e5ff44}}
.prog-bar{{height:100%;width:0;background:linear-gradient(90deg,#00e5ff,#2ee59d);transition:width .15s;font-size:11px;font-weight:700;color:#05101a;text-align:center;line-height:18px}}
table{{width:100%;border-collapse:collapse;font-size:13.5px}}th{{text-align:left;padding:8px;color:var(--cyan);border-bottom:1px solid rgba(0,229,255,.3)}}
td{{padding:9px 8px;border-bottom:1px solid rgba(255,255,255,.06)}}.fn{{word-break:break-word}}.sz{{white-space:nowrap;color:var(--muted)}}
.dl-btn{{display:inline-block;padding:5px 11px;border-radius:6px;background:rgba(0,229,255,.15);border:1px solid var(--cyan);color:var(--cyan);text-decoration:none;font-size:12px;font-weight:700}}
textarea{{width:100%;min-height:68px;background:#070b14;color:#fff;border:1px solid rgba(0,229,255,.35);border-radius:8px;padding:10px;font-family:inherit;font-size:14px;margin-bottom:8px}}
.note-item{{background:#081020;border:1px solid rgba(255,255,255,.08);border-radius:8px;padding:8px 11px;margin-top:8px}}
.note-time{{font-size:11px;color:var(--cyan)}}.note-txt{{margin-top:2px;font-size:13.5px;white-space:pre-wrap;word-break:break-word}}
footer{{text-align:center;color:var(--muted);font-size:12px;margin-top:20px}}
</style></head><body><div class="wrap">
<div class="hdr"><h1>JORDI <span>Wi-Fi File Drop</span></h1><p>Folder aktif: {html.escape(shared_dir)}</p></div>
{notice_html}
<div class="card"><h2>&#128228; Upload File ke Perangkat Ini (Multi-File)</h2>
<div class="drop-zone">
  <form id="upForm" method="POST" action="/upload" enctype="multipart/form-data">
    <input id="fileIn" type="file" name="files" multiple required>
    <button class="btn" type="submit">Kirim File Sekarang</button>
  </form>
  <div class="prog" id="progBox"><div class="prog-bar" id="progBar">0%</div></div>
</div></div>

<div class="card"><h2>&#128229; Download File ({len(items)} file tersedia)</h2>
<div style="overflow-x:auto"><table><thead><tr><th>Nama File</th><th>Ukuran</th><th>Aksi</th></tr></thead>
<tbody>{rows_html}</tbody></table></div></div>

<div class="card"><h2>&#128203; Quick Text / Link Clipboard Drop</h2>
<form method="POST" action="/note">
  <textarea name="text" placeholder="Tempel link atau catatan untuk dikirim ke perangkat lawan..." required></textarea>
  <button class="btn btn-cyan" type="submit">Kirim Teks</button>
</form>
{notes_html}
</div>
<footer>JORDI All-in-One Toolbox &bull; Created by {html.escape(OPERATOR_NAME)}</footer>
</div>
<script>
const f=document.getElementById('upForm'),fi=document.getElementById('fileIn'),pb=document.getElementById('progBox'),bar=document.getElementById('progBar');
f.addEventListener('submit',function(e){{
  if(!fi.files.length)return;
  e.preventDefault();
  const fd=new FormData();
  for(const file of fi.files)fd.append('files',file);
  const xhr=new XMLHttpRequest();
  xhr.open('POST','/upload');
  pb.style.display='block';
  xhr.upload.onprogress=function(ev){{if(ev.lengthComputable){{const p=Math.round(ev.loaded/ev.total*100);bar.style.width=p+'%';bar.textContent=p+'%';}}}};
  xhr.onload=function(){{location.href='/?msg='+encodeURIComponent('Upload selesai!');}};
  xhr.onerror=function(){{alert('Upload gagal, cek koneksi Wi-Fi.');}};
  xhr.send(fd);
}});
</script></body></html>"""

    class DropHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format_str, *args):
            # Suppress noisy default HTTP logs; we print clean transfer events instead
            return

        def _send_html(self, body, status=200, extra_headers=None):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if not _is_authorized(self):
                self._send_html(_render_login_page())
                return

            if parsed.path == "/" or parsed.path == "":
                qs = urllib.parse.parse_qs(parsed.query)
                msg = qs.get("msg", [""])[0]
                self._send_html(_render_main_page(notice=msg))
                return

            if parsed.path.startswith("/download/"):
                req_name = urllib.parse.unquote(parsed.path[len("/download/") :])
                safe_base = os.path.basename(req_name)
                full_path = os.path.abspath(os.path.join(shared_dir, safe_base))
                if not full_path.startswith(os.path.abspath(shared_dir)) or not os.path.isfile(full_path):
                    self.send_error(404, "File not found")
                    return
                size = os.path.getsize(full_path)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{safe_base}"')
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(full_path, "rb") as fh:
                    while True:
                        chunk = fh.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                state_log["downloads"] += 1
                print(
                    f"  {CYAN}[DOWN]{RESET} {WHITE}{safe_base}{RESET} "
                    f"({format_bytes(size)}) -> {self.client_address[0]}"
                )
                return

            self.send_error(404)

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            length = int(self.headers.get("Content-Length", "0") or 0)
            body = self.rfile.read(length) if length > 0 else b""

            if parsed.path == "/auth":
                form = urllib.parse.parse_qs(body.decode("utf-8", errors="replace"))
                entered = form.get("pin", [""])[0].strip()
                if entered == pin_code:
                    self.send_response(303)
                    self.send_header("Set-Cookie", f"jordi_pin={pin_code}; Path=/; HttpOnly")
                    self.send_header("Location", "/")
                    self.end_headers()
                else:
                    self._send_html(_render_login_page("PIN salah! Coba lagi."), status=401)
                return

            if not _is_authorized(self):
                self._send_html(_render_login_page(), status=401)
                return

            if parsed.path == "/upload":
                ctype = self.headers.get("Content-Type", "")
                parts = parse_multipart_files(ctype, body)
                saved = []
                for _, raw_fn, data in parts:
                    if not raw_fn:
                        continue
                    safe_fn = _safe_filename(raw_fn)
                    dst, final_name = _unique_path(shared_dir, safe_fn)
                    with open(dst, "wb") as fout:
                        fout.write(data)
                    saved.append((final_name, len(data)))
                    state_log["uploads"] += 1
                    print(
                        f"  {GREEN}[UP]{RESET}   {WHITE}{final_name}{RESET} "
                        f"({format_bytes(len(data))}) <- {self.client_address[0]}"
                    )
                self.send_response(303)
                msg = f"Berhasil upload {len(saved)} file!" if saved else "Tidak ada file dipilih."
                self.send_header("Location", "/?msg=" + urllib.parse.quote(msg))
                self.end_headers()
                return

            if parsed.path == "/note":
                form = urllib.parse.parse_qs(body.decode("utf-8", errors="replace"))
                txt = form.get("text", [""])[0].strip()
                if txt:
                    ts = time.strftime("%H:%M:%S")
                    state_log["notes"].append((ts, txt))
                    print(
                        f"  {YELLOW}[TEXT]{RESET} {WHITE}{txt[:70]}{RESET} "
                        f"<- {self.client_address[0]}"
                    )
                self.send_response(303)
                self.send_header("Location", "/?msg=" + urllib.parse.quote("Teks terkirim!"))
                self.end_headers()
                return

            self.send_error(404)

    return DropHandler


def start_drop_server(shared_dir, port=8000, pin_code=""):
    """Start threaded Wi-Fi File Drop server in background and return (server, thread, actual_port, state_log)."""
    os.makedirs(shared_dir, exist_ok=True)
    actual_port = _find_free_port(port)
    state_log = {"uploads": 0, "downloads": 0, "notes": []}
    handler_cls = _build_handler(shared_dir, pin_code, state_log)
    server = _ThreadedHTTPServer(("0.0.0.0", actual_port), handler_cls)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, actual_port, state_log


def run():
    """Interactive Instant Wi-Fi File Drop launcher."""
    try:
        clear_screen()
        display_banner("INSTANT WI-FI FILE DROP (PC <-> PHONE)")
        default_dir = get_downloads_dir()
        os.makedirs(default_dir, exist_ok=True)

        print(
            f"{CYAN}{BOLD}[*]{RESET} {WHITE}Share & receive files over local Wi-Fi (no cables, no compression, no internet needed!){RESET}\n"
        )
        raw_dir = prompt_input(f"Folder to share/receive (Enter for {default_dir}, 0 to cancel)").strip().strip('"').strip("'")
        if raw_dir.lower() in ("0", "back", "exit"):
            return
        shared_dir = os.path.abspath(os.path.expanduser(raw_dir)) if raw_dir else default_dir
        if not os.path.isdir(shared_dir):
            if prompt_yes_no(f"Folder '{shared_dir}' does not exist. Create it?", default=True):
                os.makedirs(shared_dir, exist_ok=True)
            else:
                return

        pin_code = ""
        if prompt_yes_no("Protect access with a 4-digit PIN?", default=False):
            custom_pin = prompt_input("Enter PIN (or Enter for random 4-digit PIN)").strip()
            pin_code = custom_pin if custom_pin else f"{secrets.randbelow(9000) + 1000}"

        local_ip = get_local_ipv4()
        server, _, port, state_log = start_drop_server(shared_dir, port=8000, pin_code=pin_code)
        url = f"http://{local_ip}:{port}/"
        qr_url = f"{url}?pin={pin_code}" if pin_code else url

        try:
            clear_screen()
            display_banner("WI-FI FILE DROP :: LIVE TRANSFER SERVER")
            print(f"  {GREEN}{BOLD}[ONLINE]{RESET} {WHITE}Open on Phone / PC (same Wi-Fi):{RESET} {CYAN}{BOLD}{url}{RESET}")
            print(f"  {CYAN}{BOLD}[FOLDER]{RESET} {WHITE}{shared_dir}{RESET}")
            if pin_code:
                print(f"  {YELLOW}{BOLD}[PIN]   {RESET} {RED}{BOLD}{pin_code}{RESET} {WHITE}(auto-included in QR below){RESET}")
            print(f"\n  {CYAN}[SCAN]{RESET} {WHITE}Scan QR with Phone Camera to open Web Transfer UI:{RESET}\n")
            print(render_qr_terminal(encode_qr_matrix(qr_url)))
            print(
                f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Live Transfer Log (Press {RED}{BOLD}Ctrl+C{RESET}{WHITE} to stop server):{RESET}\n"
            )
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            print()
        finally:
            server.shutdown()
            server.server_close()

        render_card(
            "[ WI-FI FILE DROP SESSION ENDED ]",
            [
                ("Folder", shared_dir, CYAN),
                ("Files Uploaded", str(state_log["uploads"]), GREEN),
                ("Files Downloaded", str(state_log["downloads"]), CYAN),
                ("Texts Received", str(len(state_log["notes"])), WHITE),
            ],
            GREEN,
        )
        pause_and_return()
    except (KeyboardInterrupt, EOFError):
        print()
