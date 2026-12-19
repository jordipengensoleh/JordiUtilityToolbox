#!/usr/bin/env python3
"""
[17] PDF Pro Suite: Merge, Split/Extract Pages, Password Lock & Unlock,
     Rotate Pages, and Text/Metadata Extractor
Created By: Jordi Si Kasep Soleh

Powered by pypdf (100% pure Python — works identically on Windows & Android Termux).
"""

import getpass
import os
import re
import sys
import time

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
    prompt_yes_no,
    render_card,
)


def _clean_path(raw):
    return os.path.abspath(os.path.expanduser(raw.strip().strip('"').strip("'")))


def _natural_key(text):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text)]


def _prompt_secret(label):
    prompt = f"{RED}{BOLD}[>]{RESET} {WHITE}{BOLD}{label}{RESET} {CYAN}{BOLD}:{RESET} "
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return input(prompt).strip()


def _require_pypdf():
    try:
        import pypdf  # type: ignore

        return pypdf
    except ImportError:
        print(f"{YELLOW}[!] 'pypdf' is required. Install it via Menu [D] Dependency Manager.{RESET}\n")
        pause_and_return()
        return None


def parse_page_ranges(spec, total_pages):
    """Parse 1-indexed page ranges like '1-3, 5, 8-10' into sorted unique 0-based indices."""
    indices = []
    seen = set()
    for token in str(spec).split(","):
        part = token.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            if not a.strip().isdigit() or not b.strip().isdigit():
                raise ValueError(f"Invalid page range: '{part}'")
            start, end = int(a.strip()), int(b.strip())
            if start < 1 or end > total_pages or start > end:
                raise ValueError(f"Range '{part}' out of bounds (PDF has {total_pages} pages).")
            for p in range(start - 1, end):
                if p not in seen:
                    seen.add(p)
                    indices.append(p)
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid page number: '{part}'")
            p = int(part) - 1
            if p < 0 or p >= total_pages:
                raise ValueError(f"Page {p + 1} out of bounds (PDF has {total_pages} pages).")
            if p not in seen:
                seen.add(p)
                indices.append(p)
    if not indices:
        raise ValueError("No valid pages specified.")
    return indices


# ==============================================================================
# CORE PDF OPERATIONS
# ==============================================================================
def merge_pdfs(pdf_paths, out_pdf):
    import pypdf  # type: ignore

    writer = pypdf.PdfWriter()
    total_pages = 0
    for path in pdf_paths:
        reader = pypdf.PdfReader(path)
        for page in reader.pages:
            writer.add_page(page)
            total_pages += 1
    with open(out_pdf, "wb") as fh:
        writer.write(fh)
    return total_pages, os.path.getsize(out_pdf)


def split_pdf_extract(src_pdf, out_pdf, page_indices):
    import pypdf  # type: ignore

    reader = pypdf.PdfReader(src_pdf)
    writer = pypdf.PdfWriter()
    for idx in page_indices:
        writer.add_page(reader.pages[idx])
    with open(out_pdf, "wb") as fh:
        writer.write(fh)
    return len(page_indices), os.path.getsize(out_pdf)


def split_pdf_burst(src_pdf, out_dir):
    import pypdf  # type: ignore

    os.makedirs(out_dir, exist_ok=True)
    reader = pypdf.PdfReader(src_pdf)
    stem = os.path.splitext(os.path.basename(src_pdf))[0]
    created = []
    for i, page in enumerate(reader.pages, 1):
        w = pypdf.PdfWriter()
        w.add_page(page)
        out_p = os.path.join(out_dir, f"{stem}_page_{i:03d}.pdf")
        with open(out_p, "wb") as fh:
            w.write(fh)
        created.append(out_p)
    return created


def lock_pdf(src_pdf, out_pdf, password):
    import pypdf  # type: ignore

    reader = pypdf.PdfReader(src_pdf)
    writer = pypdf.PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    if reader.metadata:
        writer.add_metadata(reader.metadata)

    # Prefer AES-256 when cryptography is available; fall back to pure-Python RC4-128 cleanly
    algo = "AES-256"
    try:
        writer.encrypt(user_password=password, algorithm="AES-256")
    except Exception:
        algo = "RC4-128"
        writer.encrypt(user_password=password, algorithm="RC4-128")

    with open(out_pdf, "wb") as fh:
        writer.write(fh)
    return algo, os.path.getsize(out_pdf)


def unlock_pdf(src_pdf, out_pdf, password):
    import pypdf  # type: ignore

    reader = pypdf.PdfReader(src_pdf)
    if reader.is_encrypted:
        res = reader.decrypt(password)
        if not res:
            raise ValueError("Incorrect PDF password.")
    writer = pypdf.PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    with open(out_pdf, "wb") as fh:
        writer.write(fh)
    return len(reader.pages), os.path.getsize(out_pdf)


def rotate_pdf_pages(src_pdf, out_pdf, angle, page_indices=None):
    import pypdf  # type: ignore

    reader = pypdf.PdfReader(src_pdf)
    writer = pypdf.PdfWriter()
    target_set = set(page_indices) if page_indices is not None else set(range(len(reader.pages)))
    rotated = 0
    for idx, page in enumerate(reader.pages):
        if idx in target_set:
            page.rotate(angle)
            rotated += 1
        writer.add_page(page)
    with open(out_pdf, "wb") as fh:
        writer.write(fh)
    return rotated, os.path.getsize(out_pdf)


def extract_pdf_text(src_pdf, out_txt=None):
    import pypdf  # type: ignore

    reader = pypdf.PdfReader(src_pdf)
    meta = reader.metadata or {}
    chunks = []
    for i, page in enumerate(reader.pages, 1):
        txt = page.extract_text() or ""
        chunks.append(f"--- PAGE {i} ---\n{txt.strip()}\n")
    full_text = "\n".join(chunks)
    if out_txt:
        with open(out_txt, "w", encoding="utf-8") as fh:
            fh.write(full_text)
    return {
        "pages": len(reader.pages),
        "encrypted": reader.is_encrypted,
        "title": str(meta.get("/Title", "-") or "-"),
        "author": str(meta.get("/Author", "-") or "-"),
        "producer": str(meta.get("/Producer", "-") or "-"),
        "chars": len(full_text),
        "text": full_text,
    }


# ==============================================================================
# INTERACTIVE SUB-MENUS
# ==============================================================================
def _merge_ui():
    clear_screen()
    display_banner("PDF PRO :: MERGE MULTIPLE PDFS")
    if not _require_pypdf():
        return

    print(
        f"{CYAN}[*]{RESET} {WHITE}Enter a folder containing PDFs, OR comma-separated PDF paths:{RESET}\n"
    )
    raw = prompt_input("Folder or PDF paths (0 to cancel)")
    if not raw or raw == "0":
        return

    pdfs = []
    single = _clean_path(raw)
    if os.path.isdir(single):
        for fn in sorted(os.listdir(single), key=_natural_key):
            fp = os.path.join(single, fn)
            if os.path.isfile(fp) and fn.lower().endswith(".pdf"):
                pdfs.append(fp)
        default_out = os.path.join(single, "merged_output.pdf")
    else:
        for tok in raw.split(","):
            p = _clean_path(tok)
            if os.path.isfile(p) and p.lower().endswith(".pdf"):
                pdfs.append(p)
        default_out = os.path.join(os.path.dirname(pdfs[0]), "merged_output.pdf") if pdfs else "merged_output.pdf"

    if len(pdfs) < 2:
        print(f"{YELLOW}[!] Need at least 2 PDF files to merge (found {len(pdfs)}).{RESET}\n")
        pause_and_return()
        return

    print(f"\n{GREEN}[+]{RESET} {WHITE}Merging {len(pdfs)} PDF(s) in order:{RESET}")
    for i, p in enumerate(pdfs[:15], 1):
        print(f"    {CYAN}{i}.{RESET} {os.path.basename(p)}")

    out_raw = prompt_input(f"\nOutput PDF path (Enter for {os.path.basename(default_out)})").strip().strip('"')
    out_pdf = _clean_path(out_raw) if out_raw else default_out
    if not out_pdf.lower().endswith(".pdf"):
        out_pdf += ".pdf"

    try:
        pages, sz = merge_pdfs(pdfs, out_pdf)
        render_card(
            "[ PDF MERGE COMPLETE ]",
            [
                ("Merged Files", str(len(pdfs)), CYAN),
                ("Total Pages", str(pages), f"{GREEN}{BOLD}"),
                ("Output Size", format_bytes(sz), WHITE),
                ("Saved To", out_pdf, GREEN),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] Merge failed: {exc}{RESET}\n")
    pause_and_return()


def _split_ui():
    clear_screen()
    display_banner("PDF PRO :: SPLIT / EXTRACT PAGES")
    pypdf = _require_pypdf()
    if not pypdf:
        return

    raw = prompt_input("PDF file path (0 to cancel)")
    if not raw or raw == "0":
        return
    src = _clean_path(raw)
    if not os.path.isfile(src):
        print(f"{RED}[!] File not found.{RESET}\n")
        pause_and_return()
        return

    try:
        total = len(pypdf.PdfReader(src).pages)
    except Exception as exc:
        print(f"{RED}[!] Cannot read PDF: {exc}{RESET}\n")
        pause_and_return()
        return

    print(f"\n{GREEN}[+]{RESET} {WHITE}Loaded:{RESET} {CYAN}{os.path.basename(src)}{RESET} ({total} pages)\n")
    print(f"  {RED}[1]{RESET} Extract Specific Page Range (e.g. 1-3, 5, 8-10 -> 1 PDF)")
    print(f"  {RED}[2]{RESET} Burst Every Page into Separate PDFs ({total} files)")
    mode = prompt_input("Select mode [1-2, default=1]").strip() or "1"

    stem, _ = os.path.splitext(src)
    try:
        if mode == "1":
            spec = prompt_input(f"Enter page range [1-{total}] (e.g. 1-3,5)")
            indices = parse_page_ranges(spec, total)
            out_pdf = f"{stem}_extracted.pdf"
            cnt, sz = split_pdf_extract(src, out_pdf, indices)
            render_card(
                "[ PAGES EXTRACTED ]",
                [
                    ("Pages Extracted", f"{cnt} / {total}", f"{GREEN}{BOLD}"),
                    ("Output Size", format_bytes(sz), WHITE),
                    ("Saved To", out_pdf, CYAN),
                ],
                GREEN,
            )
        elif mode == "2":
            out_dir = f"{stem}_split_pages"
            created = split_pdf_burst(src, out_dir)
            render_card(
                "[ PDF BURST SPLIT COMPLETE ]",
                [
                    ("Files Created", str(len(created)), f"{GREEN}{BOLD}"),
                    ("Output Folder", out_dir, CYAN),
                ],
                GREEN,
            )
    except Exception as exc:
        print(f"{RED}[!] Split failed: {exc}{RESET}\n")
    pause_and_return()


def _lock_unlock_ui(lock_mode=True):
    clear_screen()
    display_banner("PDF PRO :: " + ("PASSWORD LOCK PDF" if lock_mode else "UNLOCK PDF PASSWORD"))
    if not _require_pypdf():
        return

    raw = prompt_input("PDF file path (0 to cancel)")
    if not raw or raw == "0":
        return
    src = _clean_path(raw)
    if not os.path.isfile(src):
        print(f"{RED}[!] File not found.{RESET}\n")
        pause_and_return()
        return

    stem, _ = os.path.splitext(src)
    if lock_mode:
        pw1 = _prompt_secret("Set PDF Password")
        if not pw1:
            return
        pw2 = _prompt_secret("Confirm PDF Password")
        if pw1 != pw2:
            print(f"{RED}[!] Passwords do not match.{RESET}\n")
            pause_and_return()
            return
        out_pdf = f"{stem}_locked.pdf"
        try:
            algo, sz = lock_pdf(src, out_pdf, pw1)
            render_card(
                "[ PDF PASSWORD PROTECTED ]",
                [
                    ("Saved To", out_pdf, f"{GREEN}{BOLD}"),
                    ("Encryption", algo, CYAN),
                    ("File Size", format_bytes(sz), WHITE),
                ],
                GREEN,
            )
        except Exception as exc:
            print(f"{RED}[!] Failed to lock PDF: {exc}{RESET}\n")
    else:
        pw = _prompt_secret("Enter current PDF Password")
        out_pdf = f"{stem}_unlocked.pdf"
        try:
            pages, sz = unlock_pdf(src, out_pdf, pw)
            render_card(
                "[ PDF UNLOCKED SUCCESSFULLY ]",
                [
                    ("Saved To", out_pdf, f"{GREEN}{BOLD}"),
                    ("Pages", str(pages), CYAN),
                    ("File Size", format_bytes(sz), WHITE),
                ],
                GREEN,
            )
        except Exception as exc:
            print(f"{RED}[!] Failed to unlock PDF: {exc}{RESET}\n")
    pause_and_return()


def _rotate_ui():
    clear_screen()
    display_banner("PDF PRO :: ROTATE PDF PAGES")
    pypdf = _require_pypdf()
    if not pypdf:
        return

    raw = prompt_input("PDF file path (0 to cancel)")
    if not raw or raw == "0":
        return
    src = _clean_path(raw)
    if not os.path.isfile(src):
        print(f"{RED}[!] File not found.{RESET}\n")
        pause_and_return()
        return

    total = len(pypdf.PdfReader(src).pages)
    print(f"\n{GREEN}[+]{RESET} {WHITE}Loaded {os.path.basename(src)} ({total} pages){RESET}")
    print(f"  {RED}[1]{RESET} 90° Clockwise   {RED}[2]{RESET} 180° Upside-Down   {RED}[3]{RESET} 270° (90° Left)")
    ac = prompt_input("Rotation angle [1-3, default=1]").strip() or "1"
    angle = {"1": 90, "2": 180, "3": 270}.get(ac, 90)

    spec = prompt_input(f"Pages to rotate (Enter for ALL 1-{total}, or e.g. 1,3-5)").strip()
    try:
        indices = parse_page_ranges(spec, total) if spec else None
        stem, _ = os.path.splitext(src)
        out_pdf = f"{stem}_rotated.pdf"
        cnt, sz = rotate_pdf_pages(src, out_pdf, angle, indices)
        render_card(
            "[ PDF ROTATION COMPLETE ]",
            [
                ("Pages Rotated", f"{cnt} page(s) by {angle}°", f"{GREEN}{BOLD}"),
                ("Output Size", format_bytes(sz), WHITE),
                ("Saved To", out_pdf, CYAN),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] Rotation failed: {exc}{RESET}\n")
    pause_and_return()


def _extract_text_ui():
    clear_screen()
    display_banner("PDF PRO :: INSPECT & EXTRACT TEXT")
    if not _require_pypdf():
        return

    raw = prompt_input("PDF file path (0 to cancel)")
    if not raw or raw == "0":
        return
    src = _clean_path(raw)
    if not os.path.isfile(src):
        print(f"{RED}[!] File not found.{RESET}\n")
        pause_and_return()
        return

    stem, _ = os.path.splitext(src)
    out_txt = f"{stem}_extracted.txt"
    try:
        info = extract_pdf_text(src, out_txt=out_txt)
        render_card(
            "[ PDF METADATA & TEXT EXTRACTION ]",
            [
                ("File", os.path.basename(src), WHITE),
                ("Pages", str(info["pages"]), CYAN),
                ("Title", info["title"], WHITE),
                ("Author", info["author"], WHITE),
                ("Producer", info["producer"], WHITE),
                ("Characters", f"{info['chars']:,} chars extracted", f"{GREEN}{BOLD}"),
                ("Saved TXT", out_txt, GREEN),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] Extraction failed: {exc}{RESET}\n")
    pause_and_return()


def run():
    """Interactive PDF Pro Suite hub."""
    try:
        while True:
            clear_screen()
            display_banner("PDF PRO SUITE :: MERGE, SPLIT, LOCK & ROTATE")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Merge Multiple PDFs into 1 Document{RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Split / Extract Specific PDF Pages (e.g. 1-3, 5 or Burst All){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Lock / Encrypt PDF with Password (Standard PDF Viewer Password){RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Unlock / Remove Password from Your PDF{RESET}")
            print(f"  {RED}{BOLD}[5]{RESET} {WHITE}Rotate PDF Pages (90° / 180° / 270°){RESET}")
            print(f"  {RED}{BOLD}[6]{RESET} {WHITE}Inspect PDF Metadata & Extract Text to .TXT{RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select PDF tool [0-6]").lower()
            if choice == "1":
                _merge_ui()
            elif choice == "2":
                _split_ui()
            elif choice == "3":
                _lock_unlock_ui(lock_mode=True)
            elif choice == "4":
                _lock_unlock_ui(lock_mode=False)
            elif choice == "5":
                _rotate_ui()
            elif choice == "6":
                _extract_text_ui()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
