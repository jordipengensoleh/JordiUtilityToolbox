#!/usr/bin/env python3
"""
[11] System Maintenance Module: Deep Junk & Cache Cleaner, Startup Apps Manager,
     and Focus / Game Mode (Heavy Process Manager)
Created By: Jordi Si Kasep Soleh

Takes full advantage of Windows Administrator (UAC) mode while remaining safe
and functional on Standard User Windows, Linux, and Android Termux.
"""

import ctypes
import glob
import json
import os
import shutil
import tempfile
import time

if os.name == "nt":
    import winreg

try:
    import psutil  # type: ignore

    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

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
    get_app_dir,
    get_wib_timestamp,
    is_admin,
    is_termux,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    render_table,
    scanning_animation,
)

PROJECT_ROOT = get_app_dir()
BACKUP_DIR = os.path.join(PROJECT_ROOT, "backups")
STARTUP_BACKUP_FILE = os.path.join(BACKUP_DIR, "startup_backup.json")

# Critical OS processes that Focus/Game Mode will NEVER terminate
PROTECTED_PROCESSES = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "winlogon.exe",
    "dwm.exe",
    "explorer.exe",
    "fontdrvhost.exe",
    "memory compression",
    "sihost.exe",
    "taskhostw.exe",
    "ctfmon.exe",
    "audiodg.exe",
    "conhost.exe",
    "windowsterminal.exe",
    "openconsole.exe",
    "cmd.exe",
    "powershell.exe",
    "pwsh.exe",
    "init",
    "systemd",
    "kthreadd",
    "sshd",
    "bash",
    "sh",
    "zsh",
}

# Common background/launcher apps suggested for Focus / Game Mode boost
BOOST_CANDIDATES = {
    "discord.exe",
    "spotify.exe",
    "steam.exe",
    "steamwebhelper.exe",
    "epicgameslauncher.exe",
    "epicwebhelper.exe",
    "onedrive.exe",
    "teams.exe",
    "ms-teams.exe",
    "slack.exe",
    "telegram.exe",
    "whatsapp.exe",
    "chrome.exe",
    "msedge.exe",
    "opera.exe",
    "brave.exe",
    "firefox.exe",
    "cortana.exe",
    "skype.exe",
    "adobeipcbroker.exe",
    "ccxprocess.exe",
}


# ==============================================================================
# [1] DEEP JUNK & CACHE CLEANER
# ==============================================================================
class _SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("i64Size", ctypes.c_longlong),
        ("i64NumItems", ctypes.c_longlong),
    ]


def _query_windows_recycle_bin():
    """Return (total_bytes, item_count) for Windows Recycle Bin."""
    if os.name != "nt":
        return 0, 0
    try:
        info = _SHQUERYRBINFO()
        info.cbSize = ctypes.sizeof(_SHQUERYRBINFO)
        hr = ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
        if hr == 0:
            return max(0, int(info.i64Size)), max(0, int(info.i64NumItems))
    except Exception:
        pass
    return 0, 0


def _empty_windows_recycle_bin():
    """Empty Windows Recycle Bin silently."""
    if os.name != "nt":
        return False
    try:
        # SHERB_NOCONFIRMATION (1) | SHERB_NOPROGRESSUI (2) | SHERB_NOSOUND (4) = 7
        hr = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7)
        return hr in (0, -2147418113)  # S_OK or already empty
    except Exception:
        return False


def _measure_paths(paths):
    """Calculate total bytes and file count across directories or glob patterns."""
    total_bytes = 0
    file_count = 0
    seen = set()

    for raw_p in paths:
        expanded = glob.glob(raw_p) if any(ch in raw_p for ch in "*?[") else [raw_p]
        for p in expanded:
            if not os.path.exists(p):
                continue
            if os.path.isfile(p):
                if p not in seen:
                    seen.add(p)
                    try:
                        total_bytes += os.path.getsize(p)
                        file_count += 1
                    except OSError:
                        pass
            elif os.path.isdir(p):
                for root, _, files in os.walk(p, onerror=lambda _: None):
                    for fname in files:
                        fpath = os.path.join(root, fname)
                        if fpath in seen:
                            continue
                        seen.add(fpath)
                        try:
                            total_bytes += os.path.getsize(fpath)
                            file_count += 1
                        except OSError:
                            pass
    return total_bytes, file_count


def _delete_paths_contents(paths):
    """Delete files inside target cache directories or glob matches safely."""
    freed = 0
    deleted = 0
    skipped = 0

    for raw_p in paths:
        expanded = glob.glob(raw_p) if any(ch in raw_p for ch in "*?[") else [raw_p]
        for p in expanded:
            if not os.path.exists(p):
                continue
            if os.path.isfile(p):
                try:
                    sz = os.path.getsize(p)
                    os.remove(p)
                    freed += sz
                    deleted += 1
                except OSError:
                    skipped += 1
            elif os.path.isdir(p):
                for root, dirs, files in os.walk(p, topdown=False, onerror=lambda _: None):
                    for fname in files:
                        fpath = os.path.join(root, fname)
                        try:
                            sz = os.path.getsize(fpath)
                            os.remove(fpath)
                            freed += sz
                            deleted += 1
                        except OSError:
                            skipped += 1
                    for dname in dirs:
                        dpath = os.path.join(root, dname)
                        try:
                            os.rmdir(dpath)
                        except OSError:
                            pass
    return freed, deleted, skipped


def discover_junk_targets():
    """Return list of safe junk/cache cleanup targets with measured size & file count."""
    targets = []
    home = os.path.expanduser("~")

    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
        win_dir = os.environ.get("WINDIR", r"C:\Windows")

        candidates = [
            ("User Temp Files (%TEMP%)", [tempfile.gettempdir()], False),
            ("Windows System Temp", [os.path.join(win_dir, "Temp")], True),
            (
                "Python pip & yt-dlp Cache",
                [
                    os.path.join(local_app, "pip", "Cache"),
                    os.path.join(local_app, "pip", "http"),
                    os.path.join(home, ".cache", "yt-dlp"),
                ],
                False,
            ),
            (
                "Browser Caches (Chrome/Edge/Brave/FF)",
                [
                    os.path.join(local_app, "Google", "Chrome", "User Data", "*", "Cache", "Cache_Data"),
                    os.path.join(local_app, "Google", "Chrome", "User Data", "*", "Code Cache"),
                    os.path.join(local_app, "Microsoft", "Edge", "User Data", "*", "Cache", "Cache_Data"),
                    os.path.join(local_app, "Microsoft", "Edge", "User Data", "*", "Code Cache"),
                    os.path.join(local_app, "BraveSoftware", "Brave-Browser", "User Data", "*", "Cache", "Cache_Data"),
                    os.path.join(local_app, "Mozilla", "Firefox", "Profiles", "*", "cache2"),
                ],
                False,
            ),
            (
                "Windows Thumbnail Cache",
                [os.path.join(local_app, "Microsoft", "Windows", "Explorer", "thumbcache_*.db")],
                False,
            ),
        ]
        if is_admin():
            candidates.append(("Windows Prefetch Cache", [os.path.join(win_dir, "Prefetch")], True))

        for name, paths, needs_admin in candidates:
            size_b, count = _measure_paths(paths)
            targets.append(
                {
                    "name": name,
                    "kind": "paths",
                    "paths": paths,
                    "size": size_b,
                    "count": count,
                    "admin": needs_admin,
                }
            )

        rb_bytes, rb_items = _query_windows_recycle_bin()
        targets.append(
            {
                "name": "Windows Recycle Bin",
                "kind": "recycle_bin",
                "paths": [],
                "size": rb_bytes,
                "count": rb_items,
                "admin": False,
            }
        )
    else:
        tmp_dir = os.environ.get("TMPDIR") or tempfile.gettempdir()
        candidates = [
            ("Temp Directory ($TMPDIR)", [tmp_dir]),
            ("Python pip Cache", [os.path.join(home, ".cache", "pip")]),
            ("yt-dlp & Media Cache", [os.path.join(home, ".cache", "yt-dlp")]),
            ("Thumbnail & Font Cache", [os.path.join(home, ".cache", "thumbnails")]),
        ]
        if is_termux():
            candidates.append(
                ("Termux APT Cache", ["/data/data/com.termux/cache/apt/archives"])
            )
        for name, paths in candidates:
            size_b, count = _measure_paths(paths)
            targets.append(
                {
                    "name": name,
                    "kind": "paths",
                    "paths": paths,
                    "size": size_b,
                    "count": count,
                    "admin": False,
                }
            )

    return targets


def _junk_cleaner():
    clear_screen()
    display_banner("SYSTEM MAINTENANCE :: DEEP JUNK & CACHE CLEANER")
    scanning_animation("Scanning safe temp & cache locations...", duration=0.55)

    targets = discover_junk_targets()
    total_reclaimable = sum(t["size"] for t in targets)
    total_files = sum(t["count"] for t in targets)

    rows = []
    for idx, t in enumerate(targets, 1):
        col = GREEN if t["size"] == 0 else (YELLOW if t["size"] < 100 * 1024 * 1024 else RED)
        rows.append(
            ([str(idx), t["name"], str(t["count"]), format_bytes(t["size"])], col)
        )

    render_table(
        "[ CLEANABLE JUNK & CACHE PREVIEW ]",
        ["#", "Category", "Items", "Size"],
        rows,
        [3, 35, 8, 12],
        border_color=CYAN,
        footer=f"Total Potential Savings: {format_bytes(total_reclaimable)} ({total_files} items)",
    )

    if total_reclaimable == 0 and total_files == 0:
        print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}Your system caches are already squeaky clean!{RESET}\n")
        pause_and_return()
        return

    print(
        f"{CYAN}{BOLD}[*]{RESET} {WHITE}Note: Only safe temp & cache files are targeted "
        f"(never browser passwords, cookies, or personal docs).{RESET}"
    )
    print(f"  {RED}{BOLD}[ALL]{RESET} {WHITE}Clean ALL categories above{RESET}")
    print(f"  {RED}{BOLD}[1,2..]{RESET} {WHITE}Enter comma-separated numbers to clean specific targets{RESET}")
    print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Cancel{RESET}\n")

    sel = prompt_input("Select targets to clean [ALL / 1,3 / 0]").strip().lower()
    if not sel or sel in ("0", "cancel", "back", "n"):
        return

    if sel == "all":
        chosen = targets
    else:
        chosen = []
        for tok in sel.split(","):
            tok = tok.strip()
            if tok.isdigit() and 1 <= int(tok) <= len(targets):
                chosen.append(targets[int(tok) - 1])
        if not chosen:
            print(f"{YELLOW}[!] No valid targets selected.{RESET}\n")
            pause_and_return()
            return

    est_bytes = sum(t["size"] for t in chosen)
    if not prompt_yes_no(
        f"Proceed cleaning {len(chosen)} category(s) (~{format_bytes(est_bytes)})?",
        default=False,
    ):
        return

    total_freed = 0
    total_deleted = 0
    total_skipped = 0

    for t in chosen:
        print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Cleaning {t['name']}...{RESET}")
        if t["kind"] == "recycle_bin":
            if _empty_windows_recycle_bin():
                total_freed += t["size"]
                total_deleted += t["count"]
            else:
                total_skipped += t["count"]
        else:
            f_b, d_cnt, s_cnt = _delete_paths_contents(t["paths"])
            total_freed += f_b
            total_deleted += d_cnt
            total_skipped += s_cnt

    render_card(
        "[ CLEANUP COMPLETE ]",
        [
            ("Space Reclaimed", format_bytes(total_freed), f"{GREEN}{BOLD}"),
            ("Items Removed", str(total_deleted), WHITE),
            ("In-Use Skipped", str(total_skipped), YELLOW if total_skipped else GREEN),
            ("Finished At", get_wib_timestamp(), CYAN),
        ],
        GREEN,
    )
    pause_and_return()


# ==============================================================================
# [2] STARTUP APPS MANAGER (WITH SAFE BACKUP & RESTORE)
# ==============================================================================
def _load_startup_backups():
    if not os.path.isfile(STARTUP_BACKUP_FILE):
        return []
    try:
        with open(STARTUP_BACKUP_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_startup_backups(items):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    with open(STARTUP_BACKUP_FILE, "w", encoding="utf-8") as fh:
        json.dump(items, fh, indent=2, ensure_ascii=False)


def list_startup_entries():
    """List OS startup programs across Windows (Registry + Startup folders) or Linux/Termux."""
    entries = []

    if os.name == "nt":
        reg_sources = [
            ("HKCU", winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
            ("HKLM", winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run"),
            ("HKLM32", winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"),
        ]
        for scope, hive, subkey in reg_sources:
            try:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
                    idx = 0
                    while True:
                        try:
                            name, val, vtype = winreg.EnumValue(key, idx)
                            entries.append(
                                {
                                    "kind": "registry",
                                    "scope": scope,
                                    "subkey": subkey,
                                    "name": name,
                                    "command": str(val),
                                    "vtype": vtype,
                                }
                            )
                            idx += 1
                        except OSError:
                            break
            except OSError:
                continue

        # Startup folders
        startup_dirs = [
            (
                "UserDir",
                os.path.join(
                    os.environ.get("APPDATA", ""),
                    r"Microsoft\Windows\Start Menu\Programs\Startup",
                ),
            ),
            (
                "CommonDir",
                os.path.join(
                    os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                    r"Microsoft\Windows\Start Menu\Programs\Startup",
                ),
            ),
        ]
        for scope, folder in startup_dirs:
            if folder and os.path.isdir(folder):
                try:
                    for fname in os.listdir(folder):
                        if fname.lower() == "desktop.ini":
                            continue
                        full = os.path.join(folder, fname)
                        entries.append(
                            {
                                "kind": "folder",
                                "scope": scope,
                                "subkey": folder,
                                "name": fname,
                                "command": full,
                                "vtype": 0,
                            }
                        )
                except OSError:
                    pass
    else:
        autostart = os.path.expanduser("~/.config/autostart")
        termux_boot = os.path.expanduser("~/.termux/boot")
        for scope, folder in (("Autostart", autostart), ("TermuxBoot", termux_boot)):
            if os.path.isdir(folder):
                try:
                    for fname in sorted(os.listdir(folder)):
                        entries.append(
                            {
                                "kind": "folder",
                                "scope": scope,
                                "subkey": folder,
                                "name": fname,
                                "command": os.path.join(folder, fname),
                                "vtype": 0,
                            }
                        )
                except OSError:
                    pass

    return entries


def _disable_windows_registry_entry(entry):
    hive = winreg.HKEY_CURRENT_USER if entry["scope"] == "HKCU" else winreg.HKEY_LOCAL_MACHINE
    try:
        with winreg.OpenKey(hive, entry["subkey"], 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, entry["name"])
    except PermissionError:
        return False, "Administrator privilege required to modify HKLM startup entries."
    except OSError as exc:
        return False, str(exc)

    backups = _load_startup_backups()
    backups.append(
        {
            "scope": entry["scope"],
            "subkey": entry["subkey"],
            "name": entry["name"],
            "command": entry["command"],
            "vtype": entry["vtype"],
            "disabled_at": get_wib_timestamp(),
        }
    )
    _save_startup_backups(backups)
    return True, "Entry disabled and backed up safely."


def _restore_windows_registry_entry(backup_idx):
    backups = _load_startup_backups()
    if not (0 <= backup_idx < len(backups)):
        return False, "Invalid backup index."
    item = backups[backup_idx]
    hive = winreg.HKEY_CURRENT_USER if item["scope"] == "HKCU" else winreg.HKEY_LOCAL_MACHINE
    try:
        with winreg.OpenKey(hive, item["subkey"], 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(
                key, item["name"], 0, item.get("vtype", winreg.REG_SZ), item["command"]
            )
    except PermissionError:
        return False, "Administrator privilege required to restore HKLM entry."
    except OSError as exc:
        return False, str(exc)

    backups.pop(backup_idx)
    _save_startup_backups(backups)
    return True, f"Restored '{item['name']}' to {item['scope']} startup."


def _startup_manager():
    while True:
        clear_screen()
        display_banner("SYSTEM MAINTENANCE :: STARTUP APPS MANAGER")
        entries = list_startup_entries()
        backups = _load_startup_backups()

        rows = [
            ([str(i + 1), e["scope"], e["name"], e["command"]], CYAN if e["scope"] == "HKCU" else WHITE)
            for i, e in enumerate(entries[:25])
        ]
        render_table(
            f"[ STARTUP ENTRIES ({len(entries)} FOUND) ]",
            ["#", "Scope", "App Name", "Command / Path"],
            rows,
            [3, 9, 17, 29],
            border_color=CYAN,
            footer=f"Disabled Backups Available: {len(backups)} | {OPERATOR_NAME}",
        )

        if os.name == "nt":
            print(f"  {RED}{BOLD}[D]{RESET} {WHITE}Disable a Registry Startup Entry (auto-backed up){RESET}")
            print(f"  {RED}{BOLD}[R]{RESET} {GREEN}Restore a Previously Disabled Entry ({len(backups)} saved){RESET}")
        print(f"  {RED}{BOLD}[I]{RESET} {WHITE}Inspect Full Command of an Entry{RESET}")
        print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

        ch = prompt_input("Select action").lower()
        if ch == "i" and entries:
            idx_s = prompt_input(f"Enter # [1-{len(entries)}]")
            if idx_s.isdigit() and 1 <= int(idx_s) <= len(entries):
                e = entries[int(idx_s) - 1]
                render_card(
                    f"[ STARTUP ENTRY :: {e['name']} ]",
                    [
                        ("Scope", e["scope"], CYAN),
                        ("Type", e["kind"].upper(), WHITE),
                        ("Location", e["subkey"], WHITE),
                        ("Command", e["command"], GREEN),
                    ],
                    CYAN,
                )
                pause_and_return()
        elif ch == "d" and os.name == "nt" and entries:
            idx_s = prompt_input(f"Enter # to disable [1-{len(entries)}]")
            if idx_s.isdigit() and 1 <= int(idx_s) <= len(entries):
                e = entries[int(idx_s) - 1]
                if e["kind"] != "registry":
                    print(f"{YELLOW}[!] Only Registry Run entries can be disabled/restored automatically.{RESET}\n")
                    pause_and_return()
                    continue
                if prompt_yes_no(f"Disable startup '{e['name']}' ({e['scope']})?", default=False):
                    ok, msg = _disable_windows_registry_entry(e)
                    col = GREEN if ok else RED
                    print(f"{col}{BOLD}[{'+' if ok else '!'}]{RESET} {WHITE}{msg}{RESET}\n")
                    pause_and_return()
        elif ch == "r" and os.name == "nt":
            if not backups:
                print(f"{YELLOW}[!] No disabled startup backups saved yet.{RESET}\n")
                pause_and_return()
                continue
            b_rows = [
                ([str(i + 1), b["scope"], b["name"], b.get("disabled_at", "-")], WHITE)
                for i, b in enumerate(backups)
            ]
            render_table(
                "[ BACKED-UP DISABLED STARTUP ENTRIES ]",
                ["#", "Scope", "App Name", "Disabled At"],
                b_rows,
                [3, 8, 22, 23],
                border_color=GREEN,
            )
            idx_s = prompt_input(f"Enter backup # to restore [1-{len(backups)}, 0 to cancel]")
            if idx_s.isdigit() and 1 <= int(idx_s) <= len(backups):
                ok, msg = _restore_windows_registry_entry(int(idx_s) - 1)
                col = GREEN if ok else RED
                print(f"{col}{BOLD}[{'+' if ok else '!'}]{RESET} {WHITE}{msg}{RESET}\n")
                pause_and_return()
        elif ch in ("0", "back", "exit"):
            return


# ==============================================================================
# [3] FOCUS / GAME MODE (HEAVY PROCESS MANAGER)
# ==============================================================================
def _get_ancestor_pids():
    """Return set containing current PID and all ancestor PIDs so toolbox never kills itself."""
    pids = {os.getpid()}
    if HAS_PSUTIL:
        try:
            proc = psutil.Process(os.getpid())
            for parent in proc.parents():
                pids.add(parent.pid)
        except Exception:
            pass
    return pids


def list_heavy_processes(sort_by="ram", limit=15):
    """Return list of non-protected running processes sorted by RAM or CPU."""
    if not HAS_PSUTIL:
        return []

    protected_pids = _get_ancestor_pids() | {0, 4}
    # Prime CPU measurement slightly when sorting by CPU
    procs = []
    for p in psutil.process_iter(["pid", "name", "memory_info", "cpu_percent"]):
        try:
            info = p.info
            pid = info["pid"]
            name = info["name"] or ""
            if pid in protected_pids or name.lower() in PROTECTED_PROCESSES:
                continue
            mem = info["memory_info"].rss if info.get("memory_info") else 0
            cpu = info.get("cpu_percent") or 0.0
            procs.append(
                {
                    "pid": pid,
                    "name": name,
                    "ram": mem,
                    "cpu": cpu,
                    "boostable": name.lower() in BOOST_CANDIDATES,
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    key_fn = (lambda x: x["cpu"]) if sort_by == "cpu" else (lambda x: x["ram"])
    procs.sort(key=key_fn, reverse=True)
    return procs[:limit]


def _terminate_pid(pid):
    """Safely terminate a non-protected process and return (ok, message)."""
    if pid in (_get_ancestor_pids() | {0, 4}):
        return False, "Refused: protected toolbox/system PID."
    try:
        p = psutil.Process(pid)
        if (p.name() or "").lower() in PROTECTED_PROCESSES:
            return False, f"Refused: '{p.name()}' is a protected OS process."
        p.terminate()
        try:
            p.wait(timeout=2.5)
        except psutil.TimeoutExpired:
            p.kill()
        return True, f"Terminated {p.name()} (PID {pid})"
    except psutil.NoSuchProcess:
        return True, f"PID {pid} already exited."
    except psutil.AccessDenied:
        return False, f"Access denied on PID {pid} (try Run as Administrator)."
    except Exception as exc:
        return False, str(exc)


def _focus_game_mode():
    if not HAS_PSUTIL:
        clear_screen()
        display_banner("SYSTEM MAINTENANCE :: FOCUS / GAME MODE")
        print(
            f"{YELLOW}[!] This feature requires 'psutil'. "
            f"Install it via Dependency Manager [D].{RESET}\n"
        )
        pause_and_return()
        return

    sort_by = "ram"
    while True:
        clear_screen()
        display_banner("SYSTEM MAINTENANCE :: FOCUS / GAME MODE")
        procs = list_heavy_processes(sort_by=sort_by, limit=15)

        rows = []
        for idx, p in enumerate(procs, 1):
            tag = "BOOST" if p["boostable"] else "USER"
            col = YELLOW if p["boostable"] else WHITE
            rows.append(
                (
                    [
                        str(idx),
                        p["name"],
                        str(p["pid"]),
                        format_bytes(p["ram"]),
                        f"{p['cpu']:.1f}%",
                        tag,
                    ],
                    col,
                )
            )

        vm = psutil.virtual_memory()
        render_table(
            f"[ TOP 15 HEAVY PROCESSES (SORTED BY {sort_by.upper()}) ]",
            ["#", "Process Name", "PID", "RAM", "CPU", "Tag"],
            rows,
            [3, 21, 7, 11, 7, 6],
            border_color=CYAN,
            footer=f"RAM Used: {format_bytes(vm.used)} / {format_bytes(vm.total)} ({vm.percent:.1f}%)",
        )

        print(
            f"  {RED}{BOLD}[K]{RESET} {WHITE}Kill Selected Process(es) (e.g. 1,3){RESET}  "
            f"{RED}{BOLD}[B]{RESET} {GREEN}One-Click Focus Boost (Close BOOST Apps){RESET}"
        )
        print(
            f"  {RED}{BOLD}[M]{RESET} {WHITE}Sort by RAM{RESET}   "
            f"{RED}{BOLD}[C]{RESET} {WHITE}Sort by CPU{RESET}   "
            f"{RED}{BOLD}[R]{RESET} {CYAN}Refresh{RESET}   "
            f"{RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n"
        )

        ch = prompt_input("Select action [K, B, M, C, R, 0]").lower()
        if ch == "m":
            sort_by = "ram"
        elif ch == "c":
            sort_by = "cpu"
        elif ch == "r":
            continue
        elif ch == "k" and procs:
            raw = prompt_input("Enter # to terminate (comma-separated, e.g. 1,2)")
            targets = []
            for tok in raw.split(","):
                tok = tok.strip()
                if tok.isdigit() and 1 <= int(tok) <= len(procs):
                    targets.append(procs[int(tok) - 1])
            if not targets:
                continue
            names = ", ".join(f"{t['name']}({t['pid']})" for t in targets)
            if prompt_yes_no(f"Terminate {names}?", default=False):
                freed_ram = 0
                for t in targets:
                    ok, msg = _terminate_pid(t["pid"])
                    if ok:
                        freed_ram += t["ram"]
                        print(f"{GREEN}[+]{RESET} {WHITE}{msg}{RESET}")
                    else:
                        print(f"{RED}[!]{RESET} {YELLOW}{msg}{RESET}")
                print(f"\n{GREEN}{BOLD}[+]{RESET} {WHITE}Estimated RAM Freed:{RESET} {GREEN}{BOLD}{format_bytes(freed_ram)}{RESET}\n")
                pause_and_return()
        elif ch == "b":
            # Find all running BOOST_CANDIDATES processes
            protected_pids = _get_ancestor_pids() | {0, 4}
            boost_targets = []
            for p in psutil.process_iter(["pid", "name", "memory_info"]):
                try:
                    nm = (p.info["name"] or "").lower()
                    if p.info["pid"] not in protected_pids and nm in BOOST_CANDIDATES:
                        boost_targets.append(
                            (p.info["pid"], p.info["name"], p.info["memory_info"].rss if p.info.get("memory_info") else 0)
                        )
                except Exception:
                    continue
            if not boost_targets:
                print(f"{GREEN}[+] No common background launchers/browsers detected running!{RESET}\n")
                pause_and_return()
                continue
            total_ram = sum(x[2] for x in boost_targets)
            unique_names = sorted({x[1] for x in boost_targets})
            print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Apps found ({len(boost_targets)} processes):{RESET} {YELLOW}{', '.join(unique_names)}{RESET}")
            print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Potential RAM Freed:{RESET} {GREEN}{BOLD}{format_bytes(total_ram)}{RESET}\n")
            if prompt_yes_no("Close all these background apps for Focus/Game Mode?", default=False):
                freed = 0
                closed = 0
                for pid, _, ram in boost_targets:
                    ok, _ = _terminate_pid(pid)
                    if ok:
                        freed += ram
                        closed += 1
                render_card(
                    "[ FOCUS / GAME MODE ACTIVATED ]",
                    [
                        ("Processes Closed", str(closed), GREEN),
                        ("Est. RAM Freed", format_bytes(freed), f"{GREEN}{BOLD}"),
                        ("Timestamp", get_wib_timestamp(), CYAN),
                    ],
                    GREEN,
                )
                pause_and_return()
        elif ch in ("0", "back", "exit"):
            return


# ==============================================================================
# MODULE ENTRYPOINT
# ==============================================================================
def run():
    """Interactive System Maintenance hub."""
    try:
        while True:
            clear_screen()
            display_banner("SYSTEM CLEANER, STARTUP & FOCUS MODE")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Deep Junk & Cache Cleaner (Preview Before Delete){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Startup Apps Manager (View / Safe Disable / Restore){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Focus / Game Mode (Heavy Background Process Manager){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select maintenance tool [0-3]").lower()
            if choice == "1":
                _junk_cleaner()
            elif choice == "2":
                _startup_manager()
            elif choice == "3":
                _focus_game_mode()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
