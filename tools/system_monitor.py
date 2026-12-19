#!/usr/bin/env python3
"""
[4] System Monitor Module (CPU / RAM / Disk / Temperature)
Created By: Jordi Si Kasep Soleh

Cross-platform hardware telemetry for Windows 11, Android Termux, and Linux.
Uses psutil when available and automatically falls back to native Win32 APIs
(ctypes) on Windows and /proc + Android Termux probes on Linux/Termux.
"""

import ctypes
import glob
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time

from tools.report_exporter import record_diagnostic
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
    display_banner,
    format_bytes,
    format_duration,
    get_box_width,
    get_wib_timestamp,
    is_termux,
    pause_and_return,
    prompt_input,
    render_bar,
    truncate_text,
)

try:
    import psutil  # type: ignore

    HAS_PSUTIL = True
except ImportError:
    psutil = None
    HAS_PSUTIL = False

if os.name == "nt":
    import msvcrt
else:
    import select
    try:
        import termios
        import tty

        HAS_TERMIOS = True
    except ImportError:
        HAS_TERMIOS = False


# ==============================================================================
# NATIVE WINDOWS FALLBACK COLLECTORS (CTYPES)
# ==============================================================================
class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", ctypes.c_uint32), ("dwHighDateTime", ctypes.c_uint32)]


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_uint32),
        ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


def _filetime_to_int(ft):
    return (ft.dwHighDateTime << 32) | ft.dwLowDateTime


def _get_win_cpu_times():
    idle, kernel, user = _FILETIME(), _FILETIME(), _FILETIME()
    ctypes.windll.kernel32.GetSystemTimes(
        ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
    )
    return _filetime_to_int(idle), _filetime_to_int(kernel), _filetime_to_int(user)


def _read_proc_stat_cpu():
    """Read aggregate CPU times from /proc/stat on Linux/Termux."""
    with open("/proc/stat", "r", encoding="utf-8") as fh:
        line = fh.readline()
    parts = line.split()
    if not parts or parts[0] != "cpu":
        return None
    nums = [int(x) for x in parts[1:]]
    idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
    total = sum(nums)
    return idle, total


def _get_cpu_percent(interval=0.5):
    """Return (cpu_percent_or_None, note_tag) safely across Windows & Termux."""
    if HAS_PSUTIL:
        try:
            return float(psutil.cpu_percent(interval=interval)), ""
        except (PermissionError, OSError):
            pass

    if os.name == "nt":
        i1, k1, u1 = _get_win_cpu_times()
        time.sleep(interval)
        i2, k2, u2 = _get_win_cpu_times()
        idle_delta = i2 - i1
        total_delta = (k2 - k1) + (u2 - u1)
        if total_delta <= 0:
            return 0.0, ""
        busy = max(0.0, 100.0 * (1.0 - (idle_delta / total_delta)))
        return min(100.0, busy), ""

    # Linux / Termux fallback 1: /proc/stat
    try:
        s1 = _read_proc_stat_cpu()
        time.sleep(interval)
        s2 = _read_proc_stat_cpu()
        if s1 and s2:
            idle_d = s2[0] - s1[0]
            total_d = s2[1] - s1[1]
            if total_d > 0:
                return max(0.0, min(100.0, 100.0 * (1.0 - idle_d / total_d))), ""
    except (PermissionError, OSError):
        time.sleep(interval)

    # Linux / Android SELinux fallback 2: 1-minute load average
    try:
        load1 = os.getloadavg()[0]
        cores = max(1, os.cpu_count() or 1)
        est = max(0.0, min(100.0, (load1 / cores) * 100.0))
        return est, "(Load Est.)"
    except (AttributeError, OSError):
        return None, ""


def _get_ram_stats():
    """Return (used_bytes, total_bytes, percent) across Windows, Termux, and Linux."""
    if HAS_PSUTIL:
        try:
            mem = psutil.virtual_memory()
            return mem.used, mem.total, mem.percent
        except Exception:
            pass

    if os.name == "nt":
        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        total = stat.ullTotalPhys
        used = total - stat.ullAvailPhys
        pct = (used / total * 100.0) if total else 0.0
        return used, total, pct

    # Linux / Termux /proc/meminfo (readable even without root on Android)
    try:
        info = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split(":")
                if len(parts) == 2:
                    key = parts[0].strip()
                    val_kb = int(parts[1].strip().split()[0])
                    info[key] = val_kb * 1024
        total = info.get("MemTotal", 0)
        avail = info.get("MemAvailable")
        if avail is None:
            avail = info.get("MemFree", 0) + info.get("Buffers", 0) + info.get("Cached", 0)
        used = max(0, total - avail)
        pct = (used / total * 100.0) if total else 0.0
        return used, total, pct
    except Exception:
        return 0, 0, 0.0


def _get_uptime_seconds():
    if HAS_PSUTIL:
        try:
            return max(0.0, time.time() - psutil.boot_time())
        except Exception:
            pass
    if os.name == "nt":
        return ctypes.windll.kernel32.GetTickCount64() / 1000.0
    try:
        with open("/proc/uptime", "r", encoding="utf-8") as fh:
            return float(fh.read().split()[0])
    except Exception:
        return 0.0


def _get_host_and_os():
    """Return clean (host_os_str, processor_str) including Android device model on Termux."""
    cores = os.cpu_count() or 1
    if is_termux() and os.name != "nt":
        model = ""
        android_ver = ""
        if shutil.which("getprop"):
            try:
                model = subprocess.run(
                    ["getprop", "ro.product.model"], capture_output=True, text=True, timeout=2
                ).stdout.strip()
                android_ver = subprocess.run(
                    ["getprop", "ro.build.version.release"], capture_output=True, text=True, timeout=2
                ).stdout.strip()
            except Exception:
                pass
        host_label = model or socket.gethostname()
        os_label = f"Android {android_ver} (Termux)" if android_ver else "Android (Termux)"
        arch = platform.machine() or "ARM"
        return f"{host_label} ({os_label})", f"{cores} Cores | {arch}"

    hostname = socket.gethostname()
    os_name = f"{platform.system()} {platform.release()}"
    cpu_model = platform.processor() or platform.machine() or "Unknown CPU"
    return f"{hostname} ({os_name})", f"{cores} Logical Cores | {cpu_model}"


def _get_disk_stats():
    """Return list of (label, used, total, percent) for local storage."""
    disks = []

    # Termux / Android storage paths
    if is_termux() and os.name != "nt":
        seen_devs = set()
        candidates = [
            ("Internal", "/sdcard"),
            ("Shared", os.path.expanduser("~/storage/shared")),
            ("Termux", os.path.expanduser("~")),
        ]
        for label, path in candidates:
            if not os.path.isdir(path):
                continue
            try:
                st = os.stat(path)
                usage = shutil.disk_usage(path)
                key = (st.st_dev, usage.total)
                if key in seen_devs or usage.total <= 0:
                    continue
                seen_devs.add(key)
                pct = (usage.used / usage.total * 100.0)
                disks.append((label, usage.used, usage.total, pct))
            except OSError:
                continue
        return disks

    if HAS_PSUTIL:
        seen = set()
        for part in psutil.disk_partitions(all=False):
            if part.mountpoint in seen or "cdrom" in part.opts.lower():
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
                if usage.total <= 0:
                    continue
                disks.append((part.mountpoint, usage.used, usage.total, usage.percent))
                seen.add(part.mountpoint)
            except OSError:
                continue
        if disks:
            return disks

    if os.name == "nt":
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for idx in range(26):
            if bitmask & (1 << idx):
                drive = f"{chr(65 + idx)}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(drive) == 3:
                    try:
                        usage = shutil.disk_usage(drive)
                        pct = (usage.used / usage.total * 100.0) if usage.total else 0.0
                        disks.append((drive, usage.used, usage.total, pct))
                    except OSError:
                        continue
    else:
        try:
            usage = shutil.disk_usage("/")
            pct = (usage.used / usage.total * 100.0) if usage.total else 0.0
            disks.append(("/", usage.used, usage.total, pct))
        except OSError:
            pass
    return disks


def _format_temp(celsius, source=""):
    suffix = f" ({source})" if source else ""
    if celsius < 65.0:
        return f"{celsius:.1f} C [NORMAL]{suffix}", f"{GREEN}{BOLD}"
    if celsius < 82.0:
        return f"{celsius:.1f} C [WARM]{suffix}", f"{YELLOW}{BOLD}"
    return f"{celsius:.1f} C [HOT]{suffix}", f"{RED}{BOLD}"


def _get_cpu_temperature():
    """Read CPU/device thermal sensor temperature in Celsius across Windows, Termux, and Linux."""
    # 1. psutil sensors (Linux / supported devices)
    if HAS_PSUTIL and hasattr(psutil, "sensors_temperatures"):
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                for key in ("coretemp", "k10temp", "zenpower", "cpu_thermal", "acpitz"):
                    if key in temps and temps[key]:
                        return _format_temp(temps[key][0].current)
                first_group = next(iter(temps.values()))
                if first_group:
                    return _format_temp(first_group[0].current)
        except Exception:
            pass

    # 2. Android / Termux: Termux:API battery/device temp & sysfs thermal zones
    if is_termux() and os.name != "nt":
        if shutil.which("termux-battery-status"):
            try:
                proc = subprocess.run(
                    ["termux-battery-status"], capture_output=True, text=True, timeout=3
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    data = json.loads(proc.stdout)
                    temp = data.get("temperature")
                    if temp is not None:
                        val = float(temp)
                        if 5.0 <= val <= 110.0:
                            return _format_temp(val, "Battery")
            except Exception:
                pass

    if os.name != "nt":
        for path in sorted(glob.glob("/sys/class/thermal/thermal_zone*/temp"))[:10]:
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    raw = float(fh.read().strip())
                val = raw / 1000.0 if raw > 200 else raw
                if 5.0 <= val <= 120.0:
                    return _format_temp(val)
            except Exception:
                continue
        if is_termux():
            return "N/A (Install Termux:API for temp)", YELLOW
        return "N/A (Sensor not exposed)", YELLOW

    # 3. Windows WMI / CIM thermal queries
    ps_script = (
        "$t=$null;"
        "foreach($ns in 'root/LibreHardwareMonitor','root/OpenHardwareMonitor'){"
        "  try{"
        "    $s=Get-CimInstance -Namespace $ns -ClassName Sensor -ErrorAction Stop "
        "       | Where-Object {$_.SensorType -eq 'Temperature' -and $_.Name -match 'CPU|Package|Core'} "
        "       | Select-Object -First 1;"
        "    if($s){$t=[double]$s.Value; break}"
        "  }catch{}"
        "}"
        "if($null -eq $t){"
        "  try{"
        "    $z=Get-CimInstance -Namespace root/WMI -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction Stop "
        "       | Select-Object -First 1;"
        "    if($z){$t=([double]$z.CurrentTemperature / 10.0) - 273.15}"
        "  }catch{}"
        "}"
        "if($null -ne $t){[math]::Round($t, 1)}"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=NO_WINDOW_FLAGS,
        )
        out = proc.stdout.strip()
        if out:
            val = float(out)
            if 5.0 <= val <= 120.0:
                return _format_temp(val)
    except Exception:
        pass

    return "N/A (Run as Admin or sensor not exposed)", YELLOW


def _render_dashboard(
    cpu_pct, cpu_note, ram_used, ram_total, ram_pct, disks, temp_text, temp_color, live_mode=False
):
    """Render the responsive Neon Tech hardware telemetry dashboard."""
    width = get_box_width()
    inner_width = width - 4
    label_w = 12 if width >= 56 else 10
    val_max = max(12, inner_width - (label_w + 3))

    top_bottom = "+" + ("=" * (width - 2)) + "+"
    mid_divider = "+" + ("-" * (width - 2)) + "+"

    host_os, proc_str = _get_host_and_os()
    uptime_str = format_duration(_get_uptime_seconds())
    if HAS_PSUTIL:
        backend = "psutil"
    elif os.name == "nt":
        backend = "Windows Win32 API"
    elif is_termux():
        backend = "Android /proc API"
    else:
        backend = "Linux /proc API"

    title = "[ LIVE SYSTEM MONITOR ]" if live_mode else "[ SYSTEM TELEMETRY SNAPSHOT ]"

    print(f"{CYAN}{BOLD}{top_bottom}{RESET}")
    print(
        f"{CYAN}{BOLD}|{RESET} "
        f"{WHITE}{BOLD}{truncate_text(title, inner_width).center(inner_width)}{RESET} "
        f"{CYAN}{BOLD}|{RESET}"
    )
    print(f"{CYAN}{BOLD}{top_bottom}{RESET}")

    def _print_row(label, value_colored, raw_len):
        lbl = truncate_text(label, label_w)
        prefix_plain = f"{lbl:<{label_w}} : "
        pad = max(0, inner_width - len(prefix_plain) - raw_len)
        print(
            f"{CYAN}{BOLD}|{RESET} "
            f"{CYAN}{BOLD}{prefix_plain}{RESET}{value_colored}{' ' * pad} "
            f"{CYAN}{BOLD}|{RESET}"
        )

    host_val = truncate_text(host_os, val_max)
    _print_row("Host / OS", f"{WHITE}{host_val}{RESET}", len(host_val))

    cpu_val = truncate_text(proc_str, val_max)
    _print_row("Processor", f"{WHITE}{cpu_val}{RESET}", len(cpu_val))

    up_val = truncate_text(uptime_str, val_max)
    _print_row("Uptime", f"{WHITE}{up_val}{RESET}", len(up_val))

    bk_val = truncate_text(backend, val_max)
    _print_row("Backend", f"{CYAN}{bk_val}{RESET}", len(bk_val))

    print(f"{CYAN}{mid_divider}{RESET}")

    bar_w = 16 if width >= 62 else 10
    bar_plain_len = bar_w + 9  # [bar_w] + space + "100.0%"

    # CPU Gauge
    if cpu_pct is None:
        na_msg = truncate_text("N/A (Restricted by OS)", val_max)
        _print_row("CPU Usage", f"{YELLOW}{na_msg}{RESET}", len(na_msg))
    else:
        cpu_bar = render_bar(cpu_pct, width=bar_w)
        note_space = val_max - bar_plain_len - 1
        if cpu_note and note_space >= len(cpu_note):
            _print_row(
                "CPU Usage",
                f"{cpu_bar} {CYAN}{cpu_note}{RESET}",
                bar_plain_len + 1 + len(cpu_note),
            )
        else:
            _print_row("CPU Usage", cpu_bar, bar_plain_len)

    # RAM Gauge
    ram_bar = render_bar(ram_pct, width=bar_w)
    ram_detail = f"({format_bytes(ram_used)} / {format_bytes(ram_total)})"
    max_detail = val_max - bar_plain_len - 1
    if max_detail >= 8:
        ram_detail_fit = truncate_text(ram_detail, max_detail)
        _print_row(
            "RAM Usage",
            f"{ram_bar} {WHITE}{ram_detail_fit}{RESET}",
            bar_plain_len + 1 + len(ram_detail_fit),
        )
    else:
        _print_row("RAM Usage", ram_bar, bar_plain_len)

    # Temperature
    temp_fit = truncate_text(temp_text, val_max)
    temp_lbl = "Temperature" if label_w >= 11 else "Temp"
    _print_row(temp_lbl, f"{temp_color}{temp_fit}{RESET}", len(temp_fit))

    print(f"{CYAN}{mid_divider}{RESET}")

    # Disk Drives
    if not disks:
        msg = truncate_text("No accessible storage detected.", val_max)
        _print_row("Storage", f"{YELLOW}{msg}{RESET}", len(msg))
    else:
        for mount, used, total, pct in disks[:5]:
            bar = render_bar(pct, width=bar_w)
            detail = f"({format_bytes(used)} / {format_bytes(total)})"
            max_d = val_max - bar_plain_len - 1
            lbl_disk = f"Disk {mount.rstrip(os.sep)}" if mount != "/" else "Disk /"
            if max_d >= 8:
                detail_fit = truncate_text(detail, max_d)
                _print_row(
                    lbl_disk,
                    f"{bar} {WHITE}{detail_fit}{RESET}",
                    bar_plain_len + 1 + len(detail_fit),
                )
            else:
                _print_row(lbl_disk, bar, bar_plain_len)

    print(f"{CYAN}{mid_divider}{RESET}")
    ts = f"Updated: {get_wib_timestamp()} | {OPERATOR_NAME}"
    ts_fit = truncate_text(ts, inner_width).center(inner_width)
    print(
        f"{CYAN}{BOLD}|{RESET} "
        f"{WHITE}{BOLD}{ts_fit}{RESET} "
        f"{CYAN}{BOLD}|{RESET}"
    )
    print(f"{CYAN}{BOLD}{top_bottom}{RESET}")


def _wait_or_quit(seconds=1.0):
    """Sleep up to `seconds`, returning True if user presses Q or Esc (Windows & Termux)."""
    end_wait = time.monotonic() + seconds
    if os.name == "nt":
        while time.monotonic() < end_wait:
            if msvcrt.kbhit():
                key = msvcrt.getwch()
                if key.lower() == "q" or key == "\x1b":
                    return True
            time.sleep(0.1)
        return False

    # POSIX / Termux non-blocking keypress detection when attached to a TTY
    if HAS_TERMIOS and sys.stdin.isatty():
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            while time.monotonic() < end_wait:
                timeout = max(0.05, min(0.1, end_wait - time.monotonic()))
                ready, _, _ = select.select([sys.stdin], [], [], timeout)
                if ready:
                    ch = sys.stdin.read(1)
                    if ch.lower() == "q" or ch == "\x1b":
                        return True
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        return False

    time.sleep(seconds)
    return False


def _live_monitor():
    """Run auto-refreshing live hardware dashboard until Q/Esc/Ctrl+C."""
    temp_text, temp_color = _get_cpu_temperature()
    last_temp_check = time.monotonic()

    if HAS_PSUTIL:
        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            pass

    try:
        while True:
            cpu_pct, cpu_note = _get_cpu_percent(interval=0.5)
            ram_used, ram_total, ram_pct = _get_ram_stats()
            disks = _get_disk_stats()

            if time.monotonic() - last_temp_check >= 6.0:
                temp_text, temp_color = _get_cpu_temperature()
                last_temp_check = time.monotonic()

            clear_screen()
            display_banner("SYSTEM MONITOR (CPU / RAM / TEMP)")
            _render_dashboard(
                cpu_pct,
                cpu_note,
                ram_used,
                ram_total,
                ram_pct,
                disks,
                temp_text,
                temp_color,
                live_mode=True,
            )
            print(
                f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Auto-refreshing every 1.5s. "
                f"Press {RED}{BOLD}Q{RESET}{WHITE} or {RED}{BOLD}Ctrl+C{RESET}{WHITE} to stop...{RESET}"
            )

            if _wait_or_quit(1.0):
                return
    except KeyboardInterrupt:
        return


def _snapshot_monitor():
    """Take a single system telemetry snapshot."""
    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Collecting system telemetry...{RESET}")
    cpu_pct, cpu_note = _get_cpu_percent(interval=0.6)
    ram_used, ram_total, ram_pct = _get_ram_stats()
    disks = _get_disk_stats()
    temp_text, temp_color = _get_cpu_temperature()

    clear_screen()
    display_banner("SYSTEM MONITOR (CPU / RAM / TEMP)")
    _render_dashboard(
        cpu_pct,
        cpu_note,
        ram_used,
        ram_total,
        ram_pct,
        disks,
        temp_text,
        temp_color,
        live_mode=False,
    )
    cpu_str = "N/A (Restricted)" if cpu_pct is None else f"{cpu_pct:.1f}% ({cpu_note})"
    record_diagnostic(
        module="System Monitor",
        title="System Hardware Snapshot",
        summary_rows=[
            ("CPU Usage", cpu_str),
            ("RAM Usage", f"{format_bytes(ram_used)} / {format_bytes(ram_total)} ({ram_pct:.1f}%)"),
            ("Temperature", temp_text),
            ("Captured At", get_wib_timestamp()),
        ],
        tables=[
            {
                "title": "DISK STORAGE",
                "headers": ["Mount", "Used", "Total", "Usage %"],
                "rows": [
                    [d[0], format_bytes(d[1]), format_bytes(d[2]), f"{d[3]:.1f}%"]
                    for d in disks
                ],
            }
        ],
    )
    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Snapshot logged to Report Exporter [R].{RESET}")
    print()
    pause_and_return()


def run():
    """Interactive menu for the System Monitor module."""
    try:
        while True:
            clear_screen()
            display_banner("SYSTEM MONITOR (CPU / RAM / TEMP)")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Live System Dashboard (Real-Time Auto Refresh){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Quick Hardware Snapshot{RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select mode [0-2]")
            if choice == "1":
                _live_monitor()
            elif choice == "2":
                _snapshot_monitor()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection. Choose 0, 1, or 2.{RESET}")
                time.sleep(0.9)
    except (KeyboardInterrupt, EOFError):
        print()
