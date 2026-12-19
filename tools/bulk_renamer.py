#!/usr/bin/env python3
"""
[13] Bulk File Renamer with Mandatory Dry-Run Preview & One-Click Undo
Created By: Jordi Si Kasep Soleh

Supports Prefix/Suffix, Sequential Numbering, Find & Replace (Plain/Regex),
Case/Slug Cleanup, and Modified Date Prepending with two-phase safe execution.
"""

from datetime import datetime
import json
import os
import re
import secrets
import time

from tools.ui import (
    BOLD,
    CYAN,
    GREEN,
    OPERATOR_NAME,
    RED,
    RESET,
    WHITE,
    WIB_TZ,
    YELLOW,
    clear_screen,
    display_banner,
    get_app_dir,
    get_wib_timestamp,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    render_table,
)

PROJECT_ROOT = get_app_dir()
BACKUP_DIR = os.path.join(PROJECT_ROOT, "backups")
UNDO_FILE = os.path.join(BACKUP_DIR, "last_rename_undo.json")

INVALID_FS_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _clean_path(raw):
    return raw.strip().strip('"').strip("'")


def _natural_sort_key(text):
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", text)]


def _sanitize_name(name):
    cleaned = INVALID_FS_CHARS.sub("_", name).strip().rstrip(".")
    return cleaned or "unnamed"


def list_target_files(folder, ext_filter=None):
    """Return naturally sorted regular filenames inside `folder` matching optional extensions."""
    allowed = None
    if ext_filter:
        allowed = {
            (e.strip().lower() if e.strip().startswith(".") else "." + e.strip().lower())
            for e in ext_filter.split(",")
            if e.strip() and e.strip() != "*"
        }
        if not allowed:
            allowed = None

    files = []
    for name in os.listdir(folder):
        full = os.path.join(folder, name)
        if not os.path.isfile(full):
            continue
        if allowed is not None and os.path.splitext(name)[1].lower() not in allowed:
            continue
        files.append(name)

    files.sort(key=_natural_sort_key)
    return files


def build_rename_plan(folder, files, mode, params):
    """
    Build list of (old_name, new_name) pairs plus list of collision errors.
    mode: 'affix' | 'sequence' | 'replace' | 'case' | 'date'
    """
    plan = []

    for idx, fname in enumerate(files):
        stem, ext = os.path.splitext(fname)
        new_stem, new_ext = stem, ext

        if mode == "affix":
            prefix = params.get("prefix", "")
            suffix = params.get("suffix", "")
            new_stem = f"{prefix}{stem}{suffix}"

        elif mode == "sequence":
            base = params.get("base", "File_")
            start = int(params.get("start", 1))
            pad = int(params.get("pad", 3))
            num = str(start + idx).zfill(pad)
            new_stem = f"{base}{num}"

        elif mode == "replace":
            find_s = params.get("find", "")
            repl_s = params.get("replace", "")
            use_regex = bool(params.get("regex", False))
            ignore_case = bool(params.get("ignore_case", True))
            flags = re.IGNORECASE if ignore_case else 0
            if find_s:
                if use_regex:
                    new_stem = re.sub(find_s, repl_s, stem, flags=flags)
                else:
                    new_stem = re.sub(re.escape(find_s), lambda _: repl_s, stem, flags=flags)

        elif mode == "case":
            style = params.get("style", "snake")
            if style == "lower":
                new_stem = stem.lower()
                new_ext = ext.lower()
            elif style == "upper":
                new_stem = stem.upper()
                new_ext = ext.upper()
            elif style == "title":
                new_stem = re.sub(r"[_-]+", " ", stem).title()
                new_ext = ext.lower()
            elif style == "snake":
                s = re.sub(r"[\s\-]+", "_", stem.strip())
                s = re.sub(r"[^\w]+", "_", s)
                new_stem = re.sub(r"_+", "_", s).strip("_").lower()
                new_ext = ext.lower()
            elif style == "kebab":
                s = re.sub(r"[\s_]+", "-", stem.strip())
                s = re.sub(r"[^\w\-]+", "-", s)
                new_stem = re.sub(r"-+", "-", s).strip("-").lower()
                new_ext = ext.lower()

        elif mode == "date":
            fmt = params.get("date_fmt", "%Y-%m-%d_")
            full = os.path.join(folder, fname)
            mtime = os.path.getmtime(full)
            date_prefix = datetime.fromtimestamp(mtime, WIB_TZ).strftime(fmt)
            if not stem.startswith(date_prefix):
                new_stem = f"{date_prefix}{stem}"

        new_name = _sanitize_name(new_stem) + new_ext
        if new_name != fname:
            plan.append((fname, new_name))

    # Collision validation (case-insensitive on Windows)
    norm = (lambda s: s.lower()) if os.name == "nt" else (lambda s: s)
    errors = []
    seen_targets = {}
    untouched = {
        norm(n)
        for n in os.listdir(folder)
        if norm(n) not in {norm(old) for old, _ in plan}
    }

    for old, new in plan:
        key = norm(new)
        if key in seen_targets:
            errors.append(f"Duplicate target '{new}' (from '{seen_targets[key]}' and '{old}')")
        else:
            seen_targets[key] = old
        if key in untouched:
            errors.append(f"Target '{new}' already exists in folder (untouched file).")

    return plan, errors


def execute_rename_plan(folder, plan, record_undo=True):
    """
    Safely execute a batch rename using two-phase temporary names so swaps and
    case-only Windows renames succeed cleanly without collisions.
    """
    if not plan:
        return 0

    token = secrets.token_hex(4)
    temp_map = []
    completed = []

    try:
        # Phase 1: Move all sources to unique temp names
        for idx, (old_name, new_name) in enumerate(plan):
            src = os.path.join(folder, old_name)
            tmp_name = f".__jordi_ren_{token}_{idx}.tmp"
            tmp = os.path.join(folder, tmp_name)
            os.rename(src, tmp)
            temp_map.append((old_name, tmp_name, new_name))

        # Phase 2: Move all temps to final destination names
        for old_name, tmp_name, new_name in temp_map:
            tmp = os.path.join(folder, tmp_name)
            dst = os.path.join(folder, new_name)
            os.rename(tmp, dst)
            completed.append([old_name, new_name])
    except Exception:
        # Rollback any remaining temp files to their original names
        for old_name, tmp_name, _ in temp_map:
            tmp = os.path.join(folder, tmp_name)
            orig = os.path.join(folder, old_name)
            if os.path.exists(tmp) and not os.path.exists(orig):
                try:
                    os.rename(tmp, orig)
                except OSError:
                    pass
        raise

    if record_undo and completed:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        payload = {
            "folder": os.path.abspath(folder),
            "timestamp": get_wib_timestamp(),
            "pairs": completed,
        }
        with open(UNDO_FILE, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)

    return len(completed)


def undo_last_rename():
    """Revert the most recently executed batch rename."""
    if not os.path.isfile(UNDO_FILE):
        return False, "No previous batch rename log found."

    try:
        with open(UNDO_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:
        return False, f"Failed to read undo log: {exc}"

    folder = data.get("folder", "")
    pairs = data.get("pairs", [])
    if not os.path.isdir(folder) or not pairs:
        return False, "Target folder missing or undo log is empty."

    reverse_plan = []
    missing = 0
    for old_name, new_name in pairs:
        if os.path.exists(os.path.join(folder, new_name)):
            reverse_plan.append((new_name, old_name))
        else:
            missing += 1

    if not reverse_plan:
        return False, "None of the renamed files were found in the original folder."

    count = execute_rename_plan(folder, reverse_plan, record_undo=False)
    try:
        os.remove(UNDO_FILE)
    except OSError:
        pass
    note = f" ({missing} missing/skipped)" if missing else ""
    return True, f"Reverted {count} file(s) in '{folder}'{note}."


def _run_rename_wizard():
    clear_screen()
    display_banner("BULK FILE RENAMER :: WIZARD")

    folder = _clean_path(prompt_input("Target folder path (0 to cancel)"))
    if not folder or folder == "0":
        return
    if not os.path.isdir(folder):
        print(f"{RED}[!] Folder not found: {folder}{RESET}\n")
        pause_and_return()
        return

    ext_filter = prompt_input("Filter extensions (e.g. .jpg,.png or Enter for ALL)")
    files = list_target_files(folder, ext_filter)
    if not files:
        print(f"{YELLOW}[!] No matching files found in '{folder}'.{RESET}\n")
        pause_and_return()
        return

    print(f"\n{GREEN}{BOLD}[+]{RESET} {WHITE}Matched {len(files)} file(s). Choose rename rule:{RESET}\n")
    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Add Prefix &/or Suffix{RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Sequential Numbering (e.g. Photo_001.jpg){RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Find & Replace (Plain Text or Regex){RESET}")
    print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Case & Clean Format (snake_case / kebab-case / lower / UPPER / Title){RESET}")
    print(f"  {RED}{BOLD}[5]{RESET} {WHITE}Prepend Modified Date (YYYY-MM-DD_filename.ext){RESET}")
    print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Cancel{RESET}\n")

    rule = prompt_input("Select rename rule [1-5]").strip()
    mode = None
    params = {}

    if rule == "1":
        mode = "affix"
        params["prefix"] = prompt_input("Prefix to add (Enter for none)")
        params["suffix"] = prompt_input("Suffix before extension (Enter for none)")
    elif rule == "2":
        mode = "sequence"
        params["base"] = prompt_input("Base name (e.g. IMG_ or Vacation_)") or "File_"
        start_s = prompt_input("Start number [default=1]").strip()
        pad_s = prompt_input("Zero-padding digits [default=3 -> 001]").strip()
        params["start"] = int(start_s) if start_s.isdigit() else 1
        params["pad"] = int(pad_s) if pad_s.isdigit() and 1 <= int(pad_s) <= 8 else 3
    elif rule == "3":
        mode = "replace"
        params["find"] = prompt_input("Text or Regex pattern to find")
        params["replace"] = prompt_input("Replace with (Enter to remove)")
        params["regex"] = prompt_yes_no("Use Regular Expression (Regex)?", default=False)
        params["ignore_case"] = prompt_yes_no("Case-insensitive match?", default=True)
    elif rule == "4":
        mode = "case"
        print(
            f"  {RED}[1]{RESET} snake_case  "
            f"{RED}[2]{RESET} kebab-case  "
            f"{RED}[3]{RESET} lowercase  "
            f"{RED}[4]{RESET} UPPERCASE  "
            f"{RED}[5]{RESET} Title Case"
        )
        sc = prompt_input("Select style [1-5, default=1]").strip() or "1"
        params["style"] = {"1": "snake", "2": "kebab", "3": "lower", "4": "upper", "5": "title"}.get(sc, "snake")
    elif rule == "5":
        mode = "date"
        params["date_fmt"] = "%Y-%m-%d_"
    else:
        return

    try:
        plan, errors = build_rename_plan(folder, files, mode, params)
    except re.error as exc:
        print(f"{RED}[!] Invalid Regex pattern: {exc}{RESET}\n")
        pause_and_return()
        return

    if not plan:
        print(f"{YELLOW}[!] No filenames would change with this rule.{RESET}\n")
        pause_and_return()
        return

    preview_rows = [
        ([str(i + 1), old, "->", new], GREEN)
        for i, (old, new) in enumerate(plan[:25])
    ]
    extra_note = f" (showing first 25 of {len(plan)})" if len(plan) > 25 else ""
    render_table(
        f"[ DRY-RUN RENAME PREVIEW :: {len(plan)} FILE(S){extra_note} ]",
        ["#", "Original Name", "", "New Name"],
        preview_rows,
        [3, 24, 2, 24],
        border_color=RED if errors else CYAN,
        footer=f"Folder: {folder}",
    )

    if errors:
        print(f"{RED}{BOLD}[!] COLLISION DETECTED - Rename blocked for safety:{RESET}")
        for err in errors[:10]:
            print(f"    {YELLOW}- {err}{RESET}")
        print()
        pause_and_return()
        return

    if not prompt_yes_no(f"Apply rename to {len(plan)} file(s)? (Undo will be saved)", default=False):
        print(f"{YELLOW}[*] Cancelled. No files were modified.{RESET}\n")
        pause_and_return()
        return

    try:
        count = execute_rename_plan(folder, plan, record_undo=True)
        render_card(
            "[ BATCH RENAME COMPLETE ]",
            [
                ("Files Renamed", str(count), f"{GREEN}{BOLD}"),
                ("Folder", folder, CYAN),
                ("Undo Ready", "YES (Select [U] in Bulk Renamer menu)", GREEN),
                ("Finished At", get_wib_timestamp(), WHITE),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] Rename failed (safe rollback attempted): {exc}{RESET}\n")
    pause_and_return()


def run():
    """Interactive Bulk File Renamer menu."""
    try:
        while True:
            clear_screen()
            display_banner("BULK FILE RENAMER (DRY-RUN & UNDO)")
            has_undo = os.path.isfile(UNDO_FILE)
            undo_hint = f"{GREEN}Available{RESET}" if has_undo else f"{YELLOW}None{RESET}"

            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Start Bulk Rename Wizard (Prefix / Seq / Regex / Case / Date){RESET}")
            print(f"  {RED}{BOLD}[U]{RESET} {WHITE}Undo Last Batch Rename ({undo_hint}{WHITE}){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select action [1, U, 0]").lower()
            if choice == "1":
                _run_rename_wizard()
            elif choice == "u":
                if not has_undo:
                    print(f"{YELLOW}[!] No batch rename undo history available.{RESET}\n")
                    pause_and_return()
                    continue
                if prompt_yes_no("Revert the last batch rename back to original filenames?", default=False):
                    ok, msg = undo_last_rename()
                    col = GREEN if ok else RED
                    print(f"{col}{BOLD}[{'+' if ok else '!'}]{RESET} {WHITE}{msg}{RESET}\n")
                    pause_and_return()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
