#!/usr/bin/env python3
"""
[1] Website Status & Error Diagnostic CLI Module
Created By: Jordi Si Kasep Soleh
"""

import sys
import time
import socket
import urllib.request
import urllib.error
import urllib.parse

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
    prompt_input,
    prompt_yes_no,
    render_card,
    scanning_animation,
)

REQUEST_TIMEOUT = 10

HTTP_ERROR_MESSAGES = {
    400: "Invalid syntax in client request (Bad Request).",
    401: "Authentication required to access resource (Unauthorized).",
    403: "Access denied by server or firewall (Forbidden).",
    404: "Requested page or resource not found (Not Found).",
    405: "HTTP method not allowed by server (Method Not Allowed).",
    408: "Server timed out waiting for request (Request Timeout).",
    429: "Too many requests sent / rate limited (Too Many Requests).",
    500: "Unexpected internal server error (Internal Server Error).",
    502: "Invalid response received from upstream server (Bad Gateway).",
    503: "Service temporarily unavailable or under maintenance.",
    504: "Upstream gateway timed out waiting for response.",
}


def format_latency(latency_ms):
    """Format latency in milliseconds with a speed classification tag."""
    if latency_ms < 150:
        rating = "FAST"
    elif latency_ms < 500:
        rating = "MODERATE"
    else:
        rating = "SLOW"
    return f"{latency_ms:.2f} ms [{rating}]"


def normalize_target(raw_input):
    """Normalize target URL/domain input and prepend https:// if omitted."""
    target = raw_input.strip()
    if not target:
        return None, None, "Target link cannot be empty."

    if not target.lower().startswith(("http://", "https://")):
        url = "https://" + target
    else:
        url = target

    parsed = urllib.parse.urlparse(url)
    try:
        _ = parsed.port
    except ValueError:
        return url, None, "Invalid port number specified in URL."

    hostname = parsed.hostname
    if not hostname or " " in parsed.netloc:
        return url, None, "Invalid domain or URL format."

    return url, hostname, None


def scan_website(raw_target):
    """Execute full website diagnostics: validation, DNS lookup, and HTTP check."""
    footer = f"Scanned by {OPERATOR_NAME}"
    url, hostname, parse_error = normalize_target(raw_target)

    if parse_error:
        rows = [
            ("Target URL", raw_target.strip() or "-", WHITE),
            ("Status", "INPUT ERROR (INVALID URL FORMAT)", f"{RED}{BOLD}"),
            ("Server IP", "N/A", YELLOW),
            ("Description", parse_error, WHITE),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ SCAN RESULT :: INVALID TARGET ]", rows, RED, footer=footer)
        return

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Target Locked :{RESET} {WHITE}{BOLD}{url}{RESET}")

    # Phase 1: DNS & IP Lookup
    scanning_animation("Resolving DNS & Server IP...")
    try:
        ip_address = socket.gethostbyname(hostname)
    except (socket.gaierror, UnicodeError, OSError) as exc:
        rows = [
            ("Target URL", url, WHITE),
            ("Status", "DNS ERROR (FAILED TO RESOLVE DOMAIN)", f"{RED}{BOLD}"),
            ("Server IP", "N/A (Unresolved)", RED),
            (
                "Description",
                "Domain not found in DNS or internet connection is unavailable.",
                WHITE,
            ),
            ("Detail", str(exc), YELLOW),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ SCAN RESULT :: DNS ERROR ]", rows, RED, footer=footer)
        return

    print(
        f"{CYAN}{BOLD}[+]{RESET} {WHITE}DNS Resolved  :{RESET} "
        f"{CYAN}{hostname}{RESET} -> {WHITE}{BOLD}{ip_address}{RESET}"
    )

    # Phase 2: HTTP Request Check
    scanning_animation("Sending HTTP/S Probe...")
    sys.stdout.write(
        f"{CYAN}{BOLD}[*]{RESET} {WHITE}Waiting for server response (timeout {REQUEST_TIMEOUT}s)...{RESET}"
    )
    sys.stdout.flush()

    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    start_time = time.perf_counter()

    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as response:
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            status_code = response.getcode()
            reason = getattr(response, "reason", "OK") or "OK"
            server_info = response.headers.get("Server") or "Hidden / Unknown"
            final_url = response.geturl()

        sys.stdout.write("\r" + (" " * 74) + "\r")
        sys.stdout.flush()
        print(
            f"{GREEN}{BOLD}[+]{RESET} {WHITE}HTTP Probe    :{RESET} "
            f"{GREEN}Response received ({latency_ms:.2f} ms){RESET}"
        )

        rows = [("Target URL", url, WHITE)]
        if final_url.rstrip("/") != url.rstrip("/"):
            rows.append(("Final URL", final_url, CYAN))

        rows.extend([
            ("Status", f"ONLINE / UP (HTTP {status_code} {reason})", f"{GREEN}{BOLD}"),
            ("Server IP", ip_address, WHITE),
            ("Latency", format_latency(latency_ms), f"{GREEN}{BOLD}"),
            ("Web Server", server_info, WHITE),
            ("Checked At", get_wib_timestamp(), CYAN),
        ])
        render_card("[ SCAN RESULT :: TARGET ONLINE / UP ]", rows, GREEN, footer=footer)
        record_diagnostic(
            module="Website Scanner",
            title=f"Website Status: {hostname}",
            summary_rows=[(k, v) for k, v, _ in rows],
        )

    except urllib.error.HTTPError as err:
        latency_ms = (time.perf_counter() - start_time) * 1000.0
        code = err.code
        reason = err.reason or "HTTP Error"
        server_info = (
            err.headers.get("Server") if err.headers else None
        ) or "Hidden / Unknown"
        description = HTTP_ERROR_MESSAGES.get(
            code, f"Server returned HTTP error {code} ({reason})."
        )
        err.close()

        sys.stdout.write("\r" + (" " * 74) + "\r")
        sys.stdout.flush()
        print(
            f"{RED}{BOLD}[!]{RESET} {WHITE}HTTP Probe    :{RESET} "
            f"{RED}Server returned HTTP {code} ({latency_ms:.2f} ms){RESET}"
        )

        rows = [
            ("Target URL", url, WHITE),
            ("Status", f"HTTP ERROR (HTTP {code} {reason})", f"{RED}{BOLD}"),
            ("Description", description, YELLOW),
            ("Server IP", ip_address, WHITE),
            ("Latency", format_latency(latency_ms), WHITE),
            ("Web Server", server_info, WHITE),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card(f"[ SCAN RESULT :: HTTP ERROR {code} ]", rows, RED, footer=footer)
        record_diagnostic(
            module="Website Scanner",
            title=f"Website Error {code}: {hostname}",
            summary_rows=[(k, v) for k, v, _ in rows],
        )

    except (socket.timeout, TimeoutError):
        sys.stdout.write("\r" + (" " * 74) + "\r")
        sys.stdout.flush()
        print(
            f"{RED}{BOLD}[!]{RESET} {WHITE}HTTP Probe    :{RESET} "
            f"{RED}Connection timed out (>{REQUEST_TIMEOUT}s){RESET}"
        )

        rows = [
            ("Target URL", url, WHITE),
            ("Status", "OFFLINE / DOWN (CONNECTION TIMEOUT)", f"{RED}{BOLD}"),
            ("Server IP", ip_address, WHITE),
            (
                "Description",
                f"Server did not respond within {REQUEST_TIMEOUT} seconds or is currently down.",
                YELLOW,
            ),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ SCAN RESULT :: TIMEOUT / UNREACHABLE ]", rows, RED, footer=footer)

    except urllib.error.URLError as err:
        sys.stdout.write("\r" + (" " * 74) + "\r")
        sys.stdout.flush()

        reason_obj = err.reason
        reason_str = str(reason_obj)
        is_timeout = isinstance(reason_obj, (socket.timeout, TimeoutError))
        is_ssl_error = "SSL" in reason_str.upper() or "CERTIFICATE" in reason_str.upper()

        if is_timeout:
            status_label = "OFFLINE / DOWN (CONNECTION TIMEOUT)"
            description = (
                f"Server did not respond within {REQUEST_TIMEOUT} seconds or is currently down."
            )
            card_title = "[ SCAN RESULT :: TIMEOUT / UNREACHABLE ]"
        elif is_ssl_error:
            status_label = "SSL / TLS ERROR (VERIFICATION FAILED)"
            description = "Target SSL/TLS certificate could not be verified by the local system."
            card_title = "[ SCAN RESULT :: SSL / TLS ERROR ]"
        else:
            status_label = "OFFLINE / DOWN (SERVER UNREACHABLE)"
            description = "Unable to reach server, connection refused, or target is down."
            card_title = "[ SCAN RESULT :: SERVER DOWN / UNREACHABLE ]"

        print(
            f"{RED}{BOLD}[!]{RESET} {WHITE}HTTP Probe    :{RESET} "
            f"{RED}Failed to connect to target server{RESET}"
        )

        rows = [
            ("Target URL", url, WHITE),
            ("Status", status_label, f"{RED}{BOLD}"),
            ("Server IP", ip_address, WHITE),
            ("Description", description, YELLOW),
            ("Detail", reason_str, WHITE),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card(card_title, rows, RED, footer=footer)

    except Exception as exc:
        sys.stdout.write("\r" + (" " * 74) + "\r")
        sys.stdout.flush()
        print(
            f"{RED}{BOLD}[!]{RESET} {WHITE}HTTP Probe    :{RESET} "
            f"{RED}Unexpected connection error occurred{RESET}"
        )

        rows = [
            ("Target URL", url, WHITE),
            ("Status", "CONNECTION ERROR (UNREACHABLE)", f"{RED}{BOLD}"),
            ("Server IP", ip_address, WHITE),
            ("Description", "Failed to complete the HTTP request to the target server.", YELLOW),
            ("Detail", str(exc), WHITE),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ SCAN RESULT :: CONNECTION ERROR ]", rows, RED, footer=footer)


def scan_website_structured(raw_target):
    """Non-interactive structured website diagnostic for GUI panels (no spinner output)."""
    url, hostname, parse_error = normalize_target(raw_target)
    ts = get_wib_timestamp()

    if parse_error:
        return {
            "ok": False,
            "status_short": "INVALID URL",
            "status_full": "INPUT ERROR (INVALID URL FORMAT)",
            "url": raw_target.strip() or "-",
            "final_url": "-",
            "hostname": "-",
            "ip": "N/A",
            "latency_ms": None,
            "latency_str": "-",
            "server": "-",
            "description": parse_error,
            "detail": "",
            "checked_at": ts,
        }

    try:
        ip_address = socket.gethostbyname(hostname)
    except (socket.gaierror, UnicodeError, OSError) as exc:
        return {
            "ok": False,
            "status_short": "DNS ERROR",
            "status_full": "DNS ERROR (FAILED TO RESOLVE DOMAIN)",
            "url": url,
            "final_url": url,
            "hostname": hostname,
            "ip": "Unresolved",
            "latency_ms": None,
            "latency_str": "-",
            "server": "-",
            "description": "Domain not found in DNS or internet connection is unavailable.",
            "detail": str(exc),
            "checked_at": ts,
        }

    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    start_time = time.perf_counter()

    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as response:
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            code = response.getcode()
            reason = getattr(response, "reason", "OK") or "OK"
            server_info = response.headers.get("Server") or "Hidden / Unknown"
            final_url = response.geturl()

        res = {
            "ok": True,
            "status_short": f"ONLINE ({code})",
            "status_full": f"ONLINE / UP (HTTP {code} {reason})",
            "url": url,
            "final_url": final_url,
            "hostname": hostname,
            "ip": ip_address,
            "latency_ms": latency_ms,
            "latency_str": format_latency(latency_ms),
            "server": server_info,
            "description": "Target server responded normally.",
            "detail": "",
            "checked_at": ts,
        }
        record_diagnostic(
            module="Website Scanner",
            title=f"Website Status: {hostname}",
            summary_rows=[
                ("Target URL", url),
                ("Status", res["status_full"]),
                ("Server IP", ip_address),
                ("Latency", res["latency_str"]),
                ("Web Server", server_info),
                ("Checked At", ts),
            ],
        )
        return res

    except urllib.error.HTTPError as err:
        latency_ms = (time.perf_counter() - start_time) * 1000.0
        code = err.code
        reason = err.reason or "HTTP Error"
        server_info = (err.headers.get("Server") if err.headers else None) or "Hidden / Unknown"
        description = HTTP_ERROR_MESSAGES.get(code, f"Server returned HTTP error {code} ({reason}).")
        err.close()
        return {
            "ok": False,
            "status_short": f"HTTP {code}",
            "status_full": f"HTTP ERROR (HTTP {code} {reason})",
            "url": url,
            "final_url": url,
            "hostname": hostname,
            "ip": ip_address,
            "latency_ms": latency_ms,
            "latency_str": format_latency(latency_ms),
            "server": server_info,
            "description": description,
            "detail": "",
            "checked_at": ts,
        }

    except (socket.timeout, TimeoutError):
        return {
            "ok": False,
            "status_short": "TIMEOUT",
            "status_full": "OFFLINE / DOWN (CONNECTION TIMEOUT)",
            "url": url,
            "final_url": url,
            "hostname": hostname,
            "ip": ip_address,
            "latency_ms": None,
            "latency_str": f">{REQUEST_TIMEOUT}s",
            "server": "-",
            "description": f"Server did not respond within {REQUEST_TIMEOUT} seconds or is currently down.",
            "detail": "",
            "checked_at": ts,
        }

    except urllib.error.URLError as err:
        reason_obj = err.reason
        reason_str = str(reason_obj)
        if isinstance(reason_obj, (socket.timeout, TimeoutError)):
            short, full = "TIMEOUT", "OFFLINE / DOWN (CONNECTION TIMEOUT)"
            desc = f"Server did not respond within {REQUEST_TIMEOUT} seconds or is currently down."
        elif "SSL" in reason_str.upper() or "CERTIFICATE" in reason_str.upper():
            short, full = "SSL ERROR", "SSL / TLS ERROR (VERIFICATION FAILED)"
            desc = "Target SSL/TLS certificate could not be verified by the local system."
        else:
            short, full = "OFFLINE", "OFFLINE / DOWN (SERVER UNREACHABLE)"
            desc = "Unable to reach server, connection refused, or target is down."
        return {
            "ok": False,
            "status_short": short,
            "status_full": full,
            "url": url,
            "final_url": url,
            "hostname": hostname,
            "ip": ip_address,
            "latency_ms": None,
            "latency_str": "-",
            "server": "-",
            "description": desc,
            "detail": reason_str,
            "checked_at": ts,
        }

    except Exception as exc:
        return {
            "ok": False,
            "status_short": "ERROR",
            "status_full": "CONNECTION ERROR (UNREACHABLE)",
            "url": url,
            "final_url": url,
            "hostname": hostname,
            "ip": ip_address,
            "latency_ms": None,
            "latency_str": "-",
            "server": "-",
            "description": "Failed to complete the HTTP request to the target server.",
            "detail": str(exc),
            "checked_at": ts,
        }


def run():
    """Interactive loop for the Website Status & Error Diagnostic module."""
    try:
        while True:
            clear_screen()
            display_banner("WEBSITE STATUS & ERROR DIAGNOSTIC CLI")

            while True:
                target = prompt_input("Insert link")
                if target.lower() in ("0", "back", "menu", "exit", "quit"):
                    return
                if target:
                    break
                print(f"{YELLOW}[!] Input cannot be empty. Type '0' to return to menu.{RESET}\n")

            scan_website(target)

            if not prompt_yes_no("Scan another website?"):
                return
    except (KeyboardInterrupt, EOFError):
        print()
