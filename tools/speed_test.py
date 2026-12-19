#!/usr/bin/env python3
"""
[2] Internet Speed Test Diagnostic Module (Ping / Jitter / Download / Upload)
Created By: Jordi Si Kasep Soleh
"""

import json
import sys
import time
import urllib.error
import urllib.request

from tools.report_exporter import record_diagnostic
from tools.ui import (
    BOLD,
    CYAN,
    DEFAULT_HEADERS,
    GREEN,
    OPERATOR_NAME,
    RED,
    RESET,
    WHITE,
    YELLOW,
    clear_screen,
    display_banner,
    get_wib_timestamp,
    pause_and_return,
    prompt_yes_no,
    render_card,
)

CF_META_URL = "https://speed.cloudflare.com/meta"
CF_DOWN_URL = "https://speed.cloudflare.com/__down?bytes={size}"
CF_UP_URL = "https://speed.cloudflare.com/__up"
FALLBACK_PING_URL = "https://www.google.com/generate_204"
FALLBACK_IP_URL = "https://api.ipify.org?format=json"

DOWNLOAD_BYTES = 10 * 1024 * 1024  # 10 MB download test
UPLOAD_BYTES = 4 * 1024 * 1024     # 4 MB upload test
CHUNK_SIZE = 65536                 # 64 KB chunks


def _fetch_network_meta():
    """Fetch public IP, ISP/organization, and edge city metadata."""
    try:
        headers = dict(DEFAULT_HEADERS)
        headers["Referer"] = "https://speed.cloudflare.com/"
        req = urllib.request.Request(CF_META_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        client_ip = data.get("clientIp") or "Unknown"
        isp = data.get("asOrganization") or "Unknown ISP"
        city = data.get("city") or ""
        country = data.get("country") or ""
        loc = ", ".join(p for p in (city, country) if p) or "Unknown"
        raw_colo = data.get("colo")
        if isinstance(raw_colo, dict):
            colo_city = raw_colo.get("city") or ""
            iata = raw_colo.get("iata") or ""
            colo_label = ", ".join(p for p in (colo_city, iata) if p) or "Edge"
        else:
            colo_label = str(raw_colo) if raw_colo else "Edge"
        return {
            "ip": client_ip,
            "isp": isp,
            "location": loc,
            "server": f"Cloudflare Edge ({colo_label})",
        }
    except Exception:
        pass

    # Fallback IP / ISP lookup
    try:
        req = urllib.request.Request(
            "http://ip-api.com/json/?fields=query,isp,city,country",
            headers=DEFAULT_HEADERS,
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        city = data.get("city") or ""
        country = data.get("country") or ""
        loc = ", ".join(p for p in (city, country) if p) or "Unknown"
        return {
            "ip": data.get("query") or "Unknown",
            "isp": data.get("isp") or "Unknown",
            "location": loc,
            "server": "Cloudflare Edge",
        }
    except Exception:
        client_ip = "Unknown"
        try:
            req = urllib.request.Request(FALLBACK_IP_URL, headers=DEFAULT_HEADERS)
            with urllib.request.urlopen(req, timeout=6) as resp:
                client_ip = json.loads(resp.read().decode("utf-8")).get("ip", "Unknown")
        except Exception:
            pass
        return {
            "ip": client_ip,
            "isp": "Unknown",
            "location": "Unknown",
            "server": "Cloudflare Edge",
        }


def _measure_ping(samples=6):
    """Measure average HTTP latency (ms) and jitter (ms)."""
    url = CF_DOWN_URL.format(size=0)
    rtts = []

    for i in range(samples):
        sys.stdout.write(
            f"\r{RED}{BOLD}[*]{RESET} {WHITE}Measuring Ping & Jitter...{RESET} "
            f"{CYAN}[{i + 1}/{samples}]{RESET}"
        )
        sys.stdout.flush()

        probe_url = f"{url}&t={time.time_ns()}"
        req = urllib.request.Request(probe_url, headers=DEFAULT_HEADERS)
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
            rtt_ms = (time.perf_counter() - t0) * 1000.0
            rtts.append(rtt_ms)
        except Exception:
            # Try fallback endpoint once if Cloudflare endpoint fails
            if not rtts and i == 0:
                req_fb = urllib.request.Request(FALLBACK_PING_URL, headers=DEFAULT_HEADERS)
                t0 = time.perf_counter()
                with urllib.request.urlopen(req_fb, timeout=10) as resp:
                    resp.read()
                rtts.append((time.perf_counter() - t0) * 1000.0)
                url = FALLBACK_PING_URL
            else:
                raise

    sys.stdout.write("\r" + (" " * 74) + "\r")
    sys.stdout.flush()

    # Drop the first cold TLS handshake if we have enough samples
    steady = rtts[1:] if len(rtts) > 2 else rtts
    avg_ping = sum(steady) / len(steady)
    min_ping = min(steady)
    if len(steady) > 1:
        deltas = [abs(steady[i] - steady[i - 1]) for i in range(1, len(steady))]
        jitter = sum(deltas) / len(deltas)
    else:
        jitter = 0.0

    return avg_ping, min_ping, jitter


def _measure_download():
    """Measure download throughput in Mbps with live inline progress."""
    url = CF_DOWN_URL.format(size=DOWNLOAD_BYTES)
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    frames = ["[|]", "[/]", "[-]", "[\\]"]
    downloaded = 0
    step = 0
    start = time.perf_counter()

    with urllib.request.urlopen(req, timeout=25) as resp:
        while True:
            chunk = resp.read(CHUNK_SIZE)
            if not chunk:
                break
            downloaded += len(chunk)
            elapsed = max(time.perf_counter() - start, 0.001)
            mbps = (downloaded * 8.0) / (elapsed * 1_000_000.0)
            pct = min(100, int((downloaded / DOWNLOAD_BYTES) * 100))
            filled = int((pct / 100) * 16)
            bar = "#" * filled + "." * (16 - filled)
            frame = frames[step % len(frames)]
            step += 1
            sys.stdout.write(
                f"\r{RED}{BOLD}{frame}{RESET} {WHITE}Testing Download...{RESET} "
                f"{CYAN}[{bar}]{RESET} {GREEN}{BOLD}{mbps:6.2f} Mbps{RESET} ({pct:3d}%)"
            )
            sys.stdout.flush()

    total_elapsed = max(time.perf_counter() - start, 0.001)
    final_mbps = (downloaded * 8.0) / (total_elapsed * 1_000_000.0)
    sys.stdout.write("\r" + (" " * 76) + "\r")
    sys.stdout.flush()
    return final_mbps


def _measure_upload():
    """Measure upload throughput in Mbps."""
    payload = b"0" * UPLOAD_BYTES
    headers = dict(DEFAULT_HEADERS)
    headers["Content-Type"] = "application/octet-stream"
    headers["Content-Length"] = str(UPLOAD_BYTES)

    sys.stdout.write(
        f"\r{RED}{BOLD}[*]{RESET} {WHITE}Testing Upload (4.00 MB payload)...{RESET}"
    )
    sys.stdout.flush()

    req = urllib.request.Request(CF_UP_URL, data=payload, headers=headers, method="POST")
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=25) as resp:
        resp.read()
    elapsed = max(time.perf_counter() - start, 0.001)
    mbps = (UPLOAD_BYTES * 8.0) / (elapsed * 1_000_000.0)

    sys.stdout.write("\r" + (" " * 76) + "\r")
    sys.stdout.flush()
    return mbps


def _classify_speed(download_mbps):
    """Return a speed grade and color based on download Mbps."""
    if download_mbps >= 100.0:
        return "ULTRA FAST (GIGABIT / FIBER TIER)", f"{GREEN}{BOLD}"
    if download_mbps >= 30.0:
        return "FAST (HD STREAMING & GAMING READY)", f"{GREEN}{BOLD}"
    if download_mbps >= 10.0:
        return "MODERATE (STANDARD BROWSING)", f"{YELLOW}{BOLD}"
    return "SLOW (LIMITED BANDWIDTH)", f"{RED}{BOLD}"


def measure_speed_structured(progress_cb=None):
    """
    Crash-safe structured speed test for GUI callers.
    Never touches sys.stdout/print(); reports progress via optional progress_cb(stage, pct, message).
    Returns dict with ip, isp, location, server, avg_ping, min_ping, jitter, dl_mbps,
    ul_mbps, ul_display, grade, timestamp.
    """

    def _emit(stage, pct, msg):
        if progress_cb:
            try:
                progress_cb((stage, int(pct), str(msg)))
            except Exception:
                pass

    _emit("meta", 10, "Detecting server node & ISP...")
    meta = _fetch_network_meta()

    # Ping samples (6 probes, drop first cold TLS sample if > 2)
    url = CF_DOWN_URL.format(size=0)
    rtts = []
    samples = 6
    for i in range(samples):
        _emit("ping", 15 + int((i / samples) * 20), f"Ping sample {i + 1}/{samples}...")
        probe_url = f"{url}&t={time.time_ns()}"
        req = urllib.request.Request(probe_url, headers=DEFAULT_HEADERS)
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
            rtts.append((time.perf_counter() - t0) * 1000.0)
        except Exception:
            if not rtts and i == 0:
                req_fb = urllib.request.Request(FALLBACK_PING_URL, headers=DEFAULT_HEADERS)
                t0 = time.perf_counter()
                with urllib.request.urlopen(req_fb, timeout=10) as resp:
                    resp.read()
                rtts.append((time.perf_counter() - t0) * 1000.0)
                url = FALLBACK_PING_URL
            else:
                raise

    steady = rtts[1:] if len(rtts) > 2 else rtts
    avg_ping = sum(steady) / len(steady)
    min_ping = min(steady)
    if len(steady) > 1:
        deltas = [abs(steady[i] - steady[i - 1]) for i in range(1, len(steady))]
        jitter = sum(deltas) / len(deltas)
    else:
        jitter = 0.0

    # Download test
    _emit("download", 35, f"Ping {avg_ping:.1f} ms — starting download...")
    dl_url = CF_DOWN_URL.format(size=DOWNLOAD_BYTES)
    dl_req = urllib.request.Request(dl_url, headers=DEFAULT_HEADERS)
    downloaded = 0
    chunk_idx = 0
    dl_start = time.perf_counter()
    with urllib.request.urlopen(dl_req, timeout=25) as resp:
        while True:
            chunk = resp.read(CHUNK_SIZE)
            if not chunk:
                break
            downloaded += len(chunk)
            chunk_idx += 1
            if chunk_idx % 5 == 0:
                elapsed = max(time.perf_counter() - dl_start, 0.001)
                cur_mbps = (downloaded * 8.0) / (elapsed * 1_000_000.0)
                frac = min(1.0, downloaded / float(DOWNLOAD_BYTES))
                _emit("download", 35 + int(frac * 45), f"Downloading: {cur_mbps:.2f} Mbps")

    dl_elapsed = max(time.perf_counter() - dl_start, 0.001)
    dl_mbps = (downloaded * 8.0) / (dl_elapsed * 1_000_000.0)

    # Upload test
    _emit("upload", 82, f"Download {dl_mbps:.2f} Mbps — testing upload (4 MB)...")
    ul_mbps = None
    ul_display = "Unavailable"
    try:
        payload = b"0" * UPLOAD_BYTES
        headers = dict(DEFAULT_HEADERS)
        headers["Content-Type"] = "application/octet-stream"
        headers["Content-Length"] = str(UPLOAD_BYTES)
        ul_req = urllib.request.Request(CF_UP_URL, data=payload, headers=headers, method="POST")
        ul_start = time.perf_counter()
        with urllib.request.urlopen(ul_req, timeout=25) as resp:
            resp.read()
        ul_elapsed = max(time.perf_counter() - ul_start, 0.001)
        ul_mbps = (UPLOAD_BYTES * 8.0) / (ul_elapsed * 1_000_000.0)
        ul_display = f"{ul_mbps:.2f} Mbps"
    except Exception as up_exc:
        ul_display = f"Unavailable ({type(up_exc).__name__})"

    grade_text, _ = _classify_speed(dl_mbps)
    ts = get_wib_timestamp()

    record_diagnostic(
        module="Internet Speed Test",
        title=f"Speed Test ({dl_mbps:.2f} Mbps | {grade_text})",
        summary_rows=[
            ("Public IP", meta["ip"]),
            ("ISP / Org", meta["isp"]),
            ("Location", meta["location"]),
            ("Test Server", meta["server"]),
            ("Ping (Avg)", f"{avg_ping:.2f} ms (Min: {min_ping:.2f} ms)"),
            ("Jitter", f"{jitter:.2f} ms"),
            ("Download", f"{dl_mbps:.2f} Mbps"),
            ("Upload", ul_display),
            ("Rating", grade_text),
            ("Tested At", ts),
        ],
    )

    _emit("done", 100, "Complete")
    return {
        "ip": meta["ip"],
        "isp": meta["isp"],
        "location": meta["location"],
        "server": meta["server"],
        "avg_ping": avg_ping,
        "min_ping": min_ping,
        "jitter": jitter,
        "dl_mbps": dl_mbps,
        "ul_mbps": ul_mbps,
        "ul_display": ul_display,
        "grade": grade_text,
        "timestamp": ts,
    }


def run_speed_test():
    """Execute full internet speed diagnostic."""
    footer = f"Tested by {OPERATOR_NAME}"
    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Initializing global speed test server...{RESET}")
    meta = _fetch_network_meta()
    print(
        f"{CYAN}{BOLD}[+]{RESET} {WHITE}Server Node  :{RESET} {WHITE}{BOLD}{meta['server']}{RESET}\n"
        f"{CYAN}{BOLD}[+]{RESET} {WHITE}Public IP    :{RESET} {CYAN}{meta['ip']}{RESET} "
        f"({WHITE}{meta['isp']}{RESET})\n"
    )

    try:
        avg_ping, min_ping, jitter = _measure_ping()
        print(
            f"{GREEN}{BOLD}[+]{RESET} {WHITE}Ping Result  :{RESET} "
            f"{GREEN}{BOLD}{avg_ping:.2f} ms{RESET} (min {min_ping:.2f} ms | jitter {jitter:.2f} ms)"
        )

        dl_mbps = _measure_download()
        print(
            f"{GREEN}{BOLD}[+]{RESET} {WHITE}Download     :{RESET} "
            f"{GREEN}{BOLD}{dl_mbps:.2f} Mbps{RESET}"
        )

        try:
            ul_mbps = _measure_upload()
            ul_display = f"{ul_mbps:.2f} Mbps"
            print(
                f"{GREEN}{BOLD}[+]{RESET} {WHITE}Upload       :{RESET} "
                f"{GREEN}{BOLD}{ul_mbps:.2f} Mbps{RESET}"
            )
        except Exception as up_exc:
            ul_display = f"Unavailable ({type(up_exc).__name__})"
            print(
                f"{YELLOW}{BOLD}[!]{RESET} {WHITE}Upload       :{RESET} "
                f"{YELLOW}Skipped ({up_exc}){RESET}"
            )

        grade_text, grade_color = _classify_speed(dl_mbps)
        rows = [
            ("Public IP", meta["ip"], CYAN),
            ("ISP / Org", meta["isp"], WHITE),
            ("Location", meta["location"], WHITE),
            ("Test Server", meta["server"], WHITE),
            ("Ping (Avg)", f"{avg_ping:.2f} ms (Min: {min_ping:.2f} ms)", f"{GREEN}{BOLD}"),
            ("Jitter", f"{jitter:.2f} ms", WHITE),
            ("Download", f"{dl_mbps:.2f} Mbps", f"{GREEN}{BOLD}"),
            ("Upload", ul_display, f"{CYAN}{BOLD}"),
            ("Rating", grade_text, grade_color),
            ("Tested At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ SPEED TEST DIAGNOSTIC RESULT ]", rows, GREEN, footer=footer)
        record_diagnostic(
            module="Internet Speed Test",
            title=f"Speed Test ({dl_mbps:.2f} Mbps | {grade_text})",
            summary_rows=[(k, v) for k, v, _ in rows],
        )
        print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Result logged to Report Exporter [R].{RESET}\n")

    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        err_text = str(exc)
        note = "Unable to reach speed test server. Check internet connection."
        if "CERTIFICATE_VERIFY_FAILED" in err_text or "SSL" in err_text.upper():
            note = "SSL verification failed on speed test endpoint (local Windows root CA missing)."
        rows = [
            ("Status", "SPEED TEST FAILED", f"{RED}{BOLD}"),
            ("Description", note, YELLOW),
            ("Detail", err_text, WHITE),
            ("Tested At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ SPEED TEST ERROR ]", rows, RED, footer=footer)


def run():
    """Interactive loop for the Internet Speed Test module."""
    try:
        while True:
            clear_screen()
            display_banner("INTERNET SPEED TEST DIAGNOSTIC")
            run_speed_test()
            if not prompt_yes_no("Run speed test again?"):
                return
    except (KeyboardInterrupt, EOFError):
        print()
        pause_and_return()
