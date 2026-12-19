#!/usr/bin/env python3
"""
[4] Auto Folder Organizer & Cleaner Module
Created By: Jordi Si Kasep Soleh

Safely categorizes cluttered directories (such as Downloads) into organized
subfolders (Images, Documents, Installers, Videos, Audio, Code) with a dry-run
preview and collision-safe file renaming.
"""

import os
import shutil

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
    get_wib_timestamp,
    is_termux,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    render_table,
    scanning_animation,
)

CATEGORY_MAP = {
    "Images": {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
        ".svg", ".ico", ".tiff", ".tif", ".heic", ".raw",
    },
    "Documents": {
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt",
        ".pptx", ".txt", ".csv", ".md", ".rtf", ".odt", ".epub",
    },
    "Installers": {
        ".exe", ".msi", ".zip", ".rar", ".7z", ".tar",
        ".gz", ".bz2", ".xz", ".iso", ".cab", ".msix", ".apk",
    },
    "Videos": {
        ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v",
    },
    "Audio": {
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma",
    },
    "Code": {
        ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css",
        ".json", ".xml", ".yaml", ".yml", ".sql", ".bat", ".ps1", ".sh",
    },
}

SKIP_EXTENSIONS = {".crdownload", ".part", ".tmp", ".opdownload", ".download"}
SKIP_FILENAMES = {"desktop.ini", "thumbs.db", ".ds_store"}


def _detect_category(filename, include_others=False):
    """Map a filename to its destination category folder."""
    lower = filename.lower()
    if lower in SKIP_FILENAMES:
        return None
    _, ext = os.path.splitext(lower)
    if ext in SKIP_EXTENSIONS:
        return None
    for category, extensions in CATEGORY_MAP.items():
        if ext in extensions:
            return category
    return "Others" if include_others and ext else None


def _unique_destination(dest_dir, filename):
    """Return a non-colliding file path inside dest_dir."""
    candidate = os.path.join(dest_dir, filename)
    if not os.path.exists(candidate):
        return candidate

    stem, ext = os.path.splitext(filename)
    counter = 1
    while True:
        candidate = os.path.join(dest_dir, f"{stem} ({counter}){ext}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1


def _plan_organization(target_dir, include_others):
    """Inspect top-level files and return planned moves grouped by category."""
    plan = []
    summary = {}

    with os.scandir(target_dir) as entries:
        for entry in entries:
            if not entry.is_file(follow_symlinks=False):
                continue
            category = _detect_category(entry.name, include_others=include_others)
            if not category:
                continue
            try:
                size = entry.stat(follow_symlinks=False).st_size
            except OSError:
                size = 0
            plan.append((entry.path, entry.name, category, size))
            count, total_bytes = summary.get(category, (0, 0))
            summary[category] = (count + 1, total_bytes + size)

    return plan, summary


def _find_empty_folders(target_dir):
    """Find empty immediate subdirectories inside target_dir."""
    empty_dirs = []
    with os.scandir(target_dir) as entries:
        for entry in entries:
            if entry.is_dir(follow_symlinks=False):
                try:
                    if not any(os.scandir(entry.path)):
                        empty_dirs.append(entry.path)
                except OSError:
                    continue
    return empty_dirs


def run():
    """Interactive workflow for the Auto Folder Organizer & Cleaner module."""
    footer = f"Organized by {OPERATOR_NAME}"
    default_downloads = get_downloads_dir()

    try:
        while True:
            clear_screen()
            display_banner("AUTO FOLDER ORGANIZER & CLEANER")
            print(
                f"{CYAN}{BOLD}[*]{RESET} {WHITE}Default Folder :{RESET} "
                f"{CYAN}{default_downloads}{RESET}"
            )
            if is_termux() and "/sdcard" not in default_downloads and "storage" not in default_downloads:
                print(
                    f"{YELLOW}[!]{RESET} {WHITE}Tip: Run {CYAN}termux-setup-storage{WHITE} "
                    f"(or Menu [D] -> [S]) to access Android Downloads.{RESET}"
                )
            print(
                f"{CYAN}{BOLD}[*]{RESET} {WHITE}Press {GREEN}[Enter]{WHITE} for Downloads, "
                f"paste a folder path, or type {RED}0{WHITE} to go back.{RESET}\n"
            )

            raw_path = prompt_input("Target folder path")
            if raw_path.lower() in ("0", "back", "menu", "exit"):
                return

            target_dir = raw_path.strip('"').strip("'") if raw_path else default_downloads
            target_dir = os.path.abspath(os.path.expanduser(target_dir))

            if not os.path.isdir(target_dir):
                rows = [
                    ("Target Path", target_dir, WHITE),
                    ("Status", "FOLDER NOT FOUND", f"{RED}{BOLD}"),
                    ("Description", "The specified directory does not exist.", YELLOW),
                ]
                render_card("[ ORGANIZER ERROR ]", rows, RED, footer=footer)
                pause_and_return()
                continue

            include_others = prompt_yes_no("Also move unrecognized file types into 'Others'?", default=False)

            scanning_animation("Analyzing folder contents...")
            plan, summary = _plan_organization(target_dir, include_others=include_others)

            if not plan:
                rows = [
                    ("Target Folder", target_dir, WHITE),
                    ("Status", "ALREADY CLEAN", f"{GREEN}{BOLD}"),
                    ("Description", "No unorganized files matched for moving.", WHITE),
                    ("Checked At", get_wib_timestamp(), CYAN),
                ]
                render_card("[ FOLDER ORGANIZER :: CLEAN ]", rows, GREEN, footer=footer)
            else:
                table_rows = []
                total_files = 0
                total_size = 0
                for cat in sorted(summary.keys()):
                    cnt, sz = summary[cat]
                    total_files += cnt
                    total_size += sz
                    table_rows.append(([cat, str(cnt), format_bytes(sz)], WHITE))
                table_rows.append((["TOTAL", str(total_files), format_bytes(total_size)], f"{GREEN}{BOLD}"))

                render_table(
                    "[ DRY-RUN PREVIEW :: FILES TO ORGANIZE ]",
                    ["Category Folder", "Files", "Total Size"],
                    table_rows,
                    [28, 12, 18],
                    border_color=CYAN,
                    footer=f"Target: {target_dir}",
                )

                if prompt_yes_no(f"Move {total_files} file(s) into categorized folders?"):
                    moved = 0
                    failed = 0
                    for src_path, name, category, _ in plan:
                        dest_dir = os.path.join(target_dir, category)
                        try:
                            os.makedirs(dest_dir, exist_ok=True)
                            dest_path = _unique_destination(dest_dir, name)
                            shutil.move(src_path, dest_path)
                            moved += 1
                        except OSError:
                            failed += 1

                    status = "COMPLETED SUCCESSFULLY" if failed == 0 else "COMPLETED WITH WARNINGS"
                    color = GREEN if failed == 0 else YELLOW
                    rows = [
                        ("Target Folder", target_dir, WHITE),
                        ("Status", status, f"{color}{BOLD}"),
                        ("Files Moved", f"{moved} file(s)", f"{GREEN}{BOLD}"),
                        ("Skipped/Err", f"{failed} file(s)", RED if failed else WHITE),
                        ("Total Volume", format_bytes(total_size), CYAN),
                        ("Finished At", get_wib_timestamp(), CYAN),
                    ]
                    render_card("[ ORGANIZER RESULT ]", rows, color, footer=footer)
                else:
                    print(f"{YELLOW}[!] Operation cancelled. No files were moved.{RESET}\n")

            # Optional empty folder cleanup
            empty_dirs = _find_empty_folders(target_dir)
            if empty_dirs:
                print(
                    f"{CYAN}{BOLD}[*]{RESET} {WHITE}Detected {YELLOW}{len(empty_dirs)}{WHITE} "
                    f"empty subfolder(s) inside target directory.{RESET}"
                )
                if prompt_yes_no("Remove empty subfolders?"):
                    removed = 0
                    for d in empty_dirs:
                        try:
                            os.rmdir(d)
                            removed += 1
                        except OSError:
                            pass
                    print(f"{GREEN}[+] Removed {removed} empty subfolder(s).{RESET}\n")

            if not prompt_yes_no("Organize another folder?"):
                return
    except (KeyboardInterrupt, EOFError):
        print()
