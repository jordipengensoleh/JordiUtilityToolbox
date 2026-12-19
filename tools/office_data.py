#!/usr/bin/env python3
"""
[21] Excel & CSV Data Wrangler Module
Creator: Jordi Si Kasep Soleh

Convert between CSV, Excel (.xlsx), and JSON; fix CSV delimiters for Excel Indonesia
(semicolon + UTF-8 BOM); merge multiple CSV/Excel files in a folder; clean whitespace
and remove duplicate rows.
"""

import csv
import json
import os
import re

try:
    import openpyxl  # type: ignore

    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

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
    pause_and_return,
    prompt_input,
    render_card,
)


def _clean_path(raw):
    return os.path.abspath(os.path.expanduser(raw.strip().strip('"').strip("'")))


def detect_csv_delimiter(filepath):
    """Detect the most likely CSV delimiter (comma, semicolon, or tab)."""
    with open(filepath, "r", encoding="utf-8-sig", errors="replace") as fh:
        sample = fh.read(8192)
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        first_line = sample.splitlines()[0] if sample.splitlines() else ""
        counts = {d: first_line.count(d) for d in (";", ",", "\t")}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else ","


def read_tabular_file(filepath):
    """Read a .csv, .xlsx, or .json file into (headers: list[str], rows: list[list[str]])."""
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".csv":
        delim = detect_csv_delimiter(filepath)
        with open(filepath, "r", encoding="utf-8-sig", errors="replace", newline="") as fh:
            all_rows = list(csv.reader(fh, delimiter=delim))
        if not all_rows:
            return [], []
        headers = [str(c).strip() for c in all_rows[0]]
        width = len(headers)
        rows = []
        for r in all_rows[1:]:
            padded = [str(c) for c in r[:width]] + [""] * max(0, width - len(r))
            rows.append(padded)
        return headers, rows

    if ext in (".xlsx", ".xlsm"):
        if not HAS_OPENPYXL:
            raise RuntimeError("openpyxl is required to read Excel (.xlsx) files.")
        wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
        ws = wb.active
        all_rows = []
        for row in ws.iter_rows(values_only=True):
            all_rows.append(["" if v is None else str(v) for v in row])
        wb.close()
        if not all_rows:
            return [], []
        headers = [c.strip() for c in all_rows[0]]
        width = len(headers)
        rows = [r[:width] + [""] * max(0, width - len(r)) for r in all_rows[1:]]
        return headers, rows

    if ext == ".json":
        with open(filepath, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list) or not data:
            return [], []
        if isinstance(data[0], dict):
            headers = []
            for item in data:
                if isinstance(item, dict):
                    for k in item.keys():
                        sk = str(k)
                        if sk not in headers:
                            headers.append(sk)
            rows = [
                ["" if item.get(h) is None else str(item.get(h)) for h in headers]
                for item in data
                if isinstance(item, dict)
            ]
            return headers, rows
        headers = [f"Column_{i + 1}" for i in range(len(data[0]))] if isinstance(data[0], list) else ["Value"]
        rows = [[str(x) for x in r] if isinstance(r, list) else [str(r)] for r in data]
        return headers, rows

    raise ValueError(f"Unsupported file format '{ext}'. Supported: .csv, .xlsx, .json")


def write_tabular_file(filepath, headers, rows, delimiter=","):
    """Write (headers, rows) cleanly to .csv (UTF-8 BOM), .xlsx, or .json."""
    ext = os.path.splitext(filepath)[1].lower()
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)

    if ext == ".csv":
        with open(filepath, "w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh, delimiter=delimiter)
            if headers:
                writer.writerow(headers)
            writer.writerows(rows)
        return os.path.getsize(filepath)

    if ext == ".xlsx":
        if not HAS_OPENPYXL:
            raise RuntimeError("openpyxl is required to save Excel (.xlsx) files.")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Data"
        if headers:
            ws.append(headers)
            for cell in ws[1]:
                cell.font = openpyxl.styles.Font(bold=True)
        for r in rows:
            ws.append(r)
        # Auto-fit column widths sensibly
        for col_idx, h in enumerate(headers, 1):
            col_letter = openpyxl.utils.get_column_letter(col_idx)
            max_len = max([len(str(h))] + [len(str(r[col_idx - 1])) for r in rows[:200] if col_idx - 1 < len(r)])
            ws.column_dimensions[col_letter].width = min(48, max(12, max_len + 3))
        wb.save(filepath)
        return os.path.getsize(filepath)

    if ext == ".json":
        records = [dict(zip(headers, r)) for r in rows]
        with open(filepath, "w", encoding="utf-8") as fh:
            json.dump(records, fh, indent=2, ensure_ascii=False)
        return os.path.getsize(filepath)

    raise ValueError(f"Unsupported output extension '{ext}'. Use .csv, .xlsx, or .json")


def fix_csv_for_excel_id(src_path, dst_path=None, target_delim=";"):
    """Convert any CSV into Excel-Indonesia-ready CSV (semicolon + UTF-8 BOM)."""
    headers, rows = read_tabular_file(src_path)
    if not dst_path:
        base, _ = os.path.splitext(src_path)
        tag = "excel_id" if target_delim == ";" else "comma"
        dst_path = f"{base}_{tag}.csv"
    sz = write_tabular_file(dst_path, headers, rows, delimiter=target_delim)
    return {
        "out_path": dst_path,
        "rows": len(rows),
        "cols": len(headers),
        "size": sz,
        "delimiter": target_delim,
    }


def convert_tabular(src_path, target_fmt="xlsx", dst_path=None, csv_delim=";"):
    """Convert between CSV, XLSX, and JSON."""
    fmt = target_fmt.lower().lstrip(".")
    headers, rows = read_tabular_file(src_path)
    if not dst_path:
        base, _ = os.path.splitext(src_path)
        dst_path = f"{base}_converted.{fmt}"
    sz = write_tabular_file(dst_path, headers, rows, delimiter=csv_delim)
    return {
        "out_path": dst_path,
        "rows": len(rows),
        "cols": len(headers),
        "size": sz,
        "format": fmt.upper(),
    }


def clean_and_deduplicate(src_path, dst_path=None, strip_spaces=True, drop_empty=True, drop_dups=True):
    """Clean extra spaces, remove empty rows, and remove exact duplicate rows."""
    headers, rows = read_tabular_file(src_path)
    orig_count = len(rows)

    cleaned = []
    seen = set()
    removed_empty = 0
    removed_dups = 0

    for r in rows:
        nr = [re.sub(r"\s+", " ", str(c)).strip() for c in r] if strip_spaces else [str(c) for c in r]
        if drop_empty and all(c == "" for c in nr):
            removed_empty += 1
            continue
        key = tuple(nr)
        if drop_dups and key in seen:
            removed_dups += 1
            continue
        seen.add(key)
        cleaned.append(nr)

    ext = os.path.splitext(src_path)[1].lower()
    if not dst_path:
        base, _ = os.path.splitext(src_path)
        dst_path = f"{base}_cleaned{ext}"
    delim = detect_csv_delimiter(src_path) if ext == ".csv" else ","
    sz = write_tabular_file(dst_path, headers, cleaned, delimiter=delim)
    return {
        "out_path": dst_path,
        "before_rows": orig_count,
        "after_rows": len(cleaned),
        "removed_empty": removed_empty,
        "removed_dups": removed_dups,
        "cols": len(headers),
        "size": sz,
    }


def merge_tabular_folder(folder_path, out_fmt="xlsx", include_source_col=True):
    """Merge all .csv and .xlsx files in a folder into one consolidated spreadsheet."""
    if not os.path.isdir(folder_path):
        raise FileNotFoundError(f"Folder not found: {folder_path}")

    supported = (".csv", ".xlsx") if HAS_OPENPYXL else (".csv",)
    files = [
        os.path.join(folder_path, fn)
        for fn in sorted(os.listdir(folder_path))
        if os.path.isfile(os.path.join(folder_path, fn))
        and os.path.splitext(fn)[1].lower() in supported
        and not fn.startswith("merged_output")
    ]
    if not files:
        raise ValueError("No .csv or .xlsx files found in the selected folder.")

    master_headers = ["Source_File"] if include_source_col else []
    merged_records = []

    for fp in files:
        fn = os.path.basename(fp)
        headers, rows = read_tabular_file(fp)
        for h in headers:
            if h not in master_headers:
                master_headers.append(h)
        for r in rows:
            rec = dict(zip(headers, r))
            if include_source_col:
                rec["Source_File"] = fn
            merged_records.append(rec)

    final_rows = [[rec.get(h, "") for h in master_headers] for rec in merged_records]
    fmt = out_fmt.lower().lstrip(".")
    out_path = os.path.join(folder_path, f"merged_output.{fmt}")
    sz = write_tabular_file(out_path, master_headers, final_rows, delimiter=";")
    return {
        "out_path": out_path,
        "files_merged": len(files),
        "total_rows": len(final_rows),
        "cols": len(master_headers),
        "size": sz,
    }


def run():
    """Interactive CLI workflow for [21] Excel & CSV Data Wrangler."""
    footer = f"Wrangled by {OPERATOR_NAME}"
    try:
        while True:
            clear_screen()
            display_banner("EXCEL & CSV DATA WRANGLER")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Auto-Fix CSV for Excel Indonesia (Semicolon + UTF-8 BOM){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Convert CSV <-> Excel (.xlsx) <-> JSON{RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Merge All CSV / Excel Files in a Folder{RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Clean Whitespace & Remove Duplicate Rows{RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            ch = prompt_input("Select mode [0-4]").strip()
            if ch in ("0", "back", "exit", "menu"):
                return

            try:
                if ch == "1":
                    p = _clean_path(prompt_input("CSV file path"))
                    r = fix_csv_for_excel_id(p)
                    render_card("[ EXCEL ID CSV READY ]", [("Output", r["out_path"], GREEN), ("Rows x Cols", f"{r['rows']} x {r['cols']}", CYAN), ("Size", format_bytes(r["size"]), WHITE)], GREEN, footer=footer)
                elif ch == "2":
                    p = _clean_path(prompt_input("Source file (.csv/.xlsx/.json)"))
                    fmt = prompt_input("Target format (xlsx / csv / json)").strip() or "xlsx"
                    r = convert_tabular(p, target_fmt=fmt)
                    render_card("[ CONVERSION COMPLETE ]", [("Output", r["out_path"], GREEN), ("Format", r["format"], CYAN), ("Rows", str(r["rows"]), WHITE)], GREEN, footer=footer)
                elif ch == "3":
                    p = _clean_path(prompt_input("Folder containing CSV/Excel files"))
                    fmt = prompt_input("Output format (xlsx / csv)").strip() or "xlsx"
                    r = merge_tabular_folder(p, out_fmt=fmt)
                    render_card("[ MERGE COMPLETE ]", [("Output", r["out_path"], GREEN), ("Files Merged", str(r["files_merged"]), CYAN), ("Total Rows", str(r["total_rows"]), WHITE)], GREEN, footer=footer)
                elif ch == "4":
                    p = _clean_path(prompt_input("File to clean (.csv/.xlsx)"))
                    r = clean_and_deduplicate(p)
                    render_card("[ CLEAN & DEDUPLICATE ]", [("Output", r["out_path"], GREEN), ("Rows Before/After", f"{r['before_rows']} -> {r['after_rows']}", CYAN), ("Duplicates Removed", str(r["removed_dups"]), YELLOW)], GREEN, footer=footer)
            except Exception as exc:
                print(f"\n{RED}[!] Error: {exc}{RESET}\n")
            pause_and_return()
    except (KeyboardInterrupt, EOFError):
        print()
