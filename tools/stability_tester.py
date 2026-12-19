#!/usr/bin/env python3
"""
[2] Website Stability & Multi-Ping Analyzer Module
Created By: Jordi Si Kasep Soleh

Performs multi-layer stability diagnostics combining:
- DNS resolution timing
- OS ICMP ping preflight (detects ICMP reachability vs firewall filtering)
- Repeated Layer-4 TCP handshake probes + Layer-7 HTTP/S TTFB probes
- SRE-grade statistics: Availability, Packet/Request Loss, Min/Avg/P50/P95/Max,
  Jitter, Standard Deviation, Spike Detection, ASCII Latency Timeline,
  0-100 Stability Score, Verdict Grade, and automated Root-Cause Diagnosis.
"""

import math
import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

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
    display_banner,
    get_box_width,
    get_wib_timestamp,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    scanning_animation,
)

TCP_TIMEOUT = 5.0
HTTP_TIMEOUT = 8.0


def _normalize_target(raw_input):
    """Normalize target URL and extract (url, hostname, port, error)."""
    target = raw_input.strip()
    if not target:
        return None, None, None, "Target link cannot be empty."

    url = target if target.lower().startswith(("http://", "https://")) else "https://" + target
    parsed = urllib.parse.urlparse(url)
    try:
        port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    except ValueError:
        return url, None, None, "Invalid port number specified in URL."

    hostname = parsed.hostname
    if not hostname or " " in parsed.netloc:
        return url, None, None, "Invalid domain or URL format."

    return url, hostname, port, None


def _run_icmp_preflight(ip_address, count=4):
    """Run a quick OS ICMP ping check to see if ICMP is open or filtered."""
    cmd = (
        ["ping", "-n", str(count), "-w", "1500", ip_address]
        if os.name == "nt"
        else ["ping", "-c", str(count), "-W", "2", ip_address]
    )
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=NO_WINDOW_FLAGS,
        )
        out = proc.stdout or ""
        # Extract reply times (e.g. "time=24ms" or "time<1ms" or "waktu=24ms")
        times = []
        for match in re.finditer(r"(?:time|waktu)\s*([=<])\s*(\d+(?:\.\d+)?)\s*ms", out, re.IGNORECASE):
            op, num = match.group(1), float(match.group(2))
            times.append(0.5 if op == "<" else num)

        if times:
            avg_icmp = sum(times) / len(times)
            loss = max(0, count - len(times))
            return f"{len(times)}/{count} replies (Avg {avg_icmp:.1f} ms, Loss {loss})", GREEN
        return "Filtered / Blocked by Firewall (0 replies)", YELLOW
    except Exception:
        return "Unavailable", YELLOW


def _tcp_probe(ip_address, port):
    """Measure pure TCP 3-way handshake latency in ms."""
    t0 = time.perf_counter()
    try:
        sock = socket.create_connection((ip_address, port), timeout=TCP_TIMEOUT)
        latency_ms = (time.perf_counter() - t0) * 1000.0
        sock.close()
        return latency_ms, None
    except Exception as exc:
        return None, type(exc).__name__


def _http_probe(url):
    """Measure HTTP/S response latency (ms) and status code with cache bypass."""
    headers = dict(DEFAULT_HEADERS)
    headers["Cache-Control"] = "no-cache, no-store"
    headers["Pragma"] = "no-cache"

    req = urllib.request.Request(url, headers=headers)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
            # Read first small chunk to confirm real TTFB payload delivery
            resp.read(1024)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return latency_ms, resp.getcode(), getattr(resp, "reason", "OK") or "OK", None
    except urllib.error.HTTPError as err:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        code, reason = err.code, err.reason or "HTTP Error"
        err.close()
        return latency_ms, code, reason, None
    except (socket.timeout, TimeoutError):
        return None, None, "Timeout", "Timeout"
    except urllib.error.URLError as err:
        reason_str = str(err.reason)
        if "SSL" in reason_str.upper() or "CERTIFICATE" in reason_str.upper():
            return None, None, "SSL Error", "SSL Certificate Error"
        if isinstance(err.reason, (socket.timeout, TimeoutError)):
            return None, None, "Timeout", "Timeout"
        return None, None, "Unreachable", reason_str[:48]
    except Exception as exc:
        return None, None, "Error", str(exc)[:48]


def _percentile(sorted_vals, pct):
    """Compute linear-interpolated percentile (e.g. 50, 95) from sorted values."""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] + (k - f) * (sorted_vals[c] - sorted_vals[f])


def _build_sparkline(probes, max_chars=44):
    """Build a pure-ASCII latency timeline sparkline across all probes."""
    if not probes:
        return "-"

    # Downsample if probe count exceeds available line width
    step = max(1, math.ceil(len(probes) / max_chars))
    sampled = probes[::step][:max_chars]

    valid = [p["http_ms"] for p in sampled if p["http_ms"] is not None and p["healthy"]]
    if not valid:
        return "X" * len(sampled)

    low = min(valid)
    high = max(valid)
    span = max(high - low, 1.0)
    levels = "_.-=+*#"

    chars = []
    for p in sampled:
        if p["http_ms"] is None or not p["healthy"]:
            chars.append("X")
        else:
            norm = (p["http_ms"] - low) / span
            idx = min(len(levels) - 1, max(0, int(round(norm * (len(levels) - 1)))))
            chars.append(levels[idx])
    return "".join(chars)


def _analyze_stability(probes):
    """Compute SRE statistics, 0-100 stability score, verdict, and diagnosis."""
    total = len(probes)
    http_ok = [p["http_ms"] for p in probes if p["http_ms"] is not None and p["healthy"]]
    tcp_ok = [p["tcp_ms"] for p in probes if p["tcp_ms"] is not None]
    status_counts = Counter(p["status_label"] for p in probes)

    ok_count = len(http_ok)
    drop_count = total - ok_count
    uptime_pct = (ok_count / total * 100.0) if total else 0.0
    loss_pct = 100.0 - uptime_pct

    server_5xx = sum(1 for p in probes if p["status_code"] is not None and 500 <= p["status_code"] < 600)
    client_4xx = sum(1 for p in probes if p["status_code"] is not None and 400 <= p["status_code"] < 500)
    ssl_errors = sum(1 for p in probes if p["error"] == "SSL Certificate Error")

    if http_ok:
        sorted_http = sorted(http_ok)
        min_ms = sorted_http[0]
        max_ms = sorted_http[-1]
        avg_ms = sum(sorted_http) / len(sorted_http)
        p50_ms = _percentile(sorted_http, 50)
        p95_ms = _percentile(sorted_http, 95)
        variance = sum((x - avg_ms) ** 2 for x in sorted_http) / len(sorted_http)
        stddev_ms = math.sqrt(variance)
        if len(http_ok) > 1:
            deltas = [abs(http_ok[i] - http_ok[i - 1]) for i in range(1, len(http_ok))]
            jitter_ms = sum(deltas) / len(deltas)
        else:
            jitter_ms = 0.0

        spike_threshold = max(p50_ms * 2.2, p50_ms + 200.0)
        spikes = sum(1 for x in http_ok if x > spike_threshold or x > 1000.0)
    else:
        min_ms = max_ms = avg_ms = p50_ms = p95_ms = stddev_ms = jitter_ms = 0.0
        spikes = 0

    tcp_avg = (sum(tcp_ok) / len(tcp_ok)) if tcp_ok else None

    # Weighted 0-100 Stability Score
    if ok_count == 0:
        score = 0
    else:
        raw_score = 100.0
        raw_score -= loss_pct * 2.2
        if jitter_ms > 15.0:
            raw_score -= min(22.0, (jitter_ms - 15.0) * 0.28)
        if p95_ms > 300.0:
            raw_score -= min(18.0, (p95_ms - 300.0) * 0.025)
        raw_score -= min(16.0, spikes * 4.0)
        if server_5xx > 0:
            raw_score -= min(15.0, server_5xx * 5.0)
        if len(status_counts) > 1 and ok_count > 0:
            raw_score -= 6.0  # Inconsistent status flapping
        score = int(round(max(0.0, min(100.0, raw_score))))

    if score >= 90:
        grade, verdict, color = "A", "VERY STABLE", GREEN
    elif score >= 75:
        grade, verdict, color = "B", "STABLE", GREEN
    elif score >= 55:
        grade, verdict, color = "C", "MODERATE / FLUCTUATING", YELLOW
    elif score >= 30:
        grade, verdict, color = "D", "UNSTABLE", RED
    else:
        grade, verdict, color = "F", "CRITICAL / DOWN", RED

    # Build intelligent Root-Cause Diagnosis notes
    notes = []
    if ok_count == 0:
        if ssl_errors == total:
            notes.append(
                "All HTTPS probes failed local SSL certificate verification (TCP may still be reachable)."
            )
        elif tcp_ok:
            notes.append(
                f"TCP port is reachable (avg {tcp_avg:.1f} ms), but HTTP requests failed or returned errors."
            )
        else:
            notes.append(
                "Target failed all probes. Server appears offline, unreachable, or blocking traffic."
            )
    else:
        if loss_pct == 0:
            notes.append("Zero request loss across all probes.")
        elif loss_pct < 10:
            notes.append(f"Minor instability: {drop_count}/{total} probes dropped ({loss_pct:.1f}% loss).")
        else:
            notes.append(
                f"High drop rate ({loss_pct:.1f}% loss) indicating severe congestion, server overload, or rate-limiting."
            )

        if jitter_ms <= 20:
            notes.append(f"Very smooth response timing (jitter {jitter_ms:.1f} ms).")
        elif jitter_ms <= 60:
            notes.append(f"Moderate timing variance (jitter {jitter_ms:.1f} ms).")
        else:
            notes.append(f"High jitter ({jitter_ms:.1f} ms) - connection fluctuates noticeably.")

        if spikes > 0:
            notes.append(f"Detected {spikes} latency spike(s) significantly above median ({p50_ms:.0f} ms).")

        if tcp_avg is not None and tcp_avg < 80 and avg_ms > tcp_avg * 4 and avg_ms > 350:
            notes.append(
                f"Network path is fast (TCP avg {tcp_avg:.1f} ms), but backend HTTP processing is slow (avg {avg_ms:.1f} ms)."
            )

        if server_5xx > 0:
            notes.append(f"Server returned {server_5xx} HTTP 5xx error(s) - backend service instability detected.")
        if client_4xx > 0:
            notes.append(
                f"Server returned HTTP 4xx on {client_4xx} probe(s) (may indicate WAF/bot-filter or missing page)."
            )

    return {
        "total": total,
        "ok_count": ok_count,
        "drop_count": drop_count,
        "uptime_pct": uptime_pct,
        "loss_pct": loss_pct,
        "min_ms": min_ms,
        "avg_ms": avg_ms,
        "p50_ms": p50_ms,
        "p95_ms": p95_ms,
        "max_ms": max_ms,
        "jitter_ms": jitter_ms,
        "stddev_ms": stddev_ms,
        "spikes": spikes,
        "tcp_avg": tcp_avg,
        "score": score,
        "grade": grade,
        "verdict": verdict,
        "color": color,
        "sparkline": _build_sparkline(probes, max_chars=24 if get_box_width() < 56 else 40),
        "diagnosis": " ".join(notes),
        "status_summary": ", ".join(f"{k} ({v}x)" for k, v in status_counts.most_common(3)),
    }


def _export_report(url, hostname, ip_address, dns_ms, icmp_summary, stats, probes):
    """Export detailed stability report & raw probe log to a .txt file."""
    safe_host = re.sub(r"[^a-zA-Z0-9._-]", "_", hostname)
    tag = time.strftime("%Y%m%d_%H%M%S")
    filepath = os.path.abspath(f"stability_report_{safe_host}_{tag}.txt")

    tcp_avg_line = f"{stats['tcp_avg']:.2f} ms" if stats["tcp_avg"] is not None else "N/A"
    lines = [
        "=" * 74,
        "WEBSITE STABILITY & MULTI-PING DIAGNOSTIC REPORT",
        f"Created By    : {OPERATOR_NAME}",
        f"Analyzed At   : {get_wib_timestamp()}",
        "=" * 74,
        f"Target URL    : {url}",
        f"Server IP     : {ip_address}",
        f"DNS Lookup    : {dns_ms:.2f} ms",
        f"ICMP Ping     : {icmp_summary}",
        f"Probes Sent   : {stats['total']} (OK: {stats['ok_count']} | Dropped: {stats['drop_count']})",
        f"Availability  : {stats['uptime_pct']:.1f}% (Loss: {stats['loss_pct']:.1f}%)",
        f"TCP Avg       : {tcp_avg_line}",
        (
            f"HTTP Latency  : Min {stats['min_ms']:.1f} ms | Avg {stats['avg_ms']:.1f} ms | "
            f"P50 {stats['p50_ms']:.1f} ms | P95 {stats['p95_ms']:.1f} ms | Max {stats['max_ms']:.1f} ms"
        ),
        f"Jitter / SD   : Jitter {stats['jitter_ms']:.2f} ms | StdDev {stats['stddev_ms']:.2f} ms",
        f"Spikes        : {stats['spikes']} detected",
        f"Timeline      : [{stats['sparkline']}]  (_ fast -> # slow, X drop)",
        f"Status Codes  : {stats['status_summary']}",
        f"Stability     : {stats['score']}/100 (GRADE {stats['grade']} :: {stats['verdict']})",
        f"Diagnosis     : {stats['diagnosis']}",
        "",
        "[ PER-PROBE TELEMETRY LOG ]",
    ]
    for p in probes:
        tcp_s = f"{p['tcp_ms']:6.1f} ms" if p["tcp_ms"] is not None else "    FAIL"
        http_s = f"{p['http_ms']:6.1f} ms" if p["http_ms"] is not None else "    FAIL"
        lines.append(
            f"#{p['seq']:02d} | TCP: {tcp_s} | HTTP: {http_s} | {p['status_label']:<16} | {p['tag']}"
        )

    with open(filepath, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return filepath


def _execute_stability_test(raw_target, probe_count, interval_sec, interactive=True):
    """Run full multi-layer stability test and render comprehensive report."""
    footer = f"Analyzed by {OPERATOR_NAME}"
    url, hostname, port, parse_err = _normalize_target(raw_target)

    if parse_err:
        rows = [
            ("Target URL", raw_target.strip() or "-", WHITE),
            ("Status", "INPUT ERROR (INVALID URL FORMAT)", f"{RED}{BOLD}"),
            ("Description", parse_err, YELLOW),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ STABILITY TEST :: INPUT ERROR ]", rows, RED, footer=footer)
        return {"ok": False, "error": parse_err, "url": raw_target.strip() or "-"}

    print(
        f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Target Locked :{RESET} {WHITE}{BOLD}{url}{RESET} "
        f"({CYAN}{probe_count} probes{RESET} @ {WHITE}{interval_sec}s interval{RESET})"
    )

    # 1. DNS Lookup Timing
    if interactive:
        scanning_animation("Resolving DNS & Server IP...")
    t_dns = time.perf_counter()
    try:
        ip_address = socket.gethostbyname(hostname)
        dns_ms = (time.perf_counter() - t_dns) * 1000.0
    except (socket.gaierror, UnicodeError, OSError) as exc:
        rows = [
            ("Target URL", url, WHITE),
            ("Status", "DNS ERROR (UNRESOLVABLE)", f"{RED}{BOLD}"),
            ("Stability", "0/100 (GRADE F :: UNREACHABLE)", f"{RED}{BOLD}"),
            ("Diagnosis", f"Domain failed DNS resolution: {exc}", YELLOW),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ STABILITY REPORT :: DNS FAILURE ]", rows, RED, footer=footer)
        return {"ok": False, "error": f"DNS failure: {exc}", "url": url}

    print(
        f"{CYAN}{BOLD}[+]{RESET} {WHITE}DNS Resolved  :{RESET} "
        f"{CYAN}{hostname}{RESET} -> {WHITE}{BOLD}{ip_address}{RESET} ({GREEN}{dns_ms:.1f} ms{RESET})"
    )

    # 2. ICMP Preflight
    if interactive:
        scanning_animation("Running ICMP Ping Preflight...", duration=0.45)
    icmp_summary, icmp_color = _run_icmp_preflight(ip_address, count=4)
    print(f"{CYAN}{BOLD}[+]{RESET} {WHITE}ICMP Preflight:{RESET} {icmp_color}{icmp_summary}{RESET}\n")

    # 3. Multi-Probe TCP + HTTP Series
    stream_hdr = (
        "--- LIVE MULTI-LAYER PROBE STREAM (Press Ctrl+C to finish early) ---"
        if interactive
        else "--- MULTI-LAYER PROBE STREAM (TCP HANDSHAKE + HTTP TTFB) ---"
    )
    print(f"{CYAN}{BOLD}{stream_hdr}{RESET}")
    probes = []
    running_http = []

    try:
        for seq in range(1, probe_count + 1):
            tcp_ms, tcp_err = _tcp_probe(ip_address, port)
            http_ms, code, reason, http_err = _http_probe(url)

            # Classify probe health
            healthy = http_ms is not None and code is not None and code < 500
            status_label = f"HTTP {code}" if code is not None else (reason or "DROP")

            if not healthy:
                tag = "DROP" if code is None else f"ERR {code}"
                tag_color = f"{RED}{BOLD}"
            else:
                running_http.append(http_ms)
                baseline = sorted(running_http)[len(running_http) // 2]
                if len(running_http) >= 3 and (http_ms > max(baseline * 2.2, baseline + 200.0) or http_ms > 1000.0):
                    tag = "SPIKE"
                    tag_color = f"{YELLOW}{BOLD}"
                elif code >= 400:
                    tag = f"WARN {code}"
                    tag_color = f"{YELLOW}{BOLD}"
                else:
                    tag = "OK"
                    tag_color = f"{GREEN}{BOLD}"

            probes.append(
                {
                    "seq": seq,
                    "tcp_ms": tcp_ms,
                    "http_ms": http_ms,
                    "status_code": code,
                    "status_label": status_label,
                    "error": http_err or tcp_err,
                    "healthy": healthy,
                    "tag": tag,
                }
            )

            tcp_disp = f"{tcp_ms:5.0f}ms" if tcp_ms is not None else " FAIL "
            http_disp = f"{http_ms:5.0f}ms" if http_ms is not None else " FAIL "
            if get_box_width() >= 62:
                tcp_disp = f"{tcp_ms:6.1f} ms" if tcp_ms is not None else "    FAIL "
                http_disp = f"{http_ms:6.1f} ms" if http_ms is not None else "    FAIL "
                print(
                    f"  {CYAN}[#{seq:02d}/{probe_count:02d}]{RESET} "
                    f"{WHITE}TCP:{RESET} {CYAN}{tcp_disp}{RESET} | "
                    f"{WHITE}HTTP:{RESET} {WHITE}{BOLD}{http_disp}{RESET} | "
                    f"{WHITE}{status_label:<11}{RESET} | {tag_color}[{tag}]{RESET}"
                )
            else:
                print(
                    f" {CYAN}#{seq:02d}{RESET} "
                    f"T:{CYAN}{tcp_disp}{RESET} H:{WHITE}{BOLD}{http_disp}{RESET} "
                    f"{tag_color}[{tag}]{RESET}"
                )

            if seq < probe_count:
                time.sleep(interval_sec)
    except KeyboardInterrupt:
        print(f"\n{YELLOW}[!] Probing interrupted early. Generating report from {len(probes)} probe(s)...{RESET}")

    if not probes:
        return

    # 4. Statistical Analysis & Final Report Card
    stats = _analyze_stability(probes)
    tcp_str = f"{stats['tcp_avg']:.1f} ms" if stats["tcp_avg"] is not None else "Failed / Blocked"
    http_summary = (
        f"Min {stats['min_ms']:.0f} | Avg {stats['avg_ms']:.0f} | "
        f"P50 {stats['p50_ms']:.0f} | P95 {stats['p95_ms']:.0f} | Max {stats['max_ms']:.0f}"
        if stats["ok_count"] > 0
        else "No successful HTTP responses"
    )

    rows = [
        ("Target URL", url, WHITE),
        ("Server IP", f"{ip_address} (DNS: {dns_ms:.1f} ms)", CYAN),
        ("ICMP Ping", icmp_summary, icmp_color),
        (
            "Availability",
            f"{stats['uptime_pct']:.1f}% ({stats['ok_count']}/{stats['total']} OK | Loss {stats['loss_pct']:.1f}%)",
            f"{GREEN}{BOLD}" if stats["loss_pct"] == 0 else (f"{YELLOW}{BOLD}" if stats["loss_pct"] < 15 else f"{RED}{BOLD}"),
        ),
        ("TCP Handshake", f"Avg {tcp_str}", CYAN),
        ("HTTP Lat (ms)", http_summary, WHITE),
        ("Jitter / SD", f"Jitter {stats['jitter_ms']:.1f} ms | StdDev {stats['stddev_ms']:.1f} ms", WHITE),
        (
            "Spikes",
            f"{stats['spikes']} latency spike(s) detected",
            f"{GREEN}" if stats["spikes"] == 0 else f"{YELLOW}{BOLD}",
        ),
        ("Status Codes", stats["status_summary"], WHITE),
        ("Timeline", f"[{stats['sparkline']}]  (_ fast -> # slow, X drop)", CYAN),
        (
            "Score",
            f"{stats['score']}/100  (GRADE {stats['grade']} :: {stats['verdict']})",
            f"{stats['color']}{BOLD}",
        ),
        ("Diagnosis", stats["diagnosis"], WHITE),
        ("Analyzed At", get_wib_timestamp(), CYAN),
    ]

    render_card(
        f"[ STABILITY REPORT :: {stats['verdict']} ({stats['score']}/100) ]",
        rows,
        stats["color"],
        footer=footer,
    )

    if interactive and prompt_yes_no("Export full stability report & probe logs to a .txt file?", default=False):
        saved = _export_report(url, hostname, ip_address, dns_ms, icmp_summary, stats, probes)
        print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}Report saved to:{RESET} {CYAN}{saved}{RESET}\n")

    return {
        "ok": True,
        "url": url,
        "hostname": hostname,
        "ip": ip_address,
        "dns_ms": dns_ms,
        "icmp": icmp_summary,
        "stats": stats,
        "probes": probes,
    }


def run_stability_test(raw_target, probe_count=8, interval_sec=0.35):
    """Non-interactive entry point for GUI & automated callers (no input prompts)."""
    return _execute_stability_test(
        raw_target,
        max(1, int(probe_count)),
        max(0.05, float(interval_sec)),
        interactive=False,
    )


def run():
    """Interactive workflow for the Website Stability & Multi-Ping Analyzer."""
    try:
        while True:
            clear_screen()
            display_banner("WEBSITE STABILITY & MULTI-PING ANALYZER")
            print(
                f"{CYAN}{BOLD}[*]{RESET} {WHITE}Multi-layer ping analyzer (DNS + ICMP + TCP + HTTP TTFB) "
                f"with P95, jitter & stability grade.{RESET}\n"
            )

            target = prompt_input("Insert link")
            if not target:
                print(f"{YELLOW}[!] Input cannot be empty. Type '0' to return to menu.{RESET}")
                time.sleep(0.9)
                continue
            if target.lower() in ("0", "back", "menu", "exit", "quit"):
                return

            print(f"\n  {RED}{BOLD}[1]{RESET} {WHITE}Quick Check       (10 probes @ 0.3s interval){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Standard Analysis (20 probes @ 0.4s interval - Recommended){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Deep Stress Test  (40 probes @ 0.5s interval){RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Custom Probe Count (5 - 100 probes){RESET}\n")

            profile = prompt_input("Select test profile [1-4]") or "2"
            if profile == "1":
                count, interval = 10, 0.3
            elif profile == "3":
                count, interval = 40, 0.5
            elif profile == "4":
                raw_cnt = prompt_input("Number of probes [5-100]") or "15"
                try:
                    count = max(5, min(100, int(raw_cnt)))
                except ValueError:
                    count = 15
                raw_int = prompt_input("Interval seconds (e.g. 0.4)") or "0.4"
                try:
                    interval = max(0.1, min(10.0, float(raw_int)))
                except ValueError:
                    interval = 0.4
            else:
                count, interval = 20, 0.4

            _execute_stability_test(target, count, interval)

            if not prompt_yes_no("Test another website's stability?"):
                return
    except (KeyboardInterrupt, EOFError):
        print()
        pause_and_return()
