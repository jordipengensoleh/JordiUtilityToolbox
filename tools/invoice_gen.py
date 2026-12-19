#!/usr/bin/env python3
"""
[24] Instant Invoice & Receipt (Kwitansi) PDF Generator
Creator: Jordi Si Kasep Soleh

Render clean, printable A4 PDF Invoices and Kwitansi receipts with optional company logo,
automatic numbering, itemized totals, discount, tax (PPN), Indonesian Terbilang wording,
and payment details using Pillow (zero heavy external PDF dependencies).
"""

import os
import time

try:
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

from tools.ui import (
    BOLD,
    CYAN,
    GREEN,
    OPERATOR_NAME,
    RED,
    RESET,
    WHITE,
    clear_screen,
    display_banner,
    format_bytes,
    get_downloads_dir,
    pause_and_return,
    prompt_input,
    render_card,
)


def _load_font(size, bold=False, mono=False):
    if mono:
        cands = [r"C:\Windows\Fonts\consolab.ttf" if bold else r"C:\Windows\Fonts\consola.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
    elif bold:
        cands = [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    else:
        cands = [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for fp in cands:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def format_money(amount, currency="IDR"):
    cur = (currency or "IDR").upper()
    if cur == "IDR":
        return f"Rp {amount:,.0f}".replace(",", ".")
    if cur == "USD":
        return f"$ {amount:,.2f}"
    return f"{cur} {amount:,.2f}"


def terbilang_id(n):
    """Convert non-negative integer into Indonesian Terbilang words for Kwitansi."""
    n = int(round(max(0, n)))
    words = ["", "Satu", "Dua", "Tiga", "Empat", "Lima", "Enam", "Tujuh", "Delapan", "Sembilan", "Sepuluh", "Sebelas"]
    if n == 0:
        return "Nol"
    if n < 12:
        return words[n]
    if n < 20:
        return f"{terbilang_id(n - 10)} Belas"
    if n < 100:
        return f"{terbilang_id(n // 10)} Puluh" + (f" {terbilang_id(n % 10)}" if n % 10 else "")
    if n < 200:
        return "Seratus" + (f" {terbilang_id(n - 100)}" if n > 100 else "")
    if n < 1000:
        return f"{terbilang_id(n // 100)} Ratus" + (f" {terbilang_id(n % 100)}" if n % 100 else "")
    if n < 2000:
        return "Seribu" + (f" {terbilang_id(n - 1000)}" if n > 1000 else "")
    if n < 1_000_000:
        return f"{terbilang_id(n // 1000)} Ribu" + (f" {terbilang_id(n % 1000)}" if n % 1000 else "")
    if n < 1_000_000_000:
        return f"{terbilang_id(n // 1_000_000)} Juta" + (f" {terbilang_id(n % 1_000_000)}" if n % 1_000_000 else "")
    return f"{terbilang_id(n // 1_000_000_000)} Miliar" + (f" {terbilang_id(n % 1_000_000_000)}" if n % 1_000_000_000 else "")


def render_invoice_image(data):
    """Render an A4 (1654x2339 @ 200 DPI) printable Invoice or Kwitansi as a Pillow RGB Image."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is required to generate Invoice/Kwitansi PDFs.")

    W, H = 1654, 2339
    im = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(im)

    doc_type = (data.get("doc_type") or "INVOICE").upper()
    doc_no = data.get("doc_no") or f"{'KWT' if doc_type == 'KWITANSI' else 'INV'}-{time.strftime('%Y%m%d-%H%M')}"
    date_str = data.get("date") or time.strftime("%Y-%m-%d")
    due_str = data.get("due_date") or "-"
    sender = data.get("sender") or "PT / Usaha Anda"
    sender_info = data.get("sender_info") or ""
    client = data.get("client") or "Nama Klien"
    client_info = data.get("client_info") or ""
    currency = (data.get("currency") or "IDR").upper()
    items = data.get("items") or []
    discount_pct = float(data.get("discount_pct") or 0.0)
    tax_pct = float(data.get("tax_pct") or 0.0)
    notes = data.get("notes") or ""
    logo_path = data.get("logo_path") or ""

    ink = (15, 23, 42)
    muted = (71, 85, 105)
    accent = (190, 18, 60)
    line_col = (203, 213, 225)
    head_bg = (241, 245, 249)

    f_h1 = _load_font(62, bold=True)
    f_h2 = _load_font(34, bold=True)
    f_b = _load_font(26, bold=True)
    f_reg = _load_font(25, bold=False)
    f_sm = _load_font(22, bold=False)
    f_mono = _load_font(24, bold=True, mono=True)

    M = 110
    y = 95

    # Top slim accent bar
    d.rectangle((0, 0, W, 18), fill=accent)

    # Header: Logo + Sender on left, Doc Title + Number on right
    left_x = M
    if logo_path and os.path.isfile(logo_path):
        try:
            with Image.open(logo_path) as lg:
                lg = lg.convert("RGBA")
                lg.thumbnail((130, 130), Image.Resampling.LANCZOS)
                im.paste(lg, (M, y), mask=lg.split()[-1])
                left_x = M + lg.width + 28
        except Exception:
            pass

    d.text((left_x, y + 6), sender[:42], font=f_h2, fill=ink)
    sy = y + 52
    for ln in sender_info.splitlines()[:3]:
        d.text((left_x, sy), ln[:55], font=f_sm, fill=muted)
        sy += 30

    # Right header: Document Type & Meta
    tb = d.textbbox((0, 0), doc_type, font=f_h1)
    d.text((W - M - (tb[2] - tb[0]), y), doc_type, font=f_h1, fill=accent)
    meta_lines = [
        f"No      : {doc_no}",
        f"Tanggal : {date_str}",
    ]
    if doc_type == "INVOICE" and due_str and due_str != "-":
        meta_lines.append(f"Jatuh Tempo : {due_str}")
    my = y + 80
    for ml in meta_lines:
        mb = d.textbbox((0, 0), ml, font=f_sm)
        d.text((W - M - (mb[2] - mb[0]), my), ml, font=f_sm, fill=muted)
        my += 30

    y = max(sy, my, y + 160) + 34
    d.line((M, y, W - M, y), fill=line_col, width=2)
    y += 32

    # Recipient Block
    rec_lbl = "TELAH DITERIMA DARI:" if doc_type == "KWITANSI" else "TAGIHAN UNTUK / BILL TO:"
    d.text((M, y), rec_lbl, font=f_sm, fill=muted)
    y += 32
    d.text((M, y), client[:56], font=f_h2, fill=ink)
    y += 46
    for ln in client_info.splitlines()[:3]:
        d.text((M, y), ln[:75], font=f_sm, fill=muted)
        y += 30
    y += 36

    # Itemized Table Header
    col_desc = M + 18
    col_qty = M + 840
    col_price = M + 1020
    col_tot = W - M - 18

    d.rectangle((M, y, W - M, y + 58), fill=head_bg, outline=line_col, width=1)
    d.text((col_desc, y + 14), "DESKRIPSI / ITEM", font=f_b, fill=ink)
    d.text((col_qty, y + 14), "QTY", font=f_b, fill=ink)
    d.text((col_price, y + 14), "HARGA SATUAN", font=f_b, fill=ink)
    htb = d.textbbox((0, 0), "SUBTOTAL", font=f_b)
    d.text((col_tot - (htb[2] - htb[0]), y + 14), "SUBTOTAL", font=f_b, fill=ink)
    y += 58

    subtotal = 0.0
    for idx, item in enumerate(items[:18]):
        desc = str(item.get("desc") or f"Item {idx + 1}")[:48]
        qty = float(item.get("qty") or 1)
        price = float(item.get("price") or 0)
        line_total = qty * price
        subtotal += line_total

        if idx % 2 == 1:
            d.rectangle((M, y, W - M, y + 54), fill=(249, 250, 252))
        d.text((col_desc, y + 13), desc, font=f_reg, fill=ink)
        qty_s = str(int(qty)) if qty.is_integer() else f"{qty:.2f}"
        d.text((col_qty, y + 13), qty_s, font=f_reg, fill=ink)
        d.text((col_price, y + 13), format_money(price, currency), font=f_reg, fill=ink)
        lt_s = format_money(line_total, currency)
        lb = d.textbbox((0, 0), lt_s, font=f_reg)
        d.text((col_tot - (lb[2] - lb[0]), y + 13), lt_s, font=f_reg, fill=ink)
        y += 54
        d.line((M, y, W - M, y), fill=(226, 232, 240), width=1)

    y += 30
    disc_amt = subtotal * (discount_pct / 100.0)
    after_disc = max(0.0, subtotal - disc_amt)
    tax_amt = after_disc * (tax_pct / 100.0)
    grand_total = after_disc + tax_amt

    # Totals Summary Block (right aligned)
    sum_x = M + 840
    summary_rows = [("Subtotal", format_money(subtotal, currency), False)]
    if discount_pct > 0:
        summary_rows.append((f"Diskon ({discount_pct:g}%)", f"- {format_money(disc_amt, currency)}", False))
    if tax_pct > 0:
        summary_rows.append((f"PPN / Pajak ({tax_pct:g}%)", format_money(tax_amt, currency), False))

    for lbl, val, _ in summary_rows:
        d.text((sum_x, y), lbl, font=f_reg, fill=muted)
        vb = d.textbbox((0, 0), val, font=f_reg)
        d.text((col_tot - (vb[2] - vb[0]), y), val, font=f_reg, fill=ink)
        y += 40

    y += 8
    d.rectangle((sum_x - 16, y, W - M, y + 66), fill=accent)
    d.text((sum_x + 4, y + 16), "TOTAL", font=f_h2, fill=(255, 255, 255))
    gt_s = format_money(grand_total, currency)
    gb = d.textbbox((0, 0), gt_s, font=f_h2)
    d.text((col_tot - (gb[2] - gb[0]), y + 16), gt_s, font=f_h2, fill=(255, 255, 255))
    y += 96

    # Terbilang box (IDR)
    if currency == "IDR":
        terb = f"Terbilang: {terbilang_id(grand_total)} Rupiah"
        d.rectangle((M, y, W - M, y + 62), fill=head_bg, outline=line_col, width=1)
        d.text((M + 20, y + 17), terb[:82], font=f_b, fill=ink)
        y += 88

    # Payment Notes
    if notes.strip():
        d.text((M, y), "CATATAN & INFO PEMBAYARAN:", font=f_sm, fill=muted)
        y += 32
        for ln in notes.splitlines()[:6]:
            d.text((M, y), ln[:90], font=f_reg, fill=ink)
            y += 34

    # Signature Line at bottom right
    sig_y = H - 290
    d.text((W - M - 340, sig_y), f"{date_str}", font=f_sm, fill=muted)
    d.line((W - M - 340, sig_y + 135, W - M, sig_y + 135), fill=ink, width=2)
    d.text((W - M - 340, sig_y + 148), sender[:32], font=f_b, fill=ink)

    # Clean footer line
    d.line((M, H - 90, W - M, H - 90), fill=line_col, width=1)
    d.text((M, H - 72), f"Generated with JORDI Toolbox | {doc_no}", font=f_mono, fill=muted)

    return im, {
        "doc_no": doc_no,
        "subtotal": subtotal,
        "discount": disc_amt,
        "tax": tax_amt,
        "grand_total": grand_total,
    }


def generate_invoice_pdf(data, out_pdf_path=None):
    """Render and save a clean A4 Invoice or Kwitansi PDF."""
    im, calc = render_invoice_image(data)
    if not out_pdf_path:
        safe_no = "".join(c if c.isalnum() or c in "-_" else "_" for c in calc["doc_no"])
        out_pdf_path = os.path.join(get_downloads_dir(), f"{safe_no}.pdf")
    os.makedirs(os.path.dirname(os.path.abspath(out_pdf_path)), exist_ok=True)
    im.save(out_pdf_path, "PDF", resolution=200.0)
    calc["out_path"] = out_pdf_path
    calc["size"] = os.path.getsize(out_pdf_path)
    return im, calc


def run():
    """Interactive CLI workflow for [24] Invoice & Kwitansi PDF Generator."""
    footer = f"Generated by {OPERATOR_NAME}"
    try:
        clear_screen()
        display_banner("INVOICE & KWITANSI PDF GENERATOR")
        doc_type = (prompt_input("Type (INVOICE / KWITANSI) [INVOICE]").strip() or "INVOICE").upper()
        sender = prompt_input("Your Name / Company").strip() or OPERATOR_NAME
        client = prompt_input("Client Name").strip() or "Client"
        items = []
        while True:
            desc = prompt_input("Item description (blank to finish)").strip()
            if not desc:
                break
            qty = float(prompt_input("Qty [1]").strip() or "1")
            price = float(prompt_input("Unit price (IDR)").strip() or "0")
            items.append({"desc": desc, "qty": qty, "price": price})
        if not items:
            print(f"{RED}[!] No items entered.{RESET}\n")
            pause_and_return()
            return
        tax = float(prompt_input("Tax / PPN % [0]").strip() or "0")
        notes = prompt_input("Payment notes (Bank / Account)").strip()
        _, res = generate_invoice_pdf({
            "doc_type": doc_type,
            "sender": sender,
            "client": client,
            "items": items,
            "tax_pct": tax,
            "notes": notes,
        })
        render_card(
            f"[ {doc_type} PDF READY ]",
            [
                ("File", res["out_path"], GREEN),
                ("Grand Total", format_money(res["grand_total"], "IDR"), CYAN),
                ("Size", format_bytes(res["size"]), WHITE),
            ],
            GREEN,
            footer=footer,
        )
        pause_and_return()
    except (KeyboardInterrupt, EOFError):
        print()
