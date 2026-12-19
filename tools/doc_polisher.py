#!/usr/bin/env python3
"""
[23] Document Compare (Diff Checker) & Copy-Paste Text Polisher
Creator: Jordi Si Kasep Soleh

Compare two versions of text, TXT/MD, PDF, or DOCX files side-by-side with exact
additions/removals count, and clean broken PDF copy-paste text with live stats.
"""

import difflib
import os
import re
import xml.etree.ElementTree as ET
import zipfile

try:
    import pypdf  # type: ignore

    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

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
    copy_to_clipboard,
    display_banner,
    pause_and_return,
    prompt_input,
    render_card,
)


def read_document_text(filepath):
    """Extract plain text from .txt, .md, .csv, .json, .py, .docx, or .pdf files."""
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".pdf":
        if not HAS_PYPDF:
            raise RuntimeError("pypdf is required to extract text from PDF files.")
        reader = pypdf.PdfReader(filepath)
        return "\n\n".join((p.extract_text() or "").strip() for p in reader.pages).strip()

    if ext == ".docx":
        with zipfile.ZipFile(filepath, "r") as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paras = []
        for p in root.findall(".//w:p", ns):
            texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
            if texts:
                paras.append("".join(texts))
        return "\n".join(paras)

    with open(filepath, "r", encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def compare_texts(text_a, text_b, label_a="Original", label_b="Revised"):
    """Compute unified diff, similarity percentage, and added/removed line counts."""
    lines_a = text_a.splitlines()
    lines_b = text_b.splitlines()

    matcher = difflib.SequenceMatcher(None, lines_a, lines_b)
    similarity = round(matcher.ratio() * 100.0, 1)

    diff_lines = list(
        difflib.unified_diff(
            lines_a,
            lines_b,
            fromfile=label_a,
            tofile=label_b,
            lineterm="",
            n=2,
        )
    )
    added = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))

    return {
        "similarity_pct": similarity,
        "added_lines": added,
        "removed_lines": removed,
        "identical": (lines_a == lines_b),
        "diff_text": "\n".join(diff_lines) if diff_lines else "(Files are 100% identical - no differences found.)",
        "lines_a": len(lines_a),
        "lines_b": len(lines_b),
    }


def polish_text(
    raw_text,
    fix_pdf_breaks=True,
    collapse_spaces=True,
    remove_blank_lines=False,
    case_mode="keep",
):
    """Clean copy-pasted text from PDFs, emails, or web pages."""
    txt = (raw_text or "").replace("\r\n", "\n").replace("\r", "\n")

    if fix_pdf_breaks:
        # Preserve double-newline paragraph breaks; join broken mid-sentence single newlines
        paragraphs = re.split(r"\n\s*\n", txt)
        fixed_paras = []
        for para in paragraphs:
            lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
            joined = ""
            for ln in lines:
                if not joined:
                    joined = ln
                elif joined.endswith("-") and len(joined) > 1 and joined[-2].isalpha():
                    joined = joined[:-1] + ln
                elif re.match(r"^([•\-\*]|\d+[\.\)])\s+", ln):
                    joined += "\n" + ln
                else:
                    joined += " " + ln
            if joined:
                fixed_paras.append(joined)
        txt = "\n\n".join(fixed_paras)

    if collapse_spaces:
        txt = "\n".join(re.sub(r"[ \t]+", " ", ln).strip() for ln in txt.splitlines())

    if remove_blank_lines:
        txt = "\n".join(ln for ln in txt.splitlines() if ln.strip())

    mode = (case_mode or "keep").lower()
    if mode == "upper":
        txt = txt.upper()
    elif mode == "lower":
        txt = txt.lower()
    elif mode == "title":
        txt = txt.title()
    elif mode == "sentence":
        def _cap(m):
            return m.group(1) + m.group(2).upper()

        txt = re.sub(r"(^|[.!?]\s+|\n)([a-z])", _cap, txt.lower())

    return txt.strip()


def compute_text_stats(text):
    """Return accurate word, character, line, paragraph, and reading-time counts."""
    t = text or ""
    words = len(re.findall(r"\S+", t))
    chars = len(t)
    chars_no_sp = len(re.sub(r"\s+", "", t))
    lines = len(t.splitlines()) if t else 0
    paragraphs = len([p for p in re.split(r"\n\s*\n", t) if p.strip()]) if t.strip() else 0
    read_sec = max(1, int(round((words / 200.0) * 60))) if words else 0
    read_str = f"{read_sec // 60}m {read_sec % 60}s" if read_sec >= 60 else f"{read_sec}s"
    return {
        "words": words,
        "chars": chars,
        "chars_no_spaces": chars_no_sp,
        "lines": lines,
        "paragraphs": paragraphs,
        "reading_time": read_str,
    }


def run():
    """Interactive CLI workflow for [23] Document Compare & Text Polisher."""
    footer = f"Checked by {OPERATOR_NAME}"
    try:
        while True:
            clear_screen()
            display_banner("DOCUMENT COMPARE & TEXT POLISHER")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Compare Two Files (.txt / .md / .pdf / .docx){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Polish Broken PDF Copy-Paste Text File{RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            ch = prompt_input("Select mode [0-2]").strip()
            if ch in ("0", "back", "exit", "menu"):
                return
            try:
                if ch == "1":
                    pa = os.path.abspath(os.path.expanduser(prompt_input("Original file (A)").strip('"').strip("'")))
                    pb = os.path.abspath(os.path.expanduser(prompt_input("Revised file (B)").strip('"').strip("'")))
                    res = compare_texts(read_document_text(pa), read_document_text(pb), os.path.basename(pa), os.path.basename(pb))
                    render_card(
                        "[ DOCUMENT DIFF SUMMARY ]",
                        [
                            ("Similarity", f"{res['similarity_pct']}%", GREEN if res["identical"] else CYAN),
                            ("Added Lines", f"+{res['added_lines']}", GREEN),
                            ("Removed Lines", f"-{res['removed_lines']}", RED),
                        ],
                        CYAN,
                        footer=footer,
                    )
                    print(res["diff_text"][:3000])
                elif ch == "2":
                    p = os.path.abspath(os.path.expanduser(prompt_input("Text/PDF file to polish").strip('"').strip("'")))
                    cleaned = polish_text(read_document_text(p))
                    st = compute_text_stats(cleaned)
                    out_p = os.path.splitext(p)[0] + "_polished.txt"
                    with open(out_p, "w", encoding="utf-8") as fh:
                        fh.write(cleaned)
                    copy_to_clipboard(cleaned)
                    render_card(
                        "[ TEXT POLISHED ]",
                        [
                            ("Saved To", out_p, GREEN),
                            ("Words / Chars", f"{st['words']:,} words | {st['chars']:,} chars", CYAN),
                            ("Reading Time", st["reading_time"], WHITE),
                        ],
                        GREEN,
                        footer=footer,
                    )
            except Exception as exc:
                print(f"\n{RED}[!] Error: {exc}{RESET}\n")
            pause_and_return()
    except (KeyboardInterrupt, EOFError):
        print()
