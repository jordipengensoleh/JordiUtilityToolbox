#!/usr/bin/env python3
"""
[10] Network Recon Module: LAN/Wi-Fi Scanner, Port Scanner, Mini Netstat,
     and SSL Certificate / DNS / WHOIS Inspector
Created By: Jordi Si Kasep Soleh

Built with Python stdlib + optional psutil for cross-platform Windows & Termux support.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request

try:
    import psutil  # type: ignore

    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

from tools.report_exporter import prompt_export_entry, record_diagnostic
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
    get_wib_timestamp,
    pause_and_return,
    prompt_input,
    render_card,
    render_table,
    scanning_animation,
)

# Common service port labels
COMMON_SERVICES = {
    21: "FTP",
    22: "SSH",
    23: "Telnet",
    25: "SMTP",
    53: "DNS",
    67: "DHCP",
    80: "HTTP",
    110: "POP3",
    123: "NTP",
    135: "MSRPC",
    139: "NetBIOS",
    143: "IMAP",
    161: "SNMP",
    443: "HTTPS",
    445: "SMB",
    587: "SMTP-TLS",
    993: "IMAPS",
    995: "POP3S",
    1433: "MSSQL",
    1521: "OracleDB",
    3000: "Dev-HTTP",
    3001: "Dev-Alt",
    3306: "MySQL",
    3389: "RDP",
    4200: "Angular",
    5000: "Flask/UPnP",
    5173: "Vite",
    5432: "PostgreSQL",
    5900: "VNC",
    6379: "Redis",
    8000: "HTTP-Alt",
    8080: "HTTP-Proxy",
    8443: "HTTPS-Alt",
    8888: "Jupyter",
    9000: "Sonar/PHP",
    9090: "Prometheus",
    27017: "MongoDB",
}

TOP_COMMON_PORTS = [
    21, 22, 23, 25, 53, 80, 110, 135, 139, 143,
    443, 445, 587, 993, 995, 1433, 1521, 3306, 3389,
    5432, 5900, 6379, 8080, 8443, 27017,
]

WEB_DEV_PORTS = [
    80, 443, 3000, 3001, 4200, 5000, 5173, 5432,
    6379, 8000, 8080, 8443, 8888, 9000, 9090, 27017,
]

# Compact offline MAC OUI vendor map (uppercase XX:XX:XX)
OUI_VENDORS = {
    "00:0C:29": "VMware",
    "00:50:56": "VMware",
    "08:00:27": "VirtualBox",
    "00:15:5D": "Hyper-V",
    "B8:27:EB": "Raspberry Pi",
    "DC:A6:32": "Raspberry Pi",
    "E4:5F:01": "Raspberry Pi",
    "24:0A:C4": "Espressif",
    "30:AE:A4": "Espressif",
    "D8:F1:5B": "Espressif",
    "F4:F5:D8": "Google",
    "3C:5A:B4": "Google",
    "54:60:09": "Google",
    "A4:83:E7": "Apple",
    "F0:18:98": "Apple",
    "DC:A9:04": "Apple",
    "3C:22:FB": "Apple",
    "28:CF:E9": "Apple",
    "BC:92:6B": "Apple",
    "00:1A:11": "Google",
    "14:DD:A9": "ASUS",
    "2C:56:DC": "ASUS",
    "04:D4:C4": "ASUS",
    "50:C7:BF": "TP-Link",
    "C0:25:E9": "TP-Link",
    "98:DA:C4": "TP-Link",
    "B0:BE:76": "TP-Link",
    "E8:48:B8": "TP-Link",
    "D4:CA:6D": "MikroTik",
    "4C:5E:0C": "MikroTik",
    "64:D1:54": "MikroTik",
    "78:8A:20": "Ubiquiti",
    "FC:EC:DA": "Ubiquiti",
    "00:1B:63": "Apple",
    "C8:3A:35": "Tenda",
    "00:E0:4C": "Realtek",
    "52:54:00": "QEMU/KVM",
    "34:97:F6": "ASUS",
    "AC:22:0B": "ASUS",
    "40:B0:76": "ASUS",
    "00:25:9C": "Cisco/Linksys",
    "C4:0B:CB": "Xiaomi",
    "64:B4:73": "Xiaomi",
    "28:6C:07": "Xiaomi",
    "78:11:DC": "Xiaomi",
    "F8:A4:5F": "Xiaomi",
    "CC:2D:83": "Samsung",
    "8C:77:12": "Samsung",
    "5C:3C:27": "Samsung",
    "A0:CC:2B": "Samsung",
    "D0:22:BE": "Samsung",
    "2C:F0:5D": "MSI/Micro-Star",
    "00:21:6A": "Intel",
    "3C:A9:F4": "Intel",
    "A4:34:D9": "Intel",
    "D8:3B:BF": "Intel",
    "F8:63:3F": "Intel",
    "00:1E:67": "Intel",
    "10:62:E5": "HP",
    "3C:D9:2B": "HP",
    "D4:81:D7": "Dell",
    "F8:BC:12": "Dell",
    "28:D2:44": "Lenovo",
    "54:EE:75": "Lenovo",
    "00:E0:FC": "Huawei",
    "48:46:FB": "Huawei",
    "20:A6:80": "Huawei",
    "38:A4:ED": "Xiaomi",
}


def _normalize_host(raw):
    """Extract clean hostname or IP from raw user input."""
    text = raw.strip()
    if not text:
        return ""
    if "://" in text:
        parsed = urllib.parse.urlparse(text)
        return (parsed.hostname or "").strip()
    # Strip path or port if provided
    text = text.split("/")[0].strip()
    if ":" in text and not text.startswith("["):
        # Might be host:port (IPv4/domain) vs IPv6
        if text.count(":") == 1:
            text = text.split(":")[0]
    return text.strip("[]")


def _lookup_oui_vendor(mac):
    """Resolve MAC OUI prefix to a vendor name or 'Private/Local' if locally administered."""
    if not mac or mac == "-":
        return "-"
    norm = mac.upper().replace("-", ":")
    parts = norm.split(":")
    if len(parts) < 3:
        return "-"
    prefix = ":".join(parts[:3])
    if prefix in OUI_VENDORS:
        return OUI_VENDORS[prefix]
    try:
        first_octet = int(parts[0], 16)
        if first_octet & 0x02:
            return "Randomized/Private"
    except ValueError:
        pass
    return "Unknown"


def get_local_ipv4():
    """Detect active LAN IPv4 address without sending external packets."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(1.0)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    return "127.0.0.1"


def _read_arp_table():
    """Read OS ARP table returning dict {ip: mac}."""
    arp_map = {}
    mac_re = re.compile(r"([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}")
    ip_re = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")

    # Linux / Android Termux fast path
    if os.path.isfile("/proc/net/arp"):
        try:
            with open("/proc/net/arp", "r", encoding="utf-8", errors="replace") as fh:
                for line in fh.readlines()[1:]:
                    parts = line.split()
                    if len(parts) >= 4:
                        ip, mac = parts[0], parts[3].upper()
                        if mac != "00:00:00:00:00:00" and mac_re.fullmatch(mac):
                            arp_map[ip] = mac
        except OSError:
            pass

    # Windows / macOS / fallback via `arp -a`
    if not arp_map:
        try:
            proc = subprocess.run(
                ["arp", "-a"],
                capture_output=True,
                text=True,
                timeout=6,
                creationflags=NO_WINDOW_FLAGS,
            )
            for line in proc.stdout.splitlines():
                ip_m = ip_re.search(line)
                mac_m = mac_re.search(line)
                if ip_m and mac_m:
                    ip = ip_m.group(0)
                    mac = mac_m.group(0).replace("-", ":").upper()
                    if mac not in ("FF:FF:FF:FF:FF:FF", "00:00:00:00:00:00"):
                        arp_map[ip] = mac
        except Exception:
            pass

    return arp_map


def _probe_host(ip_str):
    """Fast host reachability probe (ICMP ping + quick TCP nudge to populate ARP)."""
    # Quick TCP knock (even a refused RST proves host is alive and populates ARP!)
    for port in (80, 443, 445):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.18)
        try:
            err = s.connect_ex((ip_str, port))
            if err in (0, 10061, 111):  # connected or actively refused -> host alive!
                return True
        except OSError:
            pass
        finally:
            s.close()

    # ICMP ping fallback
    cmd = (
        ["ping", "-n", "1", "-w", "300", ip_str]
        if os.name == "nt"
        else ["ping", "-c", "1", "-W", "1", ip_str]
    )
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=2,
            creationflags=NO_WINDOW_FLAGS,
        )
        if proc.returncode == 0 and ("ttl=" in proc.stdout.lower() or "bytes from" in proc.stdout.lower()):
            return True
    except Exception:
        pass
    return False


def _reverse_dns(ip_str):
    try:
        host, _, _ = socket.gethostbyaddr(ip_str)
        return host
    except Exception:
        return "-"


# ==============================================================================
# [1] LAN / WI-FI DEVICE SCANNER
# ==============================================================================
def _lan_scanner():
    clear_screen()
    display_banner("NETWORK RECON :: LAN / WI-FI DEVICE SCANNER")
    local_ip = get_local_ipv4()
    default_net = str(ipaddress.ip_network(f"{local_ip}/24", strict=False))

    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Detected Local IP :{RESET} {GREEN}{BOLD}{local_ip}{RESET}")
    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Default Subnet    :{RESET} {CYAN}{default_net}{RESET}\n")

    raw_cidr = prompt_input(f"Target CIDR (Enter for {default_net}, 0 to cancel)")
    if raw_cidr.lower() in ("0", "back", "exit"):
        return
    cidr = raw_cidr or default_net

    try:
        network = ipaddress.ip_network(cidr, strict=False)
    except ValueError as exc:
        print(f"{RED}[!] Invalid CIDR '{cidr}': {exc}{RESET}\n")
        pause_and_return()
        return

    hosts = [str(ip) for ip in network.hosts()]
    if len(hosts) > 1024:
        print(f"{YELLOW}[!] Subnet has {len(hosts)} hosts; capping scan to first 254 addresses.{RESET}")
        hosts = hosts[:254]

    t0 = time.perf_counter()
    alive_ips = {local_ip} if local_ip in hosts else set()
    total = len(hosts)
    done = 0

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Scanning {total} hosts on {network}...{RESET}")
    with ThreadPoolExecutor(max_workers=64) as pool:
        future_map = {pool.submit(_probe_host, ip): ip for ip in hosts}
        for fut in as_completed(future_map):
            ip = future_map[fut]
            done += 1
            try:
                if fut.result():
                    alive_ips.add(ip)
            except Exception:
                pass
            if done % 8 == 0 or done == total:
                pct = int((done / max(1, total)) * 100)
                sys.stdout.write(
                    f"\r{RED}{BOLD}[*]{RESET} {WHITE}Probing subnet...{RESET} "
                    f"{CYAN}[{done}/{total} | {pct:3d}%]{RESET} "
                    f"{GREEN}Found: {len(alive_ips)}{RESET}"
                )
                sys.stdout.flush()

    sys.stdout.write("\r" + (" " * 70) + "\r")
    sys.stdout.flush()

    # Merge ARP table entries that belong to this subnet
    arp_map = _read_arp_table()
    for ip in arp_map:
        try:
            if ipaddress.ip_address(ip) in network:
                alive_ips.add(ip)
        except ValueError:
            pass

    sorted_ips = sorted(alive_ips, key=lambda x: ipaddress.ip_address(x))

    # Resolve hostnames concurrently
    hostnames = {}
    with ThreadPoolExecutor(max_workers=16) as pool:
        futs = {pool.submit(_reverse_dns, ip): ip for ip in sorted_ips}
        for fut in as_completed(futs):
            ip = futs[fut]
            try:
                hostnames[ip] = fut.result()
            except Exception:
                hostnames[ip] = "-"

    elapsed = time.perf_counter() - t0
    table_rows = []
    export_rows = []
    for ip in sorted_ips:
        mac = arp_map.get(ip, "THIS DEVICE" if ip == local_ip else "-")
        vendor = "Local Host" if ip == local_ip else _lookup_oui_vendor(mac)
        hname = hostnames.get(ip, "-")
        color = f"{GREEN}{BOLD}" if ip == local_ip else WHITE
        table_rows.append(([ip, mac, vendor, hname], color))
        export_rows.append([ip, mac, vendor, hname])

    render_table(
        f"[ LAN DEVICES DISCOVERED ({len(sorted_ips)} ONLINE | {elapsed:.1f}s) ]",
        ["IP Address", "MAC Address", "Vendor", "Hostname"],
        table_rows,
        [15, 17, 13, 13],
        border_color=GREEN if sorted_ips else YELLOW,
        footer=f"Subnet: {network} | {OPERATOR_NAME}",
    )

    entry = record_diagnostic(
        module="LAN Scanner",
        title=f"LAN Device Scan ({network})",
        summary_rows=[
            ("Local IP", local_ip),
            ("Subnet", str(network)),
            ("Hosts Online", str(len(sorted_ips))),
            ("Scan Duration", f"{elapsed:.2f}s"),
        ],
        tables=[
            {
                "title": "DISCOVERED DEVICES",
                "headers": ["IP Address", "MAC Address", "Vendor", "Hostname"],
                "rows": export_rows,
            }
        ],
    )
    prompt_export_entry(entry)
    pause_and_return()


# ==============================================================================
# [2] TCP PORT SCANNER
# ==============================================================================
def parse_port_spec(spec, max_ports=4096):
    """Parse port expression like '22,80,443,8000-8010' into sorted unique port list."""
    ports = set()
    for token in str(spec).split(","):
        part = token.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            if len(bounds) != 2 or not bounds[0].strip().isdigit() or not bounds[1].strip().isdigit():
                raise ValueError(f"Invalid port range: '{part}'")
            start, end = int(bounds[0].strip()), int(bounds[1].strip())
            if start < 1 or end > 65535 or start > end:
                raise ValueError(f"Port range out of bounds (1-65535): '{part}'")
            for p in range(start, end + 1):
                ports.add(p)
                if len(ports) > max_ports:
                    raise ValueError(f"Too many ports requested (max {max_ports}).")
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid port: '{part}'")
            p = int(part)
            if p < 1 or p > 65535:
                raise ValueError(f"Port out of bounds (1-65535): {p}")
            ports.add(p)
    return sorted(ports)


def scan_single_port(ip, port, timeout=0.65, grab_banner=False):
    """Check if TCP port is open; optionally grab a short service banner."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        if sock.connect_ex((ip, port)) != 0:
            return None
        service = COMMON_SERVICES.get(port)
        if not service:
            try:
                service = socket.getservbyport(port, "tcp").upper()
            except OSError:
                service = "UNKNOWN"
        banner = ""
        if grab_banner:
            try:
                sock.settimeout(0.5)
                if port in (80, 8080, 8000, 3000, 5000):
                    sock.sendall(b"HEAD / HTTP/1.0\r\nHost: localhost\r\n\r\n")
                raw = sock.recv(128)
                if raw:
                    banner = " ".join(
                        raw.decode("utf-8", errors="ignore").splitlines()[0].split()
                    )[:36]
            except Exception:
                banner = ""
        return (port, service, banner or "-")
    except OSError:
        return None
    finally:
        sock.close()


def _port_scanner():
    clear_screen()
    display_banner("NETWORK RECON :: TCP PORT SCANNER")

    raw_target = prompt_input("Target IP / Domain (0 to cancel)")
    if not raw_target or raw_target.lower() in ("0", "back", "exit"):
        return
    host = _normalize_host(raw_target)
    try:
        target_ip = socket.gethostbyname(host)
    except socket.gaierror as exc:
        print(f"{RED}[!] Could not resolve '{host}': {exc}{RESET}\n")
        pause_and_return()
        return

    print(f"\n{GREEN}{BOLD}[+]{RESET} {WHITE}Resolved:{RESET} {CYAN}{host}{RESET} -> {WHITE}{BOLD}{target_ip}{RESET}\n")
    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Top 25 Common Ports (Fast){RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Web & Developer Ports (16 ports){RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Custom Ports / Range (e.g. 1-1024 or 22,80,443,8080){RESET}")
    print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Cancel{RESET}\n")

    preset = prompt_input("Select scan preset [1-3]").strip()
    if preset == "1":
        ports = list(TOP_COMMON_PORTS)
        grab = True
    elif preset == "2":
        ports = list(WEB_DEV_PORTS)
        grab = True
    elif preset == "3":
        spec = prompt_input("Enter ports/range (max 4096)")
        try:
            ports = parse_port_spec(spec)
        except ValueError as exc:
            print(f"{RED}[!] {exc}{RESET}\n")
            pause_and_return()
            return
        if not ports:
            print(f"{YELLOW}[!] No valid ports entered.{RESET}\n")
            pause_and_return()
            return
        grab = len(ports) <= 100
    else:
        return

    t0 = time.perf_counter()
    open_ports = []
    total = len(ports)
    done = 0

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Scanning {total} TCP port(s) on {target_ip}...{RESET}")
    with ThreadPoolExecutor(max_workers=min(100, max(10, total))) as pool:
        futs = {pool.submit(scan_single_port, target_ip, p, 0.65, grab): p for p in ports}
        for fut in as_completed(futs):
            done += 1
            res = fut.result()
            if res:
                open_ports.append(res)
            if done % 10 == 0 or done == total:
                pct = int((done / total) * 100)
                sys.stdout.write(
                    f"\r{RED}{BOLD}[*]{RESET} {WHITE}Scanning ports...{RESET} "
                    f"{CYAN}[{done}/{total} | {pct:3d}%]{RESET} "
                    f"{GREEN}Open: {len(open_ports)}{RESET}"
                )
                sys.stdout.flush()

    sys.stdout.write("\r" + (" " * 70) + "\r")
    sys.stdout.flush()

    open_ports.sort(key=lambda item: item[0])
    elapsed = time.perf_counter() - t0

    table_rows = [
        ([f"{p}/TCP", "OPEN", svc, bnr], f"{GREEN}{BOLD}")
        for p, svc, bnr in open_ports
    ]
    render_table(
        f"[ OPEN PORTS ON {host} ({target_ip}) ]",
        ["Port", "State", "Service", "Banner / Hint"],
        table_rows,
        [10, 7, 14, 27],
        border_color=GREEN if open_ports else YELLOW,
        footer=f"Scanned {total} ports in {elapsed:.2f}s | Open: {len(open_ports)}",
    )

    entry = record_diagnostic(
        module="Port Scanner",
        title=f"TCP Port Scan: {host} ({target_ip})",
        summary_rows=[
            ("Target Host", host),
            ("Resolved IP", target_ip),
            ("Ports Scanned", str(total)),
            ("Open Ports", str(len(open_ports))),
            ("Duration", f"{elapsed:.2f}s"),
        ],
        tables=[
            {
                "title": "OPEN TCP PORTS",
                "headers": ["Port", "State", "Service", "Banner"],
                "rows": [[f"{p}/TCP", "OPEN", svc, bnr] for p, svc, bnr in open_ports],
            }
        ],
    )
    prompt_export_entry(entry)
    pause_and_return()


# ==============================================================================
# [3] ACTIVE CONNECTIONS MONITOR (MINI NETSTAT)
# ==============================================================================
def collect_active_connections():
    """Return list of dicts: proto, local, remote, status, pid, process."""
    records = []

    if HAS_PSUTIL:
        pid_names = {}
        try:
            conns = psutil.net_connections(kind="inet")
            for c in conns:
                proto = "TCP" if c.type == socket.SOCK_STREAM else "UDP"
                laddr = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "-"
                raddr = f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else "-"
                status = c.status or ("UDP" if proto == "UDP" else "-")
                pid = c.pid or 0
                if pid and pid not in pid_names:
                    try:
                        pid_names[pid] = psutil.Process(pid).name()
                    except Exception:
                        pid_names[pid] = "-"
                proc_name = pid_names.get(pid, "-") if pid else "System"
                records.append(
                    {
                        "proto": proto,
                        "local": laddr,
                        "remote": raddr,
                        "status": status,
                        "pid": str(pid) if pid else "-",
                        "process": proc_name,
                    }
                )
            return records
        except Exception:
            pass

    # Fallback: Windows netstat -ano
    if os.name == "nt":
        try:
            proc = subprocess.run(
                ["netstat", "-ano"],
                capture_output=True,
                text=True,
                timeout=8,
                creationflags=NO_WINDOW_FLAGS,
            )
            for line in proc.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 5 and parts[0] in ("TCP", "UDP"):
                    proto = parts[0]
                    local = parts[1]
                    remote = parts[2]
                    if proto == "TCP":
                        status = parts[3]
                        pid = parts[4]
                    else:
                        status = "UDP"
                        pid = parts[3]
                    records.append(
                        {
                            "proto": proto,
                            "local": local,
                            "remote": remote,
                            "status": status,
                            "pid": pid,
                            "process": "-",
                        }
                    )
        except Exception:
            pass
    return records


def _netstat_monitor():
    filter_mode = "ESTABLISHED"
    search_term = ""

    while True:
        clear_screen()
        display_banner("NETWORK RECON :: ACTIVE CONNECTIONS (NETSTAT)")
        scanning_animation("Reading active network sockets...", duration=0.35)
        conns = collect_active_connections()

        if filter_mode == "ESTABLISHED":
            filtered = [c for c in conns if c["status"].upper() == "ESTABLISHED"]
        elif filter_mode == "LISTEN":
            filtered = [c for c in conns if c["status"].upper() in ("LISTEN", "LISTENING")]
        else:
            filtered = conns

        if search_term:
            q = search_term.lower()
            filtered = [
                c
                for c in filtered
                if q in c["process"].lower()
                or q in c["local"].lower()
                or q in c["remote"].lower()
                or q in c["pid"].lower()
            ]

        # Sort established/named processes cleanly
        filtered.sort(key=lambda c: (c["status"] != "ESTABLISHED", c["process"].lower(), c["local"]))

        rows = []
        for c in filtered[:25]:
            st = c["status"].upper()
            if st == "ESTABLISHED":
                col = f"{GREEN}"
            elif st in ("LISTEN", "LISTENING"):
                col = f"{CYAN}"
            else:
                col = WHITE
            rows.append(
                ([c["process"], c["pid"], c["local"], c["remote"], st], col)
            )

        title_tag = f"{filter_mode}" + (f" | Filter='{search_term}'" if search_term else "")
        render_table(
            f"[ ACTIVE CONNECTIONS ({len(filtered)} SHOWN: TOP 25) ]",
            ["Process", "PID", "Local Addr", "Remote Addr", "Status"],
            rows,
            [13, 6, 15, 15, 9],
            border_color=CYAN,
            footer=f"Mode: {title_tag} | Total Sockets: {len(conns)}",
        )

        # Quick top apps summary
        app_counts = {}
        for c in conns:
            if c["status"].upper() == "ESTABLISHED":
                app_counts[c["process"]] = app_counts.get(c["process"], 0) + 1
        if app_counts:
            top_apps = sorted(app_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]
            summary = " | ".join(f"{name} ({cnt})" for name, cnt in top_apps)
            print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Top ESTABLISHED Apps:{RESET} {GREEN}{summary}{RESET}\n")

        print(
            f"  {RED}{BOLD}[1]{RESET} {WHITE}ESTABLISHED Only{RESET}   "
            f"{RED}{BOLD}[2]{RESET} {WHITE}LISTENING Ports{RESET}   "
            f"{RED}{BOLD}[3]{RESET} {WHITE}All Sockets{RESET}"
        )
        print(
            f"  {RED}{BOLD}[4]{RESET} {WHITE}Search Process/Port{RESET} "
            f"{RED}{BOLD}[R]{RESET} {GREEN}Refresh{RESET}          "
            f"{RED}{BOLD}[E]{RESET} {CYAN}Export Report{RESET}"
        )
        print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

        ch = prompt_input("Select action [1-4, R, E, 0]").lower()
        if ch == "1":
            filter_mode = "ESTABLISHED"
        elif ch == "2":
            filter_mode = "LISTEN"
        elif ch == "3":
            filter_mode = "ALL"
        elif ch == "4":
            search_term = prompt_input("Keyword (process/IP/port, blank to clear)")
        elif ch == "r":
            continue
        elif ch == "e":
            entry = record_diagnostic(
                module="Active Connections",
                title=f"Active Network Connections ({title_tag})",
                summary_rows=[
                    ("Filter Mode", title_tag),
                    ("Matched Sockets", str(len(filtered))),
                    ("Total Sockets", str(len(conns))),
                    ("Captured At", get_wib_timestamp()),
                ],
                tables=[
                    {
                        "title": "NETWORK SOCKETS",
                        "headers": ["Process", "PID", "Proto", "Local", "Remote", "Status"],
                        "rows": [
                            [c["process"], c["pid"], c["proto"], c["local"], c["remote"], c["status"]]
                            for c in filtered[:100]
                        ],
                    }
                ],
            )
            prompt_export_entry(entry)
            pause_and_return()
        elif ch in ("0", "back", "exit"):
            return


# ==============================================================================
# [4] SSL CERTIFICATE, DNS & WHOIS INSPECTOR
# ==============================================================================
def inspect_ssl_cert(hostname, port=443, timeout=7):
    """Fetch TLS certificate details for hostname:port."""
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((hostname, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                proto = ssock.version() or "Unknown"
                cipher = ssock.cipher()
                cipher_name = cipher[0] if cipher else "Unknown"

        subject = dict(item[0] for item in cert.get("subject", ()))
        issuer = dict(item[0] for item in cert.get("issuer", ()))
        not_before = cert.get("notBefore", "-")
        not_after = cert.get("notAfter", "-")
        sans = [val for typ, val in cert.get("subjectAltName", ()) if typ == "DNS"]

        days_left = None
        try:
            exp_dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(
                tzinfo=timezone.utc
            )
            days_left = (exp_dt - datetime.now(timezone.utc)).days
        except Exception:
            pass

        return {
            "ok": True,
            "cn": subject.get("commonName", "-"),
            "issuer": issuer.get("organizationName") or issuer.get("commonName", "-"),
            "not_before": not_before,
            "not_after": not_after,
            "days_left": days_left,
            "protocol": proto,
            "cipher": cipher_name,
            "sans": sans,
            "error": None,
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def query_dns_records(hostname):
    """Query A, AAAA, MX, NS, TXT, CNAME via DoH JSON (with local socket fallback)."""
    record_types = ("A", "AAAA", "CNAME", "MX", "NS", "TXT")
    results = {}

    def _fetch_doh(rtype):
        endpoints = [
            (
                f"https://cloudflare-dns.com/dns-query?name={urllib.parse.quote(hostname)}&type={rtype}",
                {"Accept": "application/dns-json", "User-Agent": DEFAULT_HEADERS["User-Agent"]},
            ),
            (
                f"https://dns.google/resolve?name={urllib.parse.quote(hostname)}&type={rtype}",
                {"Accept": "application/json", "User-Agent": DEFAULT_HEADERS["User-Agent"]},
            ),
        ]
        for url, hdrs in endpoints:
            try:
                req = urllib.request.Request(url, headers=hdrs)
                with urllib.request.urlopen(req, timeout=5) as resp:
                    payload = json.loads(resp.read().decode("utf-8", errors="replace"))
                answers = payload.get("Answer") or []
                vals = [str(a.get("data", "")).strip('"') for a in answers if a.get("data")]
                return rtype, vals
            except Exception:
                continue
        return rtype, []

    with ThreadPoolExecutor(max_workers=6) as pool:
        for rtype, vals in pool.map(_fetch_doh, record_types):
            if vals:
                results[rtype] = vals

    # Local fallback if DoH unreachable
    if "A" not in results:
        try:
            infos = socket.getaddrinfo(hostname, None, socket.AF_INET)
            ips = sorted({info[4][0] for info in infos})
            if ips:
                results["A"] = ips
        except OSError:
            pass
    return results


def _raw_whois(server, query, timeout=6):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    chunks = []
    try:
        sock.connect((server, 43))
        sock.sendall((query + "\r\n").encode("utf-8"))
        while True:
            data = sock.recv(4096)
            if not data:
                break
            chunks.append(data)
            if sum(len(c) for c in chunks) > 65536:
                break
    finally:
        sock.close()
    return b"".join(chunks).decode("utf-8", errors="replace")


def query_whois(domain):
    """Query WHOIS over TCP port 43 with IANA -> TLD -> Registrar referral."""
    # Extract registrable root domain (basic heuristic for common 2-level TLDs)
    parts = domain.lower().strip(".").split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "or", "ac", "go", "web", "my", "sch", "com", "net", "org"):
        root = ".".join(parts[-3:])
    elif len(parts) >= 2:
        root = ".".join(parts[-2:])
    else:
        root = domain

    try:
        iana_resp = _raw_whois("whois.iana.org", root)
        refer_match = re.search(r"refer:\s*(\S+)", iana_resp, re.IGNORECASE)
        tld_server = refer_match.group(1).strip() if refer_match else None
        if not tld_server:
            return {"ok": False, "domain": root, "error": "No WHOIS server referral from IANA."}

        raw = _raw_whois(tld_server, root)
        # Follow secondary registrar WHOIS server if provided
        reg_srv = re.search(r"Registrar WHOIS Server:\s*(\S+)", raw, re.IGNORECASE)
        if reg_srv:
            srv = reg_srv.group(1).strip().lstrip("http://").lstrip("https://").split("/")[0]
            if srv and srv.lower() != tld_server.lower():
                try:
                    raw2 = _raw_whois(srv, root)
                    if len(raw2) > 100:
                        raw = raw2
                except Exception:
                    pass

        def _extract(patterns):
            for pat in patterns:
                m = re.search(pat, raw, re.IGNORECASE | re.MULTILINE)
                if m:
                    return m.group(1).strip()
            return "-"

        ns_list = re.findall(r"^\s*Name Server:\s*(\S+)", raw, re.IGNORECASE | re.MULTILINE)
        ns_unique = sorted({ns.lower().rstrip(".") for ns in ns_list})[:4]

        return {
            "ok": True,
            "domain": root,
            "server": tld_server,
            "registrar": _extract([r"^\s*Registrar:\s*(.+)$", r"^\s*Sponsoring Registrar:\s*(.+)$"]),
            "created": _extract([r"^\s*Creation Date:\s*(.+)$", r"^\s*Created On:\s*(.+)$", r"^\s*Created:\s*(.+)$"]),
            "expires": _extract([r"^\s*Registry Expiry Date:\s*(.+)$", r"^\s*Expiration Date:\s*(.+)$", r"^\s*Expiry Date:\s*(.+)$"]),
            "updated": _extract([r"^\s*Updated Date:\s*(.+)$", r"^\s*Last Updated On:\s*(.+)$"]),
            "nameservers": ", ".join(ns_unique) if ns_unique else "-",
        }
    except Exception as exc:
        return {"ok": False, "domain": root, "error": str(exc)}


def _ssl_dns_whois_inspector():
    clear_screen()
    display_banner("NETWORK RECON :: SSL / DNS / WHOIS INSPECTOR")

    raw = prompt_input("Enter Domain or URL (0 to cancel)")
    if not raw or raw.lower() in ("0", "back", "exit"):
        return
    host = _normalize_host(raw)
    if not host:
        print(f"{RED}[!] Invalid domain.{RESET}\n")
        pause_and_return()
        return

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Inspecting Target:{RESET} {WHITE}{BOLD}{host}{RESET}")
    scanning_animation("Checking SSL/TLS, DNS & WHOIS...", duration=0.5)

    ssl_info = inspect_ssl_cert(host)
    dns_info = query_dns_records(host)
    whois_info = query_whois(host)

    # 1. SSL Card
    if ssl_info["ok"]:
        days = ssl_info["days_left"]
        if days is None:
            exp_text, exp_col, card_col = ssl_info["not_after"], WHITE, CYAN
        elif days <= 7:
            exp_text = f"{ssl_info['not_after']} ({days} days left - CRITICAL!)"
            exp_col, card_col = f"{RED}{BOLD}", RED
        elif days <= 30:
            exp_text = f"{ssl_info['not_after']} ({days} days left - RENEW SOON)"
            exp_col, card_col = f"{YELLOW}{BOLD}", YELLOW
        else:
            exp_text = f"{ssl_info['not_after']} ({days} days remaining)"
            exp_col, card_col = f"{GREEN}{BOLD}", GREEN

        san_preview = ", ".join(ssl_info["sans"][:4])
        if len(ssl_info["sans"]) > 4:
            san_preview += f" (+{len(ssl_info['sans']) - 4} more)"

        ssl_rows = [
            ("Common Name", ssl_info["cn"], WHITE),
            ("Issuer", ssl_info["issuer"], CYAN),
            ("Protocol", f"{ssl_info['protocol']} | {ssl_info['cipher']}", GREEN),
            ("Valid From", ssl_info["not_before"], WHITE),
            ("Valid Until", exp_text, exp_col),
            ("SAN Domains", san_preview or "-", WHITE),
        ]
        render_card(f"[ SSL/TLS CERTIFICATE :: {host} ]", ssl_rows, card_col)
    else:
        render_card(
            f"[ SSL/TLS CERTIFICATE :: {host} ]",
            [("Status", "UNAVAILABLE / VERIFICATION FAILED", f"{RED}{BOLD}"), ("Detail", ssl_info["error"], YELLOW)],
            RED,
        )

    # 2. DNS Table
    dns_table_rows = []
    dns_export_rows = []
    for rtype in ("A", "AAAA", "CNAME", "MX", "NS", "TXT"):
        for val in dns_info.get(rtype, [])[:5]:
            col = GREEN if rtype in ("A", "AAAA") else CYAN if rtype in ("MX", "NS") else WHITE
            dns_table_rows.append(([rtype, val], col))
            dns_export_rows.append([rtype, val])

    render_table(
        f"[ DNS RECORDS :: {host} ]",
        ["Type", "Record Value"],
        dns_table_rows,
        [8, 52],
        border_color=CYAN,
        footer=f"Total Records Listed: {len(dns_table_rows)}",
    )

    # 3. WHOIS Card
    if whois_info["ok"]:
        w_rows = [
            ("Root Domain", whois_info["domain"], WHITE),
            ("WHOIS Server", whois_info["server"], CYAN),
            ("Registrar", whois_info["registrar"], WHITE),
            ("Created", whois_info["created"], WHITE),
            ("Expires", whois_info["expires"], GREEN),
            ("Updated", whois_info["updated"], WHITE),
            ("Name Servers", whois_info["nameservers"], CYAN),
        ]
        render_card(f"[ WHOIS DOMAIN INFO :: {whois_info['domain']} ]", w_rows, CYAN)
    else:
        render_card(
            f"[ WHOIS DOMAIN INFO :: {whois_info['domain']} ]",
            [("Status", "UNAVAILABLE", YELLOW), ("Detail", whois_info["error"], WHITE)],
            YELLOW,
        )

    summary_export = [
        ("Target", host),
        ("SSL Status", f"VALID ({ssl_info['days_left']}d left)" if ssl_info["ok"] else f"ERROR: {ssl_info['error']}"),
        ("SSL Issuer", ssl_info.get("issuer", "-") if ssl_info["ok"] else "-"),
        ("WHOIS Registrar", whois_info.get("registrar", "-") if whois_info["ok"] else "-"),
        ("WHOIS Expiry", whois_info.get("expires", "-") if whois_info["ok"] else "-"),
        ("Inspected At", get_wib_timestamp()),
    ]
    entry = record_diagnostic(
        module="SSL/DNS/WHOIS Inspector",
        title=f"Domain Intelligence: {host}",
        summary_rows=summary_export,
        tables=[
            {"title": "DNS RECORDS", "headers": ["Type", "Value"], "rows": dns_export_rows}
        ],
    )
    prompt_export_entry(entry)
    pause_and_return()


# ==============================================================================
# MODULE ENTRYPOINT
# ==============================================================================
def run():
    """Interactive Network Recon hub."""
    try:
        while True:
            clear_screen()
            display_banner("NETWORK RECON & DIAGNOSTICS HUB")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}LAN / Wi-Fi Device Scanner (IP / MAC / Vendor / Hostname){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}TCP Port Scanner (Common / Web Dev / Custom Range){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Active Connections Monitor (Mini Netstat){RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}SSL Certificate, DNS Records & WHOIS Inspector{RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select recon tool [0-4]").lower()
            if choice == "1":
                _lan_scanner()
            elif choice == "2":
                _port_scanner()
            elif choice == "3":
                _netstat_monitor()
            elif choice == "4":
                _ssl_dns_whois_inspector()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
