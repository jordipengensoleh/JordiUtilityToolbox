#!/usr/bin/env python3
"""
[19] Creator Extras: Auto Pasfoto & Background Remover (Red/Blue/White/Transparent)
     and YouTube Subtitle / Transcript & Chapters Extractor
Created By: Jordi Si Kasep Soleh

Uses Pillow + optional AI `rembg` for portrait background removal (with a fast
built-in Pillow studio-edge flood-fill fallback) and `yt-dlp` for subtitles/chapters.
"""

from collections import deque
import io
import os
import re
import sys
import threading
import time

try:
    from PIL import Image, ImageFilter, ImageOps  # type: ignore

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

try:
    import cv2  # type: ignore
    import numpy as np  # type: ignore

    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

try:
    import rembg  # type: ignore

    HAS_REMBG = True
except ImportError:
    HAS_REMBG = False

from tools.media_compressor import compress_image_to_target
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
    format_duration,
    get_app_dir,
    get_downloads_dir,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    render_table,
)

_PPHUMANSEG_NET = None
_PPHUMANSEG_LOCK = threading.Lock()
_PPHUMANSEG_MODEL_NAME = "human_segmentation_pphumanseg_2023mar.onnx"


def _find_onnx_model():
    """Locate bundled PP-HumanSeg ONNX portrait segmentation model."""
    candidates = [
        os.path.join(get_app_dir(), "assets", _PPHUMANSEG_MODEL_NAME),
        os.path.join(getattr(sys, "_MEIPASS", ""), "assets", _PPHUMANSEG_MODEL_NAME),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", _PPHUMANSEG_MODEL_NAME),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return None


def _get_pphumanseg_net():
    """Load and cache the official OpenCV Zoo PP-HumanSeg ONNX model (Unicode-path safe)."""
    global _PPHUMANSEG_NET
    if not HAS_OPENCV:
        return None
    if _PPHUMANSEG_NET is not None:
        return _PPHUMANSEG_NET
    model_path = _find_onnx_model()
    if not model_path:
        return None
    try:
        raw_arr = np.fromfile(model_path, dtype=np.uint8)
        _PPHUMANSEG_NET = cv2.dnn.readNetFromONNX(raw_arr)
        return _PPHUMANSEG_NET
    except Exception:
        try:
            _PPHUMANSEG_NET = cv2.dnn.readNet(model_path)
            return _PPHUMANSEG_NET
        except Exception:
            return None


def get_active_bg_engine_label():
    """Return human-readable label of the active background removal engine."""
    if HAS_REMBG:
        return "AI Portrait Cutout (rembg)"
    if HAS_OPENCV and _find_onnx_model():
        return "AI Portrait Cutout (PP-HumanSeg + OpenCV)"
    if HAS_OPENCV:
        return "OpenCV Smart GrabCut"
    return "Studio Cutout (Pillow Fallback)"

PASFOTO_SIZES = {
    "3x4": (354, 472),   # 3x4 cm @ 300 DPI
    "4x6": (472, 709),   # 4x6 cm @ 300 DPI
    "2x3": (236, 354),   # 2x3 cm @ 300 DPI
}

BG_PRESETS = {
    "red": ("Merah Pasfoto", (219, 21, 20)),
    "blue": ("Biru Pasfoto", (11, 99, 206)),
    "white": ("Putih Bersih", (255, 255, 255)),
    "transparent": ("Transparan (.PNG)", None),
}


def _clean_path(raw):
    return os.path.abspath(os.path.expanduser(raw.strip().strip('"').strip("'")))


def _parse_hex_rgb(hex_str, fallback=(219, 21, 20)):
    s = str(hex_str).strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    return fallback


# ==============================================================================
# [1] AUTO PASFOTO & BACKGROUND REMOVER
# ==============================================================================
def _ai_pphumanseg_remove_background(pil_img):
    """
    Studio-grade offline AI human portrait segmentation powered by OpenCV Zoo's
    PP-HumanSeg V2 ONNX neural network. Accurately preserves faces, skin tones,
    hijab/hair, glasses, hands, and shoulders on ANY indoor/outdoor background.
    """
    net = _get_pphumanseg_net()
    if net is None:
        return None

    rgb = np.array(pil_img.convert("RGB"), dtype=np.uint8)
    h, w = rgb.shape[:2]

    # Official PP-HumanSeg preprocessing: RGB 192x192 normalized to [-1, 1]
    resized = cv2.resize(rgb, (192, 192), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    resized = (resized - 0.5) / 0.5
    blob = cv2.dnn.blobFromImage(resized)
    with _PPHUMANSEG_LOCK:
        net.setInput(blob)
        out = net.forward()  # shape: (1, 2, 192, 192), channel 1 = human foreground probability

    fg_prob_small = out[0, 1].astype(np.float32)
    fg_prob = cv2.resize(fg_prob_small, (w, h), interpolation=cv2.INTER_CUBIC)
    fg_prob = np.clip(fg_prob, 0.0, 1.0)

    # Check if a human subject was actually detected (at least 4% of image area)
    binary = (fg_prob >= 0.45).astype(np.uint8)
    fg_ratio = float(binary.mean())
    if fg_ratio < 0.04 or fg_ratio > 0.995:
        return None

    # Keep only the main person component + fill ALL interior holes (prevents ANY face/clothing pinhole!)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if num_labels > 1:
        largest_lbl = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        main_mask = (labels == largest_lbl).astype(np.uint8) * 255
    else:
        main_mask = binary * 255

    # Fill exterior contours so interior holes inside face/clothes/hands become 100% solid foreground
    contours, _ = cv2.findContours(main_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    solid_mask = np.zeros((h, w), dtype=np.uint8)
    if contours:
        cv2.drawContours(solid_mask, contours, -1, 255, thickness=cv2.FILLED)
    else:
        solid_mask = main_mask

    # Smooth soft alpha transition around the person boundary while keeping interior 100% opaque
    k_erode = max(3, int(min(w, h) * 0.008) | 1)
    k_dilate = max(5, int(min(w, h) * 0.014) | 1)
    ker_e = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_erode, k_erode))
    ker_d = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_dilate, k_dilate))

    sure_fg = cv2.erode(solid_mask, ker_e, iterations=1)
    near_edge = cv2.dilate(solid_mask, ker_d, iterations=1)

    soft_prob = np.clip((fg_prob - 0.32) / 0.36, 0.0, 1.0)
    alpha = np.where(sure_fg > 0, 1.0, np.where(near_edge > 0, soft_prob, 0.0)).astype(np.float32)

    # Gentle feathering proportional to resolution for crisp studio edges
    blur_k = max(3, int(min(w, h) * 0.004) | 1)
    if blur_k >= 3:
        alpha = cv2.GaussianBlur(alpha, (blur_k, blur_k), 0)
        # Keep core interior strictly opaque
        alpha = np.where(sure_fg > 0, np.maximum(alpha, 0.995), alpha)

    alpha_u8 = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    rgba = np.dstack([rgb, alpha_u8])
    return Image.fromarray(rgba, mode="RGBA")


def _opencv_grabcut_remove_background(pil_img):
    """
    OpenCV GrabCut portrait/object fallback with center-foreground protection
    and interior hole filling (used if non-human subject or ONNX unavailable).
    """
    rgb = np.array(pil_img.convert("RGB"), dtype=np.uint8)
    h, w = rgb.shape[:2]
    # Run GrabCut at capped 640px for snappy speed, then upsample smoothly
    scale = min(1.0, 640.0 / float(max(w, h)))
    sw, sh = max(32, int(w * scale)), max(32, int(h * scale))
    small_bgr = cv2.cvtColor(cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)

    mask = np.full((sh, sw), cv2.GC_PR_BGD, dtype=np.uint8)
    # Outer top & side strips are Definite Background
    bw = max(2, int(sw * 0.05))
    bh = max(2, int(sh * 0.04))
    mask[:bh, :] = cv2.GC_BGD
    mask[: int(sh * 0.7), :bw] = cv2.GC_BGD
    mask[: int(sh * 0.7), sw - bw :] = cv2.GC_BGD

    # Central portrait silhouette: probable foreground + inner core definite foreground
    cv2.ellipse(mask, (sw // 2, int(sh * 0.52)), (int(sw * 0.34), int(sh * 0.44)), 0, 0, 360, int(cv2.GC_PR_FGD), -1)
    cv2.ellipse(mask, (sw // 2, int(sh * 0.48)), (int(sw * 0.16), int(sh * 0.24)), 0, 0, 360, int(cv2.GC_FGD), -1)

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(small_bgr, mask, None, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_MASK)

    fg_bin = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    contours, _ = cv2.findContours(fg_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    solid = np.zeros((sh, sw), dtype=np.uint8)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        cv2.drawContours(solid, [largest], -1, 255, thickness=cv2.FILLED)
    else:
        solid = fg_bin

    alpha_u8 = cv2.resize(solid, (w, h), interpolation=cv2.INTER_LINEAR)
    blur_k = max(3, int(min(w, h) * 0.005) | 1)
    alpha_u8 = cv2.GaussianBlur(alpha_u8, (blur_k, blur_k), 0)
    rgba = np.dstack([rgb, alpha_u8])
    return Image.fromarray(rgba, mode="RGBA")


def _flood_remove_background(pil_img, tolerance=28):
    """
    Zero-dependency Pillow fallback (e.g. Android Termux without OpenCV).
    Seeds ONLY top/upper-side corners and protects the portrait center ellipse so faces
    cannot turn background-colored even on cream/beige walls.
    """
    rgba = pil_img.convert("RGBA")
    w, h = rgba.size
    pixels = rgba.load()

    # Sample ONLY top corners (avoid lower body/shoulders!)
    sample_pts = [(0, 0), (w - 1, 0), (max(0, w // 12), 0), (min(w - 1, w - w // 12), 0)]
    refs = [pixels[x, y][:3] for x, y in sample_pts]
    tol_sq = (tolerance * tolerance) * 3

    cx_p, cy_p = w * 0.5, h * 0.54
    rx_p, ry_p = max(1.0, w * 0.24), max(1.0, h * 0.34)

    def _in_protected_core(x, y):
        dx = (x - cx_p) / rx_p
        dy = (y - cy_p) / ry_p
        return (dx * dx + dy * dy) <= 1.0

    def _matches_bg(rgb):
        r, g, b = rgb
        for rr, rg, rb in refs:
            dr, dg, db = r - rr, g - rg, b - rb
            if (dr * dr + dg * dg + db * db) <= tol_sq:
                return True
        return False

    visited = bytearray(w * h)
    mask = Image.new("L", (w, h), 255)
    mask_px = mask.load()

    queue = deque()
    for x in range(w):
        if _matches_bg(pixels[x, 0][:3]):
            visited[x] = 1
            queue.append((x, 0))
    for y in range(int(h * 0.72)):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and _matches_bg(pixels[x, y][:3]):
                visited[idx] = 1
                queue.append((x, y))

    while queue:
        cx, cy = queue.popleft()
        mask_px[cx, cy] = 0
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx] and not _in_protected_core(nx, ny) and _matches_bg(pixels[nx, ny][:3]):
                    visited[idx] = 1
                    queue.append((nx, ny))

    smooth_alpha = mask.filter(ImageFilter.GaussianBlur(radius=1.0))
    rgba.putalpha(smooth_alpha)
    return rgba


def remove_background(pil_img, tolerance=32, prefer_ai=True):
    """Remove background using best available engine: rembg -> OpenCV PP-HumanSeg AI -> OpenCV GrabCut -> Pillow."""
    if prefer_ai and HAS_REMBG:
        buf = io.BytesIO()
        pil_img.save(buf, format="PNG")
        out_bytes = rembg.remove(buf.getvalue())
        return Image.open(io.BytesIO(out_bytes)).convert("RGBA"), "AI (rembg)"

    if prefer_ai and HAS_OPENCV:
        ai_cut = _ai_pphumanseg_remove_background(pil_img)
        if ai_cut is not None:
            return ai_cut, "AI Portrait (PP-HumanSeg + OpenCV)"
        return _opencv_grabcut_remove_background(pil_img), "OpenCV Smart GrabCut"

    return _flood_remove_background(pil_img, tolerance=tolerance), f"Studio Cutout (Pillow Tol {tolerance})"


def _smart_portrait_crop(img, target_w, target_h):
    """Crop & resize to exact Pasfoto ratio keeping upper-center framing (headroom friendly)."""
    src_w, src_h = img.size
    target_ratio = target_w / float(target_h)
    src_ratio = src_w / float(src_h)

    if src_ratio > target_ratio:
        # Too wide -> crop horizontally centered
        new_w = int(src_h * target_ratio)
        left = (src_w - new_w) // 2
        box = (left, 0, left + new_w, src_h)
    else:
        # Too tall -> crop vertically biased toward top (20% top margin to keep face/head)
        new_h = int(src_w / target_ratio)
        top = int((src_h - new_h) * 0.22)
        box = (0, top, src_w, top + new_h)

    cropped = img.crop(box)
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)


def create_pasfoto(src_path, dst_path, bg_rgb=None, size_key=None, tolerance=38):
    """
    Create a background-replaced or transparent portrait / Pasfoto.
    bg_rgb: (R, G, B) tuple or None for transparent PNG.
    size_key: '3x4' | '4x6' | '2x3' | None (keep original dimensions).
    """
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")

    with Image.open(src_path) as raw:
        img = ImageOps.exif_transpose(raw)
        img.load()

    cutout, engine = remove_background(img, tolerance=tolerance, prefer_ai=True)

    if size_key in PASFOTO_SIZES:
        tw, th = PASFOTO_SIZES[size_key]
        cutout = _smart_portrait_crop(cutout, tw, th)

    if bg_rgb is None:
        cutout.save(dst_path, format="PNG", optimize=True)
    else:
        canvas = Image.new("RGB", cutout.size, bg_rgb)
        canvas.paste(cutout, mask=cutout.split()[-1])
        ext = os.path.splitext(dst_path)[1].lower()
        if ext == ".png":
            canvas.save(dst_path, format="PNG", optimize=True)
        else:
            canvas.save(dst_path, format="JPEG", quality=95, optimize=True)

    return engine, cutout.size, os.path.getsize(dst_path)


def _pasfoto_ui():
    if not HAS_PILLOW:
        print(f"{YELLOW}[!] Pillow is required. Install via Menu [D].{RESET}\n")
        pause_and_return()
        return

    clear_screen()
    display_banner("CREATOR EXTRAS :: AUTO PASFOTO & BG REMOVER")
    engine_status = f"{GREEN}{get_active_bg_engine_label()} READY!{RESET}"
    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Active Engine:{RESET} {engine_status}\n")

    raw = prompt_input("Portrait photo path (0 to cancel)")
    if not raw or raw == "0":
        return
    src = _clean_path(raw)
    if not os.path.isfile(src):
        print(f"{RED}[!] File not found.{RESET}\n")
        pause_and_return()
        return

    print(
        f"\n{CYAN}[*]{RESET} {WHITE}Choose New Background:{RESET}\n"
        f"  {RED}[1]{RESET} Merah Pasfoto (#DB1514)   {RED}[2]{RESET} Biru Pasfoto (#0B63CE)\n"
        f"  {RED}[3]{RESET} Putih Bersih (#FFFFFF)    {RED}[4]{RESET} Transparan (.PNG)\n"
        f"  {RED}[5]{RESET} Custom #HEX Color"
    )
    bc = prompt_input("Background [1-5, default=1]").strip() or "1"
    if bc == "1":
        bg_label, bg_rgb = BG_PRESETS["red"]
    elif bc == "2":
        bg_label, bg_rgb = BG_PRESETS["blue"]
    elif bc == "3":
        bg_label, bg_rgb = BG_PRESETS["white"]
    elif bc == "4":
        bg_label, bg_rgb = BG_PRESETS["transparent"]
    else:
        hx = prompt_input("Enter background #HEX (e.g. #DB1514)") or "#DB1514"
        bg_rgb = _parse_hex_rgb(hx)
        bg_label = f"Custom ({hx})"

    print(
        f"\n{CYAN}[*]{RESET} {WHITE}Pasfoto Crop Size (300 DPI):{RESET}\n"
        f"  {RED}[1]{RESET} 3x4 cm (354x472)   {RED}[2]{RESET} 4x6 cm (472x709)   "
        f"{RED}[3]{RESET} 2x3 cm (236x354)   {RED}[4]{RESET} Keep Original Size"
    )
    sc = prompt_input("Size [1-4, default=1]").strip() or "1"
    size_key = {"1": "3x4", "2": "4x6", "3": "2x3", "4": None}.get(sc, "3x4")

    tol = 38
    if not HAS_REMBG:
        t_raw = prompt_input("Background tolerance 15-80 [default=38, higher=more aggressive]").strip()
        if t_raw.isdigit() and 15 <= int(t_raw) <= 80:
            tol = int(t_raw)

    stem, _ = os.path.splitext(src)
    ext = ".png" if bg_rgb is None else ".jpg"
    tag = size_key or "cutout"
    dst = f"{stem}_pasfoto_{tag}{ext}"

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Processing portrait background...{RESET}")
    try:
        engine, dims, sz = create_pasfoto(src, dst, bg_rgb=bg_rgb, size_key=size_key, tolerance=tol)
        render_card(
            "[ PASFOTO / CUTOUT CREATED ]",
            [
                ("Saved To", dst, f"{GREEN}{BOLD}"),
                ("Engine", engine, CYAN),
                ("Background", bg_label, WHITE),
                ("Resolution", f"{dims[0]}x{dims[1]} px", WHITE),
                ("File Size", format_bytes(sz), GREEN),
            ],
            GREEN,
        )
        if sz > 200 * 1024 and prompt_yes_no("Auto-compress this pasfoto to <= 200KB (CPNS/Upload ready)?", default=False):
            res = compress_image_to_target(dst, os.path.dirname(dst), 200 * 1024, suffix="_200kb")
            print(
                f"{GREEN}{BOLD}[+]{RESET} {WHITE}Compressed:{RESET} {CYAN}{res['out_path']}{RESET} "
                f"({format_bytes(res['new_size'])})\n"
            )
    except Exception as exc:
        print(f"{RED}[!] Processing failed: {exc}{RESET}\n")
    pause_and_return()


# ==============================================================================
# [2] YOUTUBE SUBTITLE / TRANSCRIPT & CHAPTERS EXTRACTOR
# ==============================================================================
def clean_vtt_to_text(vtt_content):
    """Convert raw VTT/SRT subtitle content into clean, de-duplicated plain-text transcript."""
    lines = []
    seen_recent = ""
    for raw in vtt_content.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE", "STYLE")):
            continue
        if re.fullmatch(r"\d+", line):
            continue
        if "-->" in line:
            continue
        # Strip inline VTT/HTML tags like <00:00:01.200><c>...</c>
        line = re.sub(r"<[^>]+>", "", line)
        line = re.sub(r"&nbsp;", " ", line)
        line = " ".join(line.split())
        if not line or line == seen_recent:
            continue
        lines.append(line)
        seen_recent = line
    return "\n".join(lines)


def _yt_subtitle_ui():
    clear_screen()
    display_banner("CREATOR EXTRAS :: YT SUBTITLE & CHAPTERS")
    try:
        import yt_dlp  # type: ignore
    except ImportError:
        print(f"{YELLOW}[!] 'yt-dlp' is required. Install via Menu [D].{RESET}\n")
        pause_and_return()
        return

    url = prompt_input("Paste YouTube / Video URL (0 to cancel)")
    if not url or url == "0":
        return

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Fetching video metadata, subtitles & chapters...{RESET}")
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True}) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        print(f"{RED}[!] Failed to fetch video info: {exc}{RESET}\n")
        pause_and_return()
        return

    title = info.get("title") or "video"
    safe_title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title)[:50].strip() or "video"
    chapters = info.get("chapters") or []
    subs = info.get("subtitles") or {}
    auto_subs = info.get("automatic_captions") or {}

    avail_manual = sorted(subs.keys())[:10]
    avail_auto = [k for k in ("id", "en", "en-orig", "ja", "ko") if k in auto_subs]

    render_card(
        "[ VIDEO METADATA ]",
        [
            ("Title", title, WHITE),
            ("Duration", format_duration(info.get("duration") or 0), CYAN),
            ("Chapters", f"{len(chapters)} chapters found" if chapters else "None", GREEN if chapters else YELLOW),
            ("Manual Subs", ", ".join(avail_manual) or "None", CYAN),
            ("Auto Captions", ", ".join(avail_auto) or (f"{len(auto_subs)} langs" if auto_subs else "None"), WHITE),
        ],
        CYAN,
    )

    out_dir = os.path.join(get_downloads_dir(), "jordi_transcripts")
    os.makedirs(out_dir, exist_ok=True)

    # Save chapters if present
    if chapters:
        ch_rows = [
            ([format_duration(c.get("start_time", 0)), c.get("title", "-")], WHITE)
            for c in chapters[:20]
        ]
        render_table(
            f"[ VIDEO CHAPTERS ({len(chapters)}) ]",
            ["Timestamp", "Chapter Title"],
            ch_rows,
            [12, 46],
            border_color=GREEN,
        )
        ch_path = os.path.join(out_dir, f"{safe_title}_chapters.txt")
        with open(ch_path, "w", encoding="utf-8") as fh:
            fh.write(f"Title: {title}\nURL: {url}\n\n")
            for c in chapters:
                fh.write(f"[{format_duration(c.get('start_time', 0))}] {c.get('title', '-')}\n")
        print(f"{GREEN}[+]{RESET} {WHITE}Chapters saved:{RESET} {CYAN}{ch_path}{RESET}")

    if not subs and not auto_subs:
        print(f"{YELLOW}[!] No subtitles or auto-captions available for this video.{RESET}\n")
        pause_and_return()
        return

    default_lang = "id" if ("id" in subs or "id" in auto_subs) else ("en" if ("en" in subs or "en" in auto_subs) else (avail_manual[0] if avail_manual else "en"))
    lang = prompt_input(f"Subtitle language code (e.g. id, en) [default={default_lang}]").strip() or default_lang

    print(f"\n{CYAN}[*]{RESET} {WHITE}Downloading '{lang}' subtitle & building clean transcript...{RESET}")
    out_tmpl = os.path.join(out_dir, f"{safe_title}.%(ext)s")
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": [lang],
        "subtitlesformat": "vtt/srt/best",
        "outtmpl": out_tmpl,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as exc:
        print(f"{RED}[!] Subtitle download failed: {exc}{RESET}\n")
        pause_and_return()
        return

    # Find downloaded subtitle file
    found_sub = None
    for fn in sorted(os.listdir(out_dir), reverse=True):
        if fn.startswith(safe_title) and fn.lower().endswith((".vtt", ".srt")):
            found_sub = os.path.join(out_dir, fn)
            break

    if not found_sub:
        print(f"{YELLOW}[!] Subtitle for language '{lang}' was not returned by the server.{RESET}\n")
        pause_and_return()
        return

    with open(found_sub, "r", encoding="utf-8", errors="replace") as fh:
        raw_sub = fh.read()
    clean_txt = clean_vtt_to_text(raw_sub)
    txt_path = os.path.join(out_dir, f"{safe_title}_{lang}_transcript.txt")
    with open(txt_path, "w", encoding="utf-8") as fh:
        fh.write(f"Title: {title}\nURL: {url}\nLanguage: {lang}\n\n{clean_txt}\n")

    render_card(
        "[ SUBTITLE & TRANSCRIPT EXTRACTED ]",
        [
            ("Raw Subtitle", found_sub, CYAN),
            ("Clean Text", txt_path, f"{GREEN}{BOLD}"),
            ("Words", f"{len(clean_txt.split()):,} words", WHITE),
        ],
        GREEN,
    )
    pause_and_return()


# ==============================================================================
# MODULE ENTRYPOINT
# ==============================================================================
def run():
    """Interactive Creator Extras hub."""
    try:
        while True:
            clear_screen()
            display_banner("CREATOR EXTRAS :: PASFOTO & YT SUBTITLES")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Auto Pasfoto & Background Remover (Red / Blue / White / Transparent + 200KB){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}YouTube Subtitle, Clean Transcript & Chapters Extractor (.VTT / .TXT){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select creator tool [0-2]").lower()
            if choice == "1":
                _pasfoto_ui()
            elif choice == "2":
                _yt_subtitle_ui()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
