#!/usr/bin/env python3
"""
[22] PDF e-Sign & Office Stamp Module
Creator: Jordi Si Kasep Soleh

Overlay a transparent PNG signature or crisp Office Stamp (LUNAS, APPROVED, DRAFT,
CONFIDENTIAL, URGENT, or custom text) onto selected pages of any PDF while preserving
original PDF vector text and crispness via pypdf SMask image overlays.
"""

import io
import os
import zlib

try:
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

try:
    import pypdf  # type: ignore

    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

from tools.pdf_pro import parse_page_ranges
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

STAMP_PRESETS = {
    "LUNAS": ("#15803d", "LUNAS"),
    "APPROVED": ("#15803d", "APPROVED"),
    "DRAFT": ("#b45309", "DRAFT"),
    "CONFIDENTIAL": ("#c81e3d", "CONFIDENTIAL"),
    "URGENT": ("#c81e3d", "URGENT"),
    "COPY": ("#0369a1", "COPY"),
}

POSITION_CHOICES = ["bottom-right", "bottom-left", "top-right", "top-left", "center"]


def _load_font(size, bold=True):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/system/fonts/Roboto-Bold.ttf",
    ]
    for fp in candidates:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _hex_to_rgb(hex_str, fallback=(200, 30, 61)):
    s = str(hex_str or "").strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            pass
    return fallback


def create_office_stamp_image(text, color_hex="#c81e3d", subtext="", angle=14, opacity=82):
    """Render a crisp double-bordered transparent PNG office stamp."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is required to render office stamps.")

    label = (text or "APPROVED").strip().upper()[:26]
    sub = (subtext or "").strip()[:32]
    rgb = _hex_to_rgb(color_hex)
    alpha_val = max(25, min(255, int(255 * (opacity / 100.0))))

    font_main = _load_font(56, bold=True)
    font_sub = _load_font(22, bold=False)

    dummy = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dummy)
    b1 = dd.textbbox((0, 0), label, font=font_main)
    tw, th = b1[2] - b1[0], b1[3] - b1[1]
    sw, sh = 0, 0
    if sub:
        b2 = dd.textbbox((0, 0), sub, font=font_sub)
        sw, sh = b2[2] - b2[0], b2[3] - b2[1]

    pad_x, pad_y = 42, 26
    box_w = max(tw, sw) + pad_x * 2
    box_h = th + (sh + 12 if sub else 0) + pad_y * 2

    im = Image.new("RGBA", (box_w + 20, box_h + 20), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    col = (*rgb, alpha_val)

    # Outer thick stamp border + inner crisp hairline
    draw.rounded_rectangle((10, 10, box_w + 10, box_h + 10), radius=12, outline=col, width=7)
    draw.rounded_rectangle((20, 20, box_w, box_h), radius=7, outline=col, width=2)

    tx = 10 + (box_w - tw) // 2 - b1[0]
    ty = 10 + pad_y - b1[1]
    draw.text((tx, ty), label, font=font_main, fill=col)

    if sub:
        sx = 10 + (box_w - sw) // 2 - b2[0]
        sy = 10 + pad_y + th + 12 - b2[1]
        draw.text((sx, sy), sub, font=font_sub, fill=col)

    if angle:
        im = im.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    return im


def load_signature_image(sig_path, opacity=100, strip_white_bg=True):
    """Load a PNG/JPG signature image, optionally converting pure-white paper background to transparent."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is required to process signature images.")
    with Image.open(sig_path) as raw:
        rgba = raw.convert("RGBA")
        rgba.load()

    if strip_white_bg:
        # Turn bright near-white background pixels transparent cleanly
        px = rgba.getdata()
        new_px = []
        has_existing_alpha = any(a < 250 for _, _, _, a in list(px)[:500])
        if not has_existing_alpha:
            for r, g, b, a in px:
                if r > 235 and g > 235 and b > 235:
                    new_px.append((r, g, b, 0))
                else:
                    new_px.append((r, g, b, a))
            rgba.putdata(new_px)

    if opacity < 100:
        factor = max(0.1, min(1.0, opacity / 100.0))
        r_ch, g_ch, b_ch, a_ch = rgba.split()
        a_ch = a_ch.point(lambda v: int(v * factor))
        rgba = Image.merge("RGBA", (r_ch, g_ch, b_ch, a_ch))

    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    return rgba


def _build_rgba_overlay_pdf_bytes(rgba_img, page_w, page_h, x_pt, y_pt, draw_w, draw_h):
    """
    Build a minimal, standards-compliant single-page PDF 1.4 overlay containing an RGBA image
    with true alpha transparency (/SMask), ready for pypdf `page.merge_page(...)`.
    """
    rgba = rgba_img.convert("RGBA")
    img_w, img_h = rgba.size
    rgb_bytes = zlib.compress(rgba.convert("RGB").tobytes(), level=6)
    alpha_bytes = zlib.compress(rgba.split()[-1].tobytes(), level=6)

    content = f"q\n{draw_w:.2f} 0 0 {draw_h:.2f} {x_pt:.2f} {y_pt:.2f} cm\n/Im0 Do\nQ\n".encode("ascii")

    objs = []
    # 1: Catalog
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    # 2: Pages
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    # 3: Page
    objs.append(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w:.2f} {page_h:.2f}] "
        f"/Resources << /XObject << /Im0 5 0 R >> >> /Contents 4 0 R >>".encode("ascii")
    )
    # 4: Content stream
    objs.append(
        f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"\nendstream"
    )
    # 5: Main RGB Image XObject referencing Soft Mask 6 0 R
    objs.append(
        f"<< /Type /XObject /Subtype /Image /Width {img_w} /Height {img_h} "
        f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode "
        f"/SMask 6 0 R /Length {len(rgb_bytes)} >>\nstream\n".encode("ascii")
        + rgb_bytes
        + b"\nendstream"
    )
    # 6: Alpha Soft Mask
    objs.append(
        f"<< /Type /XObject /Subtype /Image /Width {img_w} /Height {img_h} "
        f"/ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode "
        f"/Length {len(alpha_bytes)} >>\nstream\n".encode("ascii")
        + alpha_bytes
        + b"\nendstream"
    )

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, body in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{idx} 0 obj\n".encode("ascii"))
        out.write(body)
        out.write(b"\nendobj\n")

    xref_pos = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    out.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.write(f"{off:010d} 00000 n \n".encode("ascii"))
    out.write(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return out.getvalue()


def _resolve_target_pages(page_spec, total_pages):
    spec = (page_spec or "last").strip().lower()
    if spec in ("all", "*"):
        return list(range(total_pages))
    if spec == "first":
        return [0]
    if spec == "last":
        return [max(0, total_pages - 1)]
    return parse_page_ranges(spec, total_pages)


def apply_overlay_to_pdf(
    pdf_path,
    overlay_rgba,
    dst_path=None,
    page_spec="last",
    position="bottom-right",
    width_ratio=0.26,
    margin_pt=36.0,
):
    """Stamp an RGBA Pillow image onto chosen pages of a PDF while preserving vector text."""
    if not HAS_PYPDF or not HAS_PILLOW:
        raise RuntimeError("Both pypdf and Pillow are required for PDF stamping.")
    if not os.path.isfile(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    reader = pypdf.PdfReader(pdf_path)
    total = len(reader.pages)
    if total == 0:
        raise ValueError("PDF has 0 pages.")

    target_indices = set(_resolve_target_pages(page_spec, total))
    writer = pypdf.PdfWriter()

    iw, ih = overlay_rgba.size
    aspect = ih / float(max(1, iw))

    for idx, page in enumerate(reader.pages):
        attached = writer.add_page(page)
        if idx in target_indices:
            pw = float(attached.mediabox.width)
            ph = float(attached.mediabox.height)
            draw_w = max(48.0, min(pw - 2 * margin_pt, pw * max(0.08, min(0.75, width_ratio))))
            draw_h = draw_w * aspect
            if draw_h > ph - 2 * margin_pt:
                draw_h = ph - 2 * margin_pt
                draw_w = draw_h / max(0.01, aspect)

            pos = position.lower()
            if pos == "bottom-right":
                x_pt, y_pt = pw - draw_w - margin_pt, margin_pt
            elif pos == "bottom-left":
                x_pt, y_pt = margin_pt, margin_pt
            elif pos == "top-right":
                x_pt, y_pt = pw - draw_w - margin_pt, ph - draw_h - margin_pt
            elif pos == "top-left":
                x_pt, y_pt = margin_pt, ph - draw_h - margin_pt
            else:  # center
                x_pt, y_pt = (pw - draw_w) / 2.0, (ph - draw_h) / 2.0

            ov_bytes = _build_rgba_overlay_pdf_bytes(overlay_rgba, pw, ph, x_pt, y_pt, draw_w, draw_h)
            ov_page = pypdf.PdfReader(io.BytesIO(ov_bytes)).pages[0]
            attached.merge_page(ov_page)

    if not dst_path:
        base, _ = os.path.splitext(pdf_path)
        dst_path = f"{base}_signed.pdf"
    with open(dst_path, "wb") as fh:
        writer.write(fh)

    return {
        "out_path": dst_path,
        "pages_stamped": len(target_indices),
        "total_pages": total,
        "size": os.path.getsize(dst_path),
    }


def run():
    """Interactive CLI workflow for [22] PDF e-Sign & Office Stamp."""
    footer = f"Stamped by {OPERATOR_NAME}"
    try:
        while True:
            clear_screen()
            display_banner("PDF E-SIGN & OFFICE STAMP")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Apply Office Stamp (LUNAS / APPROVED / DRAFT / CONFIDENTIAL / Custom){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Overlay Signature Image (.PNG / .JPG){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            ch = prompt_input("Select mode [0-2]").strip()
            if ch in ("0", "back", "exit", "menu"):
                return
            try:
                pdf_p = os.path.abspath(os.path.expanduser(prompt_input("Target PDF file").strip('"').strip("'")))
                pages = prompt_input("Pages (last / first / all / 1-3) [default: last]").strip() or "last"
                pos = prompt_input("Position (bottom-right / bottom-left / top-right / center) [bottom-right]").strip() or "bottom-right"
                if ch == "1":
                    txt = prompt_input("Stamp text (LUNAS / APPROVED / DRAFT / Custom)").strip() or "APPROVED"
                    col = STAMP_PRESETS.get(txt.upper(), ("#c81e3d", txt))[0]
                    ov = create_office_stamp_image(txt, color_hex=col)
                else:
                    sig_p = os.path.abspath(os.path.expanduser(prompt_input("Signature PNG/JPG path").strip('"').strip("'")))
                    ov = load_signature_image(sig_p)
                r = apply_overlay_to_pdf(pdf_p, ov, page_spec=pages, position=pos)
                render_card("[ PDF STAMPED ]", [("Output", r["out_path"], GREEN), ("Pages Stamped", f"{r['pages_stamped']}/{r['total_pages']}", CYAN), ("Size", format_bytes(r["size"]), WHITE)], GREEN, footer=footer)
            except Exception as exc:
                print(f"\n{RED}[!] Error: {exc}{RESET}\n")
            pause_and_return()
    except (KeyboardInterrupt, EOFError):
        print()
