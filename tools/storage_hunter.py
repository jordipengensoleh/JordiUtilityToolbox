#!/usr/bin/env python3
"""
[5] Large File & Duplicate Finder Module (Top 20 + Exact SHA-256 Duplicates)
Created By: Jordi Si Kasep Soleh
"""

import hashlib
import heapq
import os
import sys
import time
from collections import defaultdict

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
    get_default_scan_dir,
    get_wib_timestamp,
    is_termux,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    render_table,
    truncate_text,
)

PARTIAL_HASH_BYTES = 65536  # 64 KB fast pre-filter
HASH_CHUNK_BYTES = 262144   # 256 KB full-hash buffer


def _hash_file(filepath, max_bytes=None):
    """Compute SHA-256 hash of a file (partial if max_bytes is set)."""
    hasher = hashlib.sha256()
    remaining = max_bytes
    with open(filepath, "rb") as fh:
        while True:
            read_size = HASH_CHUNK_BYTES if remaining is None else min(HASH_CHUNK_BYTES, remaining)
            if read_size <= 0:
                break
            chunk = fh.read(read_size)
            if not chunk:
                break
            hasher.update(chunk)
            if remaining is not None:
                remaining -= len(chunk)
    return hasher.hexdigest()


def _scan_directory(root_dir, track_folders=True, track_duplicates=True):
    """Walk root_dir safely, collecting Top 20 files, folder totals, and size buckets."""
    top_files = []  # min-heap of (size, path)
    folder_sizes = defaultdict(int)
    size_buckets = defaultdict(list)

    total_files = 0
    total_bytes = 0
    skipped = 0
    last_print = time.monotonic()

    stack = [root_dir]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            size = entry.stat(follow_symlinks=False).st_size
                            total_files += 1
                            total_bytes += size

                            # Maintain Top 20 largest files via min-heap
                            if len(top_files) < 20:
                                heapq.heappush(top_files, (size, entry.path))
                            elif size > top_files[0][0]:
                                heapq.heapreplace(top_files, (size, entry.path))

                            if track_folders:
                                folder_sizes[current] += size

                            if track_duplicates and size > 0:
                                size_buckets[size].append(entry.path)
                    except OSError:
                        skipped += 1
        except OSError:
            skipped += 1

        now = time.monotonic()
        if now - last_print >= 0.15:
            sys.stdout.write(
                f"\r{RED}{BOLD}[*]{RESET} {WHITE}Scanning:{RESET} "
                f"{CYAN}{total_files:,} files{RESET} | {GREEN}{format_bytes(total_bytes)}{RESET}   "
            )
            sys.stdout.flush()
            last_print = now

    sys.stdout.write("\r" + (" " * 76) + "\r")
    sys.stdout.flush()

    top_files_sorted = sorted(top_files, key=lambda x: x[0], reverse=True)

    # Roll up folder sizes into parent directories so folder totals include children
    top_folders_sorted = []
    if track_folders:
        rolled_up = defaultdict(int)
        norm_root = os.path.normpath(root_dir)
        for folder, direct_size in folder_sizes.items():
            cur = os.path.normpath(folder)
            while True:
                rolled_up[cur] += direct_size
                if cur == norm_root:
                    break
                parent = os.path.dirname(cur)
                if parent == cur:
                    break
                cur = parent
        rolled_up.pop(norm_root, None)
        top_folders_sorted = heapq.nlargest(20, rolled_up.items(), key=lambda x: x[1])

    return {
        "total_files": total_files,
        "total_bytes": total_bytes,
        "skipped": skipped,
        "top_files": top_files_sorted,
        "top_folders": top_folders_sorted,
        "size_buckets": size_buckets,
    }


def _find_exact_duplicates(size_buckets):
    """Identify exact duplicates using 3-stage filtering: size -> 64KB hash -> full SHA-256."""
    candidates = [(sz, paths) for sz, paths in size_buckets.items() if len(paths) > 1]
    candidates.sort(key=lambda item: item[0] * (len(item[1]) - 1), reverse=True)

    duplicate_groups = []
    total_wasted = 0
    total_checked = 0

    for size, paths in candidates:
        partial_map = defaultdict(list)
        for path in paths:
            total_checked += 1
            if total_checked % 25 == 0:
                sys.stdout.write(
                    f"\r{RED}{BOLD}[*]{RESET} {WHITE}Hashing duplicate candidates...{RESET} "
                    f"{CYAN}{total_checked:,} checked{RESET}   "
                )
                sys.stdout.flush()
            try:
                ph = _hash_file(path, max_bytes=PARTIAL_HASH_BYTES)
                partial_map[ph].append(path)
            except OSError:
                continue

        for p_paths in partial_map.values():
            if len(p_paths) < 2:
                continue
            full_map = defaultdict(list)
            for path in p_paths:
                try:
                    fh = _hash_file(path, max_bytes=None)
                    full_map[fh].append(path)
                except OSError:
                    continue
            for digest, dup_paths in full_map.items():
                if len(dup_paths) > 1:
                    wasted = size * (len(dup_paths) - 1)
                    total_wasted += wasted
                    duplicate_groups.append((size, wasted, digest[:12], dup_paths))

    sys.stdout.write("\r" + (" " * 76) + "\r")
    sys.stdout.flush()

    duplicate_groups.sort(key=lambda x: x[1], reverse=True)
    return duplicate_groups, total_wasted


def scan_storage(root_dir):
    """Non-interactive storage scan returning (top20, dup_groups, total_files, total_bytes, total_wasted)."""
    res = _scan_directory(root_dir, track_folders=False, track_duplicates=True)
    dup_groups, total_wasted = _find_exact_duplicates(res["size_buckets"])
    return res["top_files"], dup_groups, res["total_files"], res["total_bytes"], total_wasted


_scan_storage = scan_storage


def _export_report(root_dir, mode_label, result, dup_groups, total_wasted):
    """Export full scan results to a clean plain-text report file."""
    timestamp_tag = time.strftime("%Y%m%d_%H%M%S")
    report_path = os.path.abspath(f"storage_report_{timestamp_tag}.txt")
    lines = [
        "=" * 72,
        f"STORAGE AUDIT REPORT ({mode_label})",
        f"Created By : {OPERATOR_NAME}",
        f"Target     : {root_dir}",
        f"Scanned At : {get_wib_timestamp()}",
        f"Total      : {result['total_files']:,} files ({format_bytes(result['total_bytes'])})",
        "=" * 72,
        "",
    ]

    if result["top_files"]:
        lines.append("[ TOP 20 LARGEST FILES ]")
        for idx, (size, path) in enumerate(result["top_files"], 1):
            lines.append(f"{idx:2d}. {format_bytes(size):>10} | {path}")
        lines.append("")

    if result["top_folders"]:
        lines.append("[ TOP 20 LARGEST FOLDERS ]")
        for idx, (folder, size) in enumerate(result["top_folders"], 1):
            lines.append(f"{idx:2d}. {format_bytes(size):>10} | {folder}")
        lines.append("")

    if dup_groups:
        lines.append(
            f"[ DUPLICATE FILES :: {len(dup_groups)} GROUPS | WASTED: {format_bytes(total_wasted)} ]"
        )
        for idx, (size, wasted, short_hash, paths) in enumerate(dup_groups, 1):
            lines.append(
                f"Group #{idx} | Each: {format_bytes(size)} | Wasted: {format_bytes(wasted)} | SHA256:{short_hash}"
            )
            for p in paths:
                lines.append(f"   - {p}")
        lines.append("")

    with open(report_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return report_path


def run():
    """Interactive menu for the Large File & Duplicate Finder module."""
    footer = f"Scanned by {OPERATOR_NAME}"

    try:
        while True:
            clear_screen()
            display_banner("LARGE FILE & DUPLICATE FINDER")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Top 20 Largest Files{RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Top 20 Largest Folders{RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Duplicate File Scanner (Exact SHA-256 Match){RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Full Storage Audit (Files + Folders + Duplicates){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            mode = prompt_input("Select scan mode [0-4]")
            if mode in ("0", "back", "menu", "exit"):
                return
            if mode not in ("1", "2", "3", "4"):
                print(f"{YELLOW}[!] Invalid selection. Choose 0-4.{RESET}")
                time.sleep(0.8)
                continue

            default_dir = get_default_scan_dir()
            sample_hint = "e.g. /sdcard" if is_termux() else "e.g. D:\\"
            print(
                f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Press {GREEN}[Enter]{WHITE} to scan "
                f"{CYAN}{default_dir}{WHITE}, or enter any path ({sample_hint}).{RESET}"
            )
            raw_target = prompt_input("Target path")
            if raw_target.lower() in ("0", "back"):
                continue

            target_dir = raw_target.strip('"').strip("'") if raw_target else default_dir
            target_dir = os.path.abspath(os.path.expanduser(target_dir))

            if not os.path.isdir(target_dir):
                rows = [
                    ("Target Path", target_dir, WHITE),
                    ("Status", "DIRECTORY NOT FOUND", f"{RED}{BOLD}"),
                    ("Description", "Please verify the folder or drive letter.", YELLOW),
                ]
                render_card("[ STORAGE SCAN ERROR ]", rows, RED, footer=footer)
                pause_and_return()
                continue

            print()
            start_t = time.perf_counter()
            need_folders = mode in ("2", "4")
            need_dups = mode in ("3", "4")

            result = _scan_directory(
                target_dir, track_folders=need_folders, track_duplicates=need_dups
            )
            dup_groups = []
            total_wasted = 0
            if need_dups:
                dup_groups, total_wasted = _find_exact_duplicates(result["size_buckets"])

            elapsed = time.perf_counter() - start_t

            # Render Summary Card
            summary_rows = [
                ("Target Path", target_dir, WHITE),
                ("Files Scanned", f"{result['total_files']:,} files", f"{CYAN}{BOLD}"),
                ("Total Volume", format_bytes(result["total_bytes"]), f"{GREEN}{BOLD}"),
                ("Skipped/Lock", f"{result['skipped']:,} inaccessible items", YELLOW if result["skipped"] else WHITE),
                ("Scan Time", f"{elapsed:.2f} sec", WHITE),
            ]
            if need_dups:
                summary_rows.append(
                    (
                        "Duplicates",
                        f"{len(dup_groups):,} groups ({format_bytes(total_wasted)} wasted)",
                        f"{RED}{BOLD}" if dup_groups else f"{GREEN}{BOLD}",
                    )
                )
            summary_rows.append(("Scanned At", get_wib_timestamp(), CYAN))
            render_card("[ STORAGE AUDIT SUMMARY ]", summary_rows, CYAN, footer=footer)

            # Top 20 Files Table
            if mode in ("1", "4") and result["top_files"]:
                file_rows = []
                for idx, (size, path) in enumerate(result["top_files"], 1):
                    rel = os.path.relpath(path, target_dir) if path.startswith(target_dir) else path
                    color = RED if idx <= 3 else (YELLOW if idx <= 10 else WHITE)
                    file_rows.append(([f"#{idx}", format_bytes(size), rel], color))
                render_table(
                    "[ TOP 20 LARGEST FILES ]",
                    ["#", "Size", "File Path"],
                    file_rows,
                    [4, 11, 43],
                    border_color=CYAN,
                    footer=footer,
                )

            # Top 20 Folders Table
            if mode in ("2", "4") and result["top_folders"]:
                dir_rows = []
                for idx, (folder, size) in enumerate(result["top_folders"], 1):
                    rel = os.path.relpath(folder, target_dir) if folder.startswith(target_dir) else folder
                    color = RED if idx <= 3 else (YELLOW if idx <= 10 else WHITE)
                    dir_rows.append(([f"#{idx}", format_bytes(size), rel], color))
                render_table(
                    "[ TOP 20 LARGEST FOLDERS ]",
                    ["#", "Size", "Folder Path"],
                    dir_rows,
                    [4, 11, 43],
                    border_color=CYAN,
                    footer=footer,
                )

            # Duplicate Groups Preview
            if mode in ("3", "4"):
                if not dup_groups:
                    print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}No duplicate files detected in target path.{RESET}\n")
                else:
                    dup_rows = []
                    for idx, (size, wasted, _, paths) in enumerate(dup_groups[:15], 1):
                        sample_name = os.path.basename(paths[0])
                        dup_rows.append(
                            (
                                [f"#{idx}", f"{len(paths)}x", format_bytes(wasted), sample_name],
                                RED if idx <= 5 else YELLOW,
                            )
                        )
                    render_table(
                        "[ TOP DUPLICATE GROUPS (EXACT SHA-256) ]",
                        ["#", "Qty", "Wasted", "Sample File Name"],
                        dup_rows,
                        [4, 5, 11, 35],
                        border_color=RED,
                        footer=f"Showing top {min(15, len(dup_groups))} of {len(dup_groups)} groups",
                    )

                    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Top 5 Duplicate Group Paths:{RESET}")
                    for idx, (size, _, short_hash, paths) in enumerate(dup_groups[:5], 1):
                        print(
                            f"  {RED}{BOLD}Group #{idx}{RESET} "
                            f"({WHITE}{format_bytes(size)}{RESET} | SHA256:{CYAN}{short_hash}{RESET}):"
                        )
                        for p in paths[:4]:
                            print(f"    {CYAN}-{RESET} {WHITE}{truncate_text(p, 62)}{RESET}")
                        if len(paths) > 4:
                            print(f"    {YELLOW}... and {len(paths) - 4} more copy(s){RESET}")
                    print()

            if prompt_yes_no("Export full detailed report to a .txt file?", default=False):
                labels = {"1": "TOP 20 FILES", "2": "TOP 20 FOLDERS", "3": "DUPLICATES", "4": "FULL AUDIT"}
                saved = _export_report(target_dir, labels[mode], result, dup_groups, total_wasted)
                print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}Report saved to:{RESET} {CYAN}{saved}{RESET}\n")

            if not prompt_yes_no("Run another storage scan?"):
                return
    except (KeyboardInterrupt, EOFError):
        print()
