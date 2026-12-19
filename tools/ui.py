#!/usr/bin/env python3
"""
Shared Neon Tech UI components and cross-platform utilities
for JORDI Diagnostic Toolbox (Windows 11 + Android Termux + Linux).
Created By: Jordi Si Kasep Soleh
"""

import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta

# Enable ANSI color support in Windows 11 terminals (CLI only; skip in windowed GUI)
NO_WINDOW_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
if os.name == "nt" and sys.stdout is not None and hasattr(sys.stdout, "fileno"):
    try:
        if sys.stdout.isatty():
            os.system("")
    except Exception:
        pass


def is_frozen():
    """Return True when running as a standalone PyInstaller .exe executable."""
    return bool(getattr(sys, "frozen", False))


def get_app_dir():
    """Return persistent application directory (next to .exe when frozen, else project root)."""
    if is_frozen():
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def set_window_title(title="JORDI All-in-One Toolbox | Created By: Jordi Si Kasep Soleh"):
    """Set console window title on Windows terminals."""
    if os.name == "nt":
        try:
            ctypes.windll.kernel32.SetConsoleTitleW(str(title))
        except Exception:
            pass

# ==============================================================================
# ANSI COLOR CONSTANTS & CONFIGURATION
# ==============================================================================
RESET = "\033[0m"
BOLD = "\033[1m"
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
WHITE = "\033[97m"

OPERATOR_NAME = "Jordi Si Kasep Soleh"
DEFAULT_BOX_WIDTH = 68
BOX_WIDTH = DEFAULT_BOX_WIDTH  # Backward-compatible constant
WIB_TZ = timezone(timedelta(hours=7))

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "close",
}


# ==============================================================================
# PLATFORM, TERMUX & PRIVILEGE DETECTION
# ==============================================================================
def is_termux():
    """Return True when running inside Termux on Android."""
    if os.environ.get("JORDI_SIMULATE_TERMUX") == "1":
        return True
    prefix = os.environ.get("PREFIX", "")
    return (
        "TERMUX_VERSION" in os.environ
        or "com.termux" in prefix
        or os.path.isdir("/data/data/com.termux")
    )


def get_box_width():
    """Return responsive UI box width (68 on desktop, adapts cleanly on mobile Termux)."""
    env_cols = os.environ.get("JORDI_COLS")
    if env_cols and env_cols.isdigit():
        cols = int(env_cols)
    else:
        cols = shutil.get_terminal_size((DEFAULT_BOX_WIDTH, 24)).columns
    if cols >= DEFAULT_BOX_WIDTH:
        return DEFAULT_BOX_WIDTH
    return max(38, cols - 1)


def get_downloads_dir():
    """Return the best default Downloads directory for Windows, Termux, or Linux."""
    if is_termux():
        candidates = [
            os.path.expanduser("~/storage/downloads"),
            "/sdcard/Download",
            "/storage/emulated/0/Download",
        ]
        for path in candidates:
            if os.path.isdir(path) and os.access(path, os.R_OK):
                return path
        fallback = os.path.expanduser("~/downloads")
        os.makedirs(fallback, exist_ok=True)
        return fallback
    return os.path.join(os.path.expanduser("~"), "Downloads")


def get_default_scan_dir():
    """Return the best default directory for storage scanning."""
    if is_termux():
        for path in (os.path.expanduser("~/storage/shared"), "/sdcard"):
            if os.path.isdir(path) and os.access(path, os.R_OK):
                return path
    return os.path.expanduser("~")


def is_admin():
    """Return True if the current process is running with Administrator / root privileges."""
    if os.name != "nt":
        return hasattr(os, "geteuid") and os.geteuid() == 0
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def ensure_admin(script_path=None):
    """
    Request Windows UAC elevation (Run as Administrator) by default on Windows.
    Skipped automatically on Android Termux / Linux (where UAC does not apply).
    Pass `--no-admin` (or set JORDI_NO_ADMIN=1) to bypass elevation on Windows.
    """
    if os.name != "nt":
        return is_admin()
    if "--no-admin" in sys.argv or os.environ.get("JORDI_NO_ADMIN") == "1":
        return is_admin()
    if is_admin():
        return True
    if "--elevated" in sys.argv:
        return False

    forward_args = [a for a in sys.argv[1:] if a != "--elevated"]
    if is_frozen():
        work_dir = os.path.dirname(os.path.abspath(sys.executable))
        params = subprocess.list2cmdline([*forward_args, "--elevated"])
    else:
        target_script = os.path.abspath(script_path or sys.argv[0])
        work_dir = os.path.dirname(target_script)
        params = subprocess.list2cmdline([target_script, *forward_args, "--elevated"])

    print(
        f"{CYAN}{BOLD}[*]{RESET} {WHITE}Requesting Administrator privileges via Windows UAC...{RESET}"
    )
    try:
        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, work_dir, 1
        )
    except Exception as exc:
        print(
            f"{YELLOW}[!]{RESET} {WHITE}Unable to trigger UAC prompt ({exc}). "
            f"Running in Standard User mode...{RESET}"
        )
        time.sleep(1.2)
        return False

    if ret > 32:
        sys.exit(0)

    print(
        f"{YELLOW}[!]{RESET} {WHITE}Administrator request declined. "
        f"Continuing in Standard User mode...{RESET}"
    )
    time.sleep(1.2)
    return False


def trigger_alert(title="JORDI Toolbox Alert", message=""):
    """Trigger terminal bell plus optional Android vibration/notification in Termux."""
    sys.stdout.write("\a")
    sys.stdout.flush()
    if is_termux():
        if shutil.which("termux-vibrate"):
            try:
                subprocess.run(
                    ["termux-vibrate", "-d", "400"],
                    capture_output=True,
                    timeout=3,
                )
            except Exception:
                pass
        if message and shutil.which("termux-notification"):
            try:
                subprocess.run(
                    ["termux-notification", "--title", title, "--content", message],
                    capture_output=True,
                    timeout=3,
                )
            except Exception:
                pass


# ==============================================================================
# CORE SCREEN & FORMATTING UTILITIES
# ==============================================================================
def clear_screen():
    """Clear the terminal screen across Windows, Termux, and Linux."""
    if os.name == "nt":
        os.system("cls")
    else:
        # ANSI clear works cleanly even if 'clear' binary is absent in minimal shells
        if shutil.which("clear"):
            os.system("clear")
        else:
            sys.stdout.write("\033[2J\033[H")
            sys.stdout.flush()


def get_wib_timestamp():
    """Return the current timestamp in YYYY-MM-DD HH:MM:SS WIB format."""
    return datetime.now(WIB_TZ).strftime("%Y-%m-%d %H:%M:%S WIB")


def format_bytes(num_bytes):
    """Convert raw bytes into a human-readable string (B, KB, MB, GB, TB)."""
    size = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def format_duration(seconds):
    """Format seconds into a clean Xd Xh Xm Xs string."""
    total = int(max(0, seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    if minutes or hours or days:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


def get_ffmpeg_path():
    """Locate ffmpeg executable from system PATH (including Termux) or imageio-ffmpeg."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def copy_to_clipboard(text):
    """Copy text to system clipboard across Windows, Termux, Linux, and macOS."""
    payload = str(text)
    if os.name == "nt":
        try:
            proc = subprocess.run(
                ["clip"],
                input=payload.encode("utf-16-le"),
                capture_output=True,
                timeout=3,
                creationflags=NO_WINDOW_FLAGS,
            )
            return proc.returncode == 0
        except Exception:
            return False

    commands = []
    if is_termux() and shutil.which("termux-clipboard-set"):
        commands.append(["termux-clipboard-set"])
    if shutil.which("pbcopy"):
        commands.append(["pbcopy"])
    if shutil.which("wl-copy"):
        commands.append(["wl-copy"])
    if shutil.which("xclip"):
        commands.append(["xclip", "-selection", "clipboard"])
    if shutil.which("xsel"):
        commands.append(["xsel", "--clipboard", "--input"])

    for cmd in commands:
        try:
            proc = subprocess.run(
                cmd,
                input=payload.encode("utf-8"),
                capture_output=True,
                timeout=3,
            )
            if proc.returncode == 0:
                return True
        except Exception:
            continue
    return False


def _get_privilege_badge():
    """Return colored platform/privilege status badge."""
    if os.name == "nt":
        return (
            f"{GREEN}{BOLD}ADMINISTRATOR{RESET}"
            if is_admin()
            else f"{YELLOW}{BOLD}STANDARD USER{RESET}"
        )
    if is_termux():
        return (
            f"{GREEN}{BOLD}TERMUX (ROOT){RESET}"
            if is_admin()
            else f"{CYAN}{BOLD}TERMUX (ANDROID){RESET}"
        )
    return (
        f"{GREEN}{BOLD}ROOT (LINUX){RESET}"
        if is_admin()
        else f"{CYAN}{BOLD}STANDARD USER (LINUX){RESET}"
    )


# ==============================================================================
# BANNER ART (DENSE NEOFETCH-STYLE CYBER PANDA) & THEMES
# ==============================================================================
BANNER_THEMES = (
    ("cyber", "Cyber Panda (White / Cyan / Red)"),
    ("rainbow", "Rainbow Lolcat (256-Color Gradient)"),
    ("blood", "Crimson Neon (Red / White Split)"),
    ("matrix", "Matrix Fastfetch (Neon Green)"),
)

_RAINBOW_256 = (
    196, 202, 208, 214, 220, 226, 154, 82, 46, 48,
    50, 51, 45, 39, 33, 27, 57, 93, 129, 165, 201, 199,
)

# 30x13 symmetric dense shaded Cyber Panda (Neofetch / jp2a style)
_PANDA_CHARS = (
    "  .sdmdy-            -ydmds.  ",
    " :MMMMMMMh          hMMMMMMM: ",
    " yMMMMMMM-+shddddhs+-MMMMMMMy ",
    " .NMMM:hNMMMMMMMMMMMMNh:MMMN. ",
    "   .dmMm   hMMMMMMh   mMmd.   ",
    "   :MN       MMMM       NM:   ",
    "   NM   NMM  dMMd  MMN   MN   ",
    "  -MM    No  MMMM  oN    MM-  ",
    " -NMMh      NsyysN      hMMN- ",
    " yMMMMNdhdNMM+dd+MMNdhdNMMMMy ",
    " .mMMMMMMMMNNMMMMNNMMMMMMMMm. ",
    "   :yNMMMMMMN    NMMMMMMNy:   ",
    "      .:oyhdmmNNmmdhyo:.      ",
)

# Semantic zone map matching _PANDA_CHARS: C=Cyan Ear, W=White Fur, R=Red Eye/Nose
_PANDA_ZONES = (
    "  CCCCCCC            CCCCCCC  ",
    " CCCCCCCCC          CCCCCCCCC ",
    " CCCCCCCCCWWWWWWWWWWCCCCCCCCC ",
    " CCCCCCCWWWWWWWWWWWWWWCCCCCCC ",
    "   WWWWW   WWWWWWWW   WWWWW   ",
    "   WWW       WWWW       WWW   ",
    "   WW   RRR  WWWW  RRR   WW   ",
    "  WWW    RR  WWWW  RR    WWW  ",
    " WWWWW      WRRRRW      WWWWW ",
    " WWWWWWWWWWWWRRRRWWWWWWWWWWWW ",
    " WWWWWWWWWWWWWWWWWWWWWWWWWWWW ",
    "   WWWWWWWWWW    WWWWWWWWWW   ",
    "      WWWWWWWWWWWWWWWWWW      ",
)

# 32x5 bold solid block J O R D I logo with exact uniform 2-space letter spacing
_JORDI_LOGO_UNICODE = (
    " ████  ▄███▄  ████▄  ████▄  ████",
    "   ██  ██ ██  ██ ██  ██ ██   ██ ",
    "   ██  ██ ██  ████▀  ██ ██   ██ ",
    "██ ██  ██ ██  ██▀█▄  ██ ██   ██ ",
    "▀███▀  ▀███▀  ██ ██  ████▀  ████",
)

# 32x5 pure-ASCII fallback for legacy non-UTF-8 terminals
_JORDI_LOGO_ASCII = (
    " ####   ###   ####   ####   ####",
    "   ##  ## ##  ## ##  ## ##   ## ",
    "   ##  ## ##  ####   ## ##   ## ",
    "## ##  ## ##  ## ##  ## ##   ## ",
    " ###    ###   ## ##  ####   ####",
)


def _get_jordi_logo():
    """Return crisp Unicode solid block logo on UTF-8 terminals, else pure-ASCII fallback."""
    enc = (getattr(sys.stdout, "encoding", "") or "").lower()
    return _JORDI_LOGO_UNICODE if "utf" in enc else _JORDI_LOGO_ASCII

_THEME_CONFIG_FILE = os.path.join(
    get_app_dir(),
    "backups",
    "banner_theme.json",
)
_ACTIVE_THEME = None


def get_banner_theme():
    """Return active banner theme key ('cyber', 'rainbow', 'blood', or 'matrix')."""
    global _ACTIVE_THEME
    if _ACTIVE_THEME is not None:
        return _ACTIVE_THEME
    valid = {k for k, _ in BANNER_THEMES}
    env_theme = os.environ.get("JORDI_THEME", "").strip().lower()
    if env_theme in valid:
        _ACTIVE_THEME = env_theme
        return _ACTIVE_THEME
    try:
        if os.path.isfile(_THEME_CONFIG_FILE):
            with open(_THEME_CONFIG_FILE, "r", encoding="utf-8") as fh:
                saved = str(json.load(fh).get("theme", "")).strip().lower()
            if saved in valid:
                _ACTIVE_THEME = saved
                return _ACTIVE_THEME
    except Exception:
        pass
    _ACTIVE_THEME = "cyber"
    return _ACTIVE_THEME


def set_banner_theme(theme_key):
    """Set and persist the active banner theme."""
    global _ACTIVE_THEME
    valid = {k for k, _ in BANNER_THEMES}
    key = theme_key.strip().lower()
    if key not in valid:
        return False
    _ACTIVE_THEME = key
    try:
        os.makedirs(os.path.dirname(_THEME_CONFIG_FILE), exist_ok=True)
        with open(_THEME_CONFIG_FILE, "w", encoding="utf-8") as fh:
            json.dump({"theme": key}, fh, indent=2)
    except OSError:
        pass
    return True


def _rainbow_ansi(r, c, total_r, total_c):
    """Return 256-color diagonal rainbow ANSI code (lolcat style)."""
    t = (r * 0.65 + c * 0.35) / max(1.0, total_r * 0.65 + total_c * 0.35)
    idx = int(t * (len(_RAINBOW_256) - 1)) % len(_RAINBOW_256)
    return f"\033[1;38;5;{_RAINBOW_256[idx]}m"


def _colorize_panda_lines(theme):
    """Colorize the dense 30x13 Cyber Panda lines according to the chosen theme."""
    total_r = len(_PANDA_CHARS)
    total_c = len(_PANDA_CHARS[0])
    rendered = []

    for r, (chars, zones) in enumerate(zip(_PANDA_CHARS, _PANDA_ZONES)):
        parts = []
        last_code = None
        for c, (ch, z) in enumerate(zip(chars, zones)):
            if ch == " ":
                if last_code is not None:
                    parts.append(RESET)
                    last_code = None
                parts.append(" ")
                continue

            if theme == "rainbow":
                code = _rainbow_ansi(r, c, total_r, total_c)
            elif theme == "blood":
                if z == "R" or r < 5:
                    code = f"{RED}{BOLD}"
                else:
                    code = f"{WHITE}{BOLD}"
            elif theme == "matrix":
                code = f"{WHITE}{BOLD}" if z == "R" else f"{GREEN}{BOLD}"
            else:  # cyber (default)
                if z == "C":
                    code = f"{CYAN}{BOLD}"
                elif z == "R":
                    code = f"{RED}{BOLD}"
                else:
                    code = f"{WHITE}{BOLD}"

            if code != last_code:
                parts.append(code)
                last_code = code
            parts.append(ch)
        if last_code is not None:
            parts.append(RESET)
        rendered.append("".join(parts))

    return rendered


def _colorize_logo_lines(theme):
    """Colorize the 32x5 solid JORDI block logo lines for the active theme."""
    logo = _get_jordi_logo()
    total_r = len(logo)
    total_c = len(logo[0])
    out = []
    for r, line in enumerate(logo):
        if theme == "rainbow":
            buf = []
            for c, ch in enumerate(line):
                if ch == " ":
                    buf.append(" ")
                else:
                    buf.append(f"{_rainbow_ansi(r, c, total_r, total_c)}{ch}")
            buf.append(RESET)
            out.append("".join(buf))
        elif theme == "matrix":
            out.append(f"{GREEN}{BOLD}{line}{RESET}")
        elif theme == "blood":
            col = f"{RED}{BOLD}" if r < 3 else f"{WHITE}{BOLD}"
            out.append(f"{col}{line}{RESET}")
        else:
            out.append(f"{RED}{BOLD}{line}{RESET}")
    return out


def _get_swatch_bar():
    """Return fastfetch-style ANSI color swatch bar (18 visible chars)."""
    blocks = (
        "\033[101m   ",  # Red
        "\033[106m   ",  # Cyan
        "\033[102m   ",  # Green
        "\033[103m   ",  # Yellow
        "\033[105m   ",  # Magenta
        "\033[107m   ",  # White
    )
    return "".join(blocks) + RESET


def display_banner(module_name="ALL-IN-ONE DIAGNOSTIC & UTILITY TOOLBOX"):
    """Display the Dense Neofetch-Style Cyber Panda + JORDI banner (Desktop & Termux)."""
    width = get_box_width()
    border = "=" * width
    divider = "-" * width
    theme = get_banner_theme()
    theme_label = dict(BANNER_THEMES).get(theme, "Cyber Panda").split("(")[0].strip()

    accent = GREEN if theme == "matrix" else (RED if theme == "blood" else CYAN)
    panda_lines = _colorize_panda_lines(theme)
    logo_lines = _colorize_logo_lines(theme)

    print(f"{accent}{BOLD}{border}{RESET}")
    if width >= 66:
        # Desktop / landscape Termux: fastfetch-style Panda (left) + JORDI & Info (right)
        right_max = max(32, width - 34)
        mod_fit = truncate_text(module_name, max(12, right_max - 10))
        op_fit = truncate_text(OPERATOR_NAME, max(12, right_max - 10))
        hdr_fit = truncate_text("JORDI DIAGNOSTIC TOOLBOX", right_max)
        sub_div = "-" * min(32, right_max)

        right_panel = [
            logo_lines[0],
            logo_lines[1],
            logo_lines[2],
            logo_lines[3],
            logo_lines[4],
            "",
            f"{accent}{BOLD}{hdr_fit}{RESET}",
            f"{accent}{sub_div}{RESET}",
            f"{accent}{BOLD}Creator :{RESET} {WHITE}{BOLD}{op_fit}{RESET}",
            f"{accent}{BOLD}Module  :{RESET} {WHITE}{mod_fit}{RESET}",
            f"{accent}{BOLD}Access  :{RESET} {_get_privilege_badge()}",
            f"{accent}{BOLD}Theme   :{RESET} {WHITE}{theme_label}{RESET}",
            _get_swatch_bar(),
        ]
        for p_line, r_line in zip(panda_lines, right_panel):
            if r_line:
                print(f" {p_line}   {r_line}")
            else:
                print(f" {p_line}")
    else:
        # Portrait mobile Termux: centered dense Panda + JORDI + metadata below
        p_pad = " " * max(0, (width - 30) // 2)
        for p_line in panda_lines:
            print(f"{p_pad}{p_line}")
        print()
        if width >= 34:
            l_pad = " " * max(0, (width - 32) // 2)
            for l_line in logo_lines:
                print(f"{l_pad}{l_line}")
        else:
            print(f"{RED}{BOLD}{'J O R D I'.center(width)}{RESET}")
        print(f"{accent}{divider}{RESET}")
        max_val = max(14, width - 16)
        mod_fit = truncate_text(module_name, max_val)
        print(
            f"  {RED}{BOLD}>>{RESET} {accent}{BOLD}Creator :{RESET} "
            f"{WHITE}{BOLD}{truncate_text(OPERATOR_NAME, max_val)}{RESET}"
        )
        print(
            f"  {RED}{BOLD}>>{RESET} {accent}{BOLD}Module  :{RESET} "
            f"{WHITE}{mod_fit}{RESET}"
        )
        print(
            f"  {RED}{BOLD}>>{RESET} {accent}{BOLD}Access  :{RESET} "
            f"{_get_privilege_badge()}"
        )

    print(f"{accent}{BOLD}{border}{RESET}\n")


def choose_banner_theme():
    """Interactive Banner Theme Switcher with live preview."""
    try:
        while True:
            clear_screen()
            display_banner("BANNER THEME & STYLE CUSTOMIZER")
            current = get_banner_theme()
            print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Choose your Dense Cyber Panda banner style:{RESET}\n")
            for idx, (key, label) in enumerate(BANNER_THEMES, 1):
                active = f" {GREEN}{BOLD}<-- ACTIVE{RESET}" if key == current else ""
                print(f"  {RED}{BOLD}[{idx}]{RESET} {WHITE}{label}{RESET}{active}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            ch = prompt_input("Select theme [0-4]").strip().lower()
            if ch in ("0", "back", "menu", "exit"):
                return
            if ch.isdigit() and 1 <= int(ch) <= len(BANNER_THEMES):
                set_banner_theme(BANNER_THEMES[int(ch) - 1][0])
            elif ch in {k for k, _ in BANNER_THEMES}:
                set_banner_theme(ch)
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.7)
    except (KeyboardInterrupt, EOFError):
        print()


def wrap_text(text, max_width):
    """Wrap long text cleanly to stay inside the terminal box boundaries."""
    clean = " ".join(str(text).split())
    if not clean:
        return ["-"]
    max_width = max(8, max_width)

    lines = []
    current = ""

    for word in clean.split(" "):
        while len(word) > max_width:
            if current:
                lines.append(current)
                current = ""
            lines.append(word[:max_width])
            word = word[max_width:]

        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_width:
            current += " " + word
        else:
            lines.append(current)
            current = word

    if current:
        lines.append(current)

    return lines


def truncate_text(text, max_width):
    """Truncate text neatly with ellipsis if it exceeds max_width."""
    clean = " ".join(str(text).split())
    if len(clean) <= max_width:
        return clean
    if max_width <= 3:
        return clean[:max(0, max_width)]
    return clean[: max_width - 3] + "..."


def render_card(title, rows, border_color=CYAN, title_color=None, footer=None):
    """Render a cybersecurity-styled diagnostic output card (responsive width)."""
    if title_color is None:
        title_color = border_color
    if footer is None:
        footer = f"Created by {OPERATOR_NAME}"

    width = get_box_width()
    inner_width = width - 4
    label_width = 13 if width >= 56 else 10
    value_width = max(12, inner_width - (label_width + 3))

    top_bottom = "+" + ("=" * (width - 2)) + "+"
    mid_divider = "+" + ("-" * (width - 2)) + "+"

    print(f"\n{border_color}{BOLD}{top_bottom}{RESET}")
    print(
        f"{border_color}{BOLD}|{RESET} "
        f"{title_color}{BOLD}{truncate_text(title, inner_width).center(inner_width)}{RESET} "
        f"{border_color}{BOLD}|{RESET}"
    )
    print(f"{border_color}{BOLD}{top_bottom}{RESET}")

    for label, value, val_color in rows:
        lbl = truncate_text(label, label_width)
        wrapped_lines = wrap_text(value, value_width)
        for idx, line in enumerate(wrapped_lines):
            if idx == 0:
                prefix = f"{CYAN}{BOLD}{lbl:<{label_width}} :{RESET} "
            else:
                prefix = " " * (label_width + 3)
            padded_val = f"{line:<{value_width}}"
            print(
                f"{border_color}{BOLD}|{RESET} "
                f"{prefix}{val_color}{padded_val}{RESET} "
                f"{border_color}{BOLD}|{RESET}"
            )

    print(f"{border_color}{mid_divider}{RESET}")
    print(
        f"{border_color}{BOLD}|{RESET} "
        f"{WHITE}{BOLD}{truncate_text(footer, inner_width).center(inner_width)}{RESET} "
        f"{border_color}{BOLD}|{RESET}"
    )
    print(f"{border_color}{BOLD}{top_bottom}{RESET}\n")


def render_table(title, headers, rows, col_widths, border_color=CYAN, footer=None):
    """Render an aligned ASCII table that scales gracefully to terminal width."""
    width = get_box_width()
    inner_width = width - 4
    sep_total = 3 * (len(col_widths) - 1)
    avail = max(12, inner_width - sep_total)

    # Proportionally scale column widths if terminal is narrower than requested
    req_sum = sum(col_widths)
    if req_sum > avail:
        scaled = [max(3, int(w * avail / req_sum)) for w in col_widths]
        diff = avail - sum(scaled)
        scaled[-1] = max(3, scaled[-1] + diff)
        widths = scaled
    else:
        widths = list(col_widths)

    top_bottom = "+" + ("=" * (width - 2)) + "+"
    mid_divider = "+" + ("-" * (width - 2)) + "+"

    print(f"\n{border_color}{BOLD}{top_bottom}{RESET}")
    print(
        f"{border_color}{BOLD}|{RESET} "
        f"{WHITE}{BOLD}{truncate_text(title, inner_width).center(inner_width)}{RESET} "
        f"{border_color}{BOLD}|{RESET}"
    )
    print(f"{border_color}{BOLD}{top_bottom}{RESET}")

    header_cells = [truncate_text(h, w).ljust(w) for h, w in zip(headers, widths)]
    header_line = " | ".join(header_cells).ljust(inner_width)[:inner_width]
    print(
        f"{border_color}{BOLD}|{RESET} "
        f"{CYAN}{BOLD}{header_line}{RESET} "
        f"{border_color}{BOLD}|{RESET}"
    )
    print(f"{border_color}{mid_divider}{RESET}")

    if not rows:
        empty_msg = "No items to display.".center(inner_width)
        print(
            f"{border_color}{BOLD}|{RESET} "
            f"{YELLOW}{empty_msg}{RESET} "
            f"{border_color}{BOLD}|{RESET}"
        )
    else:
        for row in rows:
            if isinstance(row, tuple) and len(row) == 2 and isinstance(row[0], (list, tuple)):
                cells, row_color = row
            else:
                cells, row_color = row, WHITE

            formatted_cells = [truncate_text(val, w).ljust(w) for val, w in zip(cells, widths)]
            row_line = " | ".join(formatted_cells).ljust(inner_width)[:inner_width]
            print(
                f"{border_color}{BOLD}|{RESET} "
                f"{row_color}{row_line}{RESET} "
                f"{border_color}{BOLD}|{RESET}"
            )

    if footer:
        print(f"{border_color}{mid_divider}{RESET}")
        print(
            f"{border_color}{BOLD}|{RESET} "
            f"{WHITE}{BOLD}{truncate_text(footer, inner_width).center(inner_width)}{RESET} "
            f"{border_color}{BOLD}|{RESET}"
        )

    print(f"{border_color}{BOLD}{top_bottom}{RESET}\n")


def render_bar(percent, width=20):
    """Build a color-coded ASCII progress/usage gauge bar."""
    clamped = max(0.0, min(100.0, float(percent)))
    filled = int(round((clamped / 100.0) * width))
    bar = "#" * filled + "." * (width - filled)
    if clamped < 60.0:
        color = GREEN
    elif clamped < 85.0:
        color = YELLOW
    else:
        color = RED
    return f"{color}[{bar}]{RESET} {WHITE}{BOLD}{clamped:5.1f}%{RESET}"


def scanning_animation(message, duration=0.6):
    """Display an inline loading/scanning progress animation on a single line."""
    width = get_box_width()
    frames = ["[|]", "[/]", "[-]", "[\\]"]
    bar_width = 18 if width >= 62 else 10
    msg_width = 28 if width >= 62 else max(14, width - bar_width - 14)
    msg_fit = truncate_text(message, msg_width)
    steps = 12
    delay = duration / steps

    for step in range(steps + 1):
        frame = frames[step % len(frames)]
        filled = int((step / steps) * bar_width)
        bar = "#" * filled + "." * (bar_width - filled)
        percent = int((step / steps) * 100)
        sys.stdout.write(
            f"\r{RED}{BOLD}{frame}{RESET} {WHITE}{msg_fit:<{msg_width}}{RESET} "
            f"{CYAN}[{bar}]{RESET} {WHITE}{BOLD}{percent:3d}%{RESET}"
        )
        sys.stdout.flush()
        if step < steps:
            time.sleep(delay)

    sys.stdout.write("\r" + (" " * min(74, width)) + "\r")
    sys.stdout.flush()


def prompt_input(label):
    """Prompt user with Neon Tech styling."""
    return input(f"{RED}{BOLD}[>]{RESET} {WHITE}{BOLD}{label}{RESET} {CYAN}{BOLD}:{RESET} ").strip()


def prompt_yes_no(question, default=None):
    """Ask a clean yes/no question."""
    hint = f"({CYAN}y{WHITE}/{RED}n{WHITE})"
    while True:
        answer = input(f"{CYAN}{BOLD}[?]{RESET} {WHITE}{question} {hint}: {RESET}").strip().lower()
        if not answer and default is not None:
            return default
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print(f"{YELLOW}[!] Please type 'y' or 'n'.{RESET}")


def pause_and_return(message="Press [Enter] to continue..."):
    """Pause screen before returning to menu."""
    try:
        input(f"{CYAN}{BOLD}[*]{RESET} {WHITE}{message}{RESET}")
    except (KeyboardInterrupt, EOFError):
        print()


def display_goodbye():
    """Display the closing message credited to Jordi Si Kasep Soleh."""
    width = get_box_width()
    border = "=" * width
    msg = truncate_text("Diagnostic session terminated. See you next time!", width - 7)
    print(f"\n{CYAN}{BOLD}{border}{RESET}")
    print(f"  {RED}{BOLD}[x]{RESET} {WHITE}{BOLD}{msg}{RESET}")
    print(f"  {RED}{BOLD}>>{RESET} {CYAN}{BOLD}Created By :{RESET} {WHITE}{BOLD}{OPERATOR_NAME}{RESET}")
    print(f"{CYAN}{BOLD}{border}{RESET}\n")
