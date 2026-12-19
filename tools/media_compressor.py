#!/usr/bin/env python3
"""
[7] Universal File & Target-Size Compressor Module
Created By: Jordi Si Kasep Soleh

Compresses virtually ANY file extension (PDF, JPG, PNG, WebP, BMP, TIFF, DOCX,
XLSX, PPTX, MP4/MKV/MOV, MP3/WAV/FLAC, JSON/TXT/Code, and any other file) to an
exact target size (e.g. 200KB, 500KB, 2MB), plus preset batch image/video modes
and ultra-ratio LZMA/ZIP archiving with optional chunk splitting/rejoining.
"""

import io
import json
import lzma
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from tools.ui import (
    BOLD,
    CYAN,
    GREEN,
    NO_WINDOW_FLAGS,
    OPERATOR_NAME,
    RED,
    RESET,
    WHITE,
    YELLOW,
    clear_screen,
    display_banner,
    format_bytes,
    get_ffmpeg_path,
    get_wib_timestamp,
    is_termux,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    render_table,
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
LOSSY_IMAGE_EXTS = {".jpg", ".jpeg", ".webp"}
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".flv"}
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wma"}
OFFICE_EXTS = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}
TEXT_LIKE_EXTS = {
    ".txt", ".log", ".csv", ".tsv", ".json", ".xml", ".html", ".htm",
    ".css", ".js", ".ts", ".py", ".md", ".sql", ".yaml", ".yml", ".ini", ".svg",
}


# ==============================================================================
# TARGET SIZE PARSING & SHARED HELPERS
# ==============================================================================
def parse_target_size(raw_text):
    """
    Parse human-readable size strings like '200kb', '200 KB', '1.5mb', '500k', '200'
    into integer bytes. Bare numbers default to KB.
    """
    text = str(raw_text).strip().lower().replace(",", ".")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(b|bytes|k|kb|kib|m|mb|mib|g|gb|gib)?", text)
    if not match:
        raise ValueError(f"Invalid size format '{raw_text}'. Examples: 200KB, 500KB, 1.5MB.")

    num = float(match.group(1))
    unit = match.group(2) or "kb"
    if num <= 0:
        raise ValueError("Target size must be greater than 0.")

    multipliers = {
        "b": 1,
        "bytes": 1,
        "k": 1024,
        "kb": 1024,
        "kib": 1024,
        "m": 1024 * 1024,
        "mb": 1024 * 1024,
        "mib": 1024 * 1024,
        "g": 1024 ** 3,
        "gb": 1024 ** 3,
        "gib": 1024 ** 3,
    }
    return max(1024, int(num * multipliers[unit]))


def _clean_path(raw):
    return os.path.abspath(os.path.expanduser(raw.strip().strip('"').strip("'")))


def _probe_media_duration(ffmpeg_exe, media_path):
    """Extract duration in seconds from FFmpeg stderr metadata."""
    try:
        proc = subprocess.run(
            [ffmpeg_exe, "-hide_banner", "-i", media_path],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=NO_WINDOW_FLAGS,
        )
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
        if m:
            h, mn, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
            return max(0.5, h * 3600 + mn * 60 + s)
    except Exception:
        pass
    return None


def _flatten_rgb(img):
    """Convert any Pillow image mode (including RGBA/LA/P) cleanly to RGB."""
    from PIL import Image  # type: ignore

    if img.mode == "RGB":
        return img
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    return img.convert("RGB")


# ==============================================================================
# ENGINE 1: IMAGES (JPG / PNG / WEBP / BMP / TIFF) -> EXACT TARGET SIZE
# ==============================================================================
def _encode_lossy_bytes(pil_img, fmt, quality):
    buf = io.BytesIO()
    if fmt == "JPEG":
        rgb = _flatten_rgb(pil_img)
        rgb.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
    else:  # WEBP
        pil_img.save(buf, format="WEBP", quality=quality, method=4)
    return buf.getvalue()


def _encode_png_bytes(pil_img, colors=None):
    from PIL import Image  # type: ignore

    buf = io.BytesIO()
    work = pil_img
    if colors is not None:
        if work.mode in ("RGBA", "LA"):
            work = work.convert("RGBA").quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
        else:
            work = work.convert("RGB").quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    work.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def compress_image_to_target(src_path, dst_dir, target_bytes, suffix="_compressed"):
    """
    Compress JPG, PNG, WebP, BMP, or TIFF to <= target_bytes while maximizing visual quality.
    Returns dict: {out_path, orig_size, new_size, hit_target, note}.
    """
    from PIL import Image, ImageOps  # type: ignore

    orig_size = os.path.getsize(src_path)
    stem, ext = os.path.splitext(os.path.basename(src_path))
    ext_l = ext.lower()

    with Image.open(src_path) as raw_img:
        img = ImageOps.exif_transpose(raw_img)
        img.load()

    # Determine output format: keep JPG/WebP/PNG; BMP/TIFF -> JPEG when needed for small targets
    if ext_l in (".jpg", ".jpeg"):
        mode_kind = "LOSSY"
        pil_fmt, out_ext = "JPEG", ".jpg"
    elif ext_l == ".webp":
        mode_kind = "LOSSY"
        pil_fmt, out_ext = "WEBP", ".webp"
    elif ext_l == ".png":
        mode_kind = "PNG"
        pil_fmt, out_ext = "PNG", ".png"
    else:
        # BMP / TIFF are uncompressed/huge: convert to JPEG to reliably reach KB targets
        mode_kind = "LOSSY"
        pil_fmt, out_ext = "JPEG", ".jpg"

    out_path = os.path.join(dst_dir, f"{stem}{suffix}{out_ext}")
    best_data = None
    best_note = ""

    if mode_kind == "LOSSY":
        scales = (1.0, 0.85, 0.72, 0.60, 0.50, 0.40, 0.30, 0.22, 0.15, 0.10)
        for scale in scales:
            if scale < 1.0:
                nw = max(64, int(img.width * scale))
                nh = max(64, int(img.height * scale))
                work = img.resize((nw, nh), Image.Resampling.LANCZOS)
            else:
                work = img

            # Quick check at minimum quality (15) to avoid unnecessary binary search at too-large scales
            low_data = _encode_lossy_bytes(work, pil_fmt, 15)
            if best_data is None or len(low_data) < len(best_data):
                best_data = low_data
                best_note = f"{pil_fmt} Q15 @ {int(scale * 100)}%"

            if len(low_data) <= target_bytes:
                # Binary search highest quality in [15, 95] that stays <= target_bytes
                lo, hi = 15, 95
                chosen_data = low_data
                chosen_q = 15
                while lo <= hi:
                    mid = (lo + hi) // 2
                    cand = _encode_lossy_bytes(work, pil_fmt, mid)
                    if len(cand) <= target_bytes:
                        chosen_data = cand
                        chosen_q = mid
                        lo = mid + 1
                    else:
                        hi = mid - 1
                best_data = chosen_data
                best_note = f"{pil_fmt} Q{chosen_q} @ {int(scale * 100)}%"
                break
    else:
        # PNG smart pipeline: lossless -> palette quantization -> scale + quantization
        cand_lossless = _encode_png_bytes(img, colors=None)
        best_data = cand_lossless
        best_note = "PNG Lossless (100%)"

        if len(cand_lossless) > target_bytes:
            found = False
            scales = (1.0, 0.85, 0.70, 0.55, 0.42, 0.30, 0.22, 0.15, 0.10)
            palettes = (256, 128, 64, 32)
            for scale in scales:
                if scale < 1.0:
                    nw = max(48, int(img.width * scale))
                    nh = max(48, int(img.height * scale))
                    work = img.resize((nw, nh), Image.Resampling.LANCZOS)
                else:
                    work = img

                for colors in palettes:
                    cand = _encode_png_bytes(work, colors=colors)
                    if len(cand) < len(best_data):
                        best_data = cand
                        best_note = f"PNG {colors}-color @ {int(scale * 100)}%"
                    if len(cand) <= target_bytes:
                        best_data = cand
                        best_note = f"PNG {colors}-color @ {int(scale * 100)}%"
                        found = True
                        break
                if found:
                    break

    with open(out_path, "wb") as fh:
        fh.write(best_data)

    new_size = len(best_data)
    return {
        "out_path": out_path,
        "orig_size": orig_size,
        "new_size": new_size,
        "hit_target": new_size <= target_bytes,
        "note": best_note,
    }


# ==============================================================================
# ENGINE 2: PDF (.pdf) -> EXACT TARGET SIZE (PYPDF + PILLOW)
# ==============================================================================
def _build_compressed_pdf_bytes(src_path, img_scale=None, img_quality=None, grayscale=False):
    """Build a compressed PDF in memory using pypdf + Pillow embedded-image optimization."""
    import pypdf  # type: ignore
    from PIL import Image  # type: ignore

    writer = pypdf.PdfWriter(clone_from=src_path)
    img_count = 0

    for page in writer.pages:
        if img_scale is not None and img_quality is not None:
            for im in list(page.images):
                try:
                    pil = im.image
                    if pil is None:
                        continue
                    work = _flatten_rgb(pil)
                    if img_scale < 1.0:
                        nw = max(48, int(work.width * img_scale))
                        nh = max(48, int(work.height * img_scale))
                        work = work.resize((nw, nh), Image.Resampling.LANCZOS)
                    if grayscale:
                        work = work.convert("L")
                    im.replace(work, quality=img_quality)
                    img_count += 1
                except Exception:
                    continue
        try:
            page.compress_content_streams(level=9)
        except Exception:
            pass

    try:
        writer.compress_identical_objects()
    except Exception:
        pass

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue(), img_count


def compress_pdf_to_target(src_path, dst_dir, target_bytes, suffix="_compressed"):
    """
    Compress a PDF to <= target_bytes using pypdf lossless optimization first,
    then progressive embedded-image recompression & downscaling.
    """
    try:
        import pypdf  # type: ignore  # noqa: F401
        from PIL import Image  # type: ignore  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(f"PDF compression requires 'pypdf' and 'Pillow' (install via Menu [D]): {exc}")

    orig_size = os.path.getsize(src_path)
    stem, _ = os.path.splitext(os.path.basename(src_path))
    out_path = os.path.join(dst_dir, f"{stem}{suffix}.pdf")

    # Pass 1: Pure lossless stream + duplicate object compression
    best_data, _ = _build_compressed_pdf_bytes(src_path)
    best_note = "PDF Lossless Streams"

    if len(best_data) > target_bytes:
        # Pass 2: Progressive embedded image quality & scale ladder (highest quality first)
        ladder = [
            (1.00, 75, False),
            (1.00, 55, False),
            (0.85, 50, False),
            (0.70, 45, False),
            (0.55, 40, False),
            (0.45, 35, False),
            (0.35, 30, False),
            (0.28, 25, False),
            (0.22, 20, False),
            (0.20, 18, True),
            (0.15, 15, True),
        ]
        for scale, qual, gray in ladder:
            cand, img_cnt = _build_compressed_pdf_bytes(
                src_path, img_scale=scale, img_quality=qual, grayscale=gray
            )
            if len(cand) < len(best_data):
                best_data = cand
                g_tag = " Gray" if gray else ""
                best_note = f"PDF Img Q{qual} @ {int(scale * 100)}%{g_tag}"
            if len(cand) <= target_bytes:
                break
            if img_cnt == 0:
                # No embedded images exist in this PDF (vector/font-only PDF); stop early
                best_note = "PDF Vector/Text Only (Max Lossless)"
                break

    with open(out_path, "wb") as fh:
        fh.write(best_data)

    new_size = len(best_data)
    return {
        "out_path": out_path,
        "orig_size": orig_size,
        "new_size": new_size,
        "hit_target": new_size <= target_bytes,
        "note": best_note,
    }


# ==============================================================================
# ENGINE 3: OFFICE DOCS (.docx / .xlsx / .pptx / .odt / .ods / .odp)
# ==============================================================================
def _repack_office_bytes(src_path, img_scale=None, img_quality=None):
    """Repack an OpenXML/ODF zip document with max DEFLATE + optional media image recompression."""
    from PIL import Image  # type: ignore

    buf = io.BytesIO()
    media_recompressed = 0

    with zipfile.ZipFile(src_path, "r") as zin, zipfile.ZipFile(
        buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            low_name = item.filename.lower()
            ext = os.path.splitext(low_name)[1]

            if (
                img_scale is not None
                and img_quality is not None
                and ext in (".jpg", ".jpeg", ".png", ".webp")
                and ("media/" in low_name or "pictures/" in low_name)
            ):
                try:
                    with Image.open(io.BytesIO(data)) as im:
                        im.load()
                        work = im
                        if img_scale < 1.0:
                            nw = max(48, int(work.width * img_scale))
                            nh = max(48, int(work.height * img_scale))
                            work = work.resize((nw, nh), Image.Resampling.LANCZOS)
                        if ext in (".jpg", ".jpeg"):
                            cand = _encode_lossy_bytes(work, "JPEG", img_quality)
                        elif ext == ".webp":
                            cand = _encode_lossy_bytes(work, "WEBP", img_quality)
                        else:
                            colors = 256 if img_quality >= 55 else (128 if img_quality >= 35 else 64)
                            cand = _encode_png_bytes(work, colors=colors)
                        if len(cand) < len(data):
                            data = cand
                            media_recompressed += 1
                except Exception:
                    pass

            zout.writestr(item, data)

    return buf.getvalue(), media_recompressed


def compress_office_to_target(src_path, dst_dir, target_bytes, suffix="_compressed"):
    """Compress DOCX/XLSX/PPTX/ODF documents to <= target_bytes keeping original extension."""
    orig_size = os.path.getsize(src_path)
    stem, ext = os.path.splitext(os.path.basename(src_path))
    out_path = os.path.join(dst_dir, f"{stem}{suffix}{ext}")

    best_data, _ = _repack_office_bytes(src_path)
    best_note = f"{ext.upper()[1:]} Max DEFLATE"

    if len(best_data) > target_bytes:
        try:
            import PIL  # noqa: F401

            ladder = [
                (1.00, 75),
                (0.85, 60),
                (0.70, 48),
                (0.55, 38),
                (0.40, 28),
                (0.28, 20),
                (0.20, 15),
            ]
            for scale, qual in ladder:
                cand, mcnt = _repack_office_bytes(src_path, img_scale=scale, img_quality=qual)
                if len(cand) < len(best_data):
                    best_data = cand
                    best_note = f"{ext.upper()[1:]} Media Q{qual} @ {int(scale * 100)}%"
                if len(cand) <= target_bytes:
                    break
                if mcnt == 0:
                    break
        except ImportError:
            pass

    with open(out_path, "wb") as fh:
        fh.write(best_data)

    new_size = len(best_data)
    return {
        "out_path": out_path,
        "orig_size": orig_size,
        "new_size": new_size,
        "hit_target": new_size <= target_bytes,
        "note": best_note,
    }


# ==============================================================================
# ENGINE 4: VIDEO & AUDIO -> EXACT TARGET SIZE (FFMPEG BITRATE CALCULATION)
# ==============================================================================
def compress_video_to_target(src_path, dst_dir, target_bytes, suffix="_compressed"):
    """Compress a video file to <= target_bytes using FFmpeg exact target bitrate calculation."""
    ff = get_ffmpeg_path()
    if not ff:
        raise RuntimeError("FFmpeg not found. Install via Menu [D] Dependency Manager.")

    orig_size = os.path.getsize(src_path)
    stem, _ = os.path.splitext(os.path.basename(src_path))
    out_path = os.path.join(dst_dir, f"{stem}{suffix}.mp4")

    duration = _probe_media_duration(ff, src_path) or 10.0

    # Calculate total target bitrate with 10% container overhead margin
    def _encode_attempt(budget_factor):
        total_kbps = (target_bytes * 8.0 * budget_factor) / (duration * 1000.0)
        if total_kbps < 120:
            audio_kbps = 32
            scale_h = 240
        elif total_kbps < 300:
            audio_kbps = 48
            scale_h = 360
        elif total_kbps < 700:
            audio_kbps = 64
            scale_h = 480
        elif total_kbps < 1500:
            audio_kbps = 96
            scale_h = 720
        else:
            audio_kbps = 128
            scale_h = None

        video_kbps = max(40, int(total_kbps - audio_kbps))
        cmd = [
            ff, "-y", "-hide_banner", "-loglevel", "error",
            "-i", src_path,
            "-c:v", "libx264",
            "-b:v", f"{video_kbps}k",
            "-maxrate", f"{int(video_kbps * 1.15)}k",
            "-bufsize", f"{max(100, video_kbps * 2)}k",
            "-preset", "fast",
            "-c:a", "aac",
            "-b:a", f"{audio_kbps}k",
            "-ac", "1" if audio_kbps <= 48 else "2",
            "-movflags", "+faststart",
        ]
        if scale_h:
            cmd.extend(["-vf", f"scale=-2:'min({scale_h},ih)'"])
        cmd.append(out_path)
        proc = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW_FLAGS)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip()[-200:] or f"FFmpeg exited {proc.returncode}")
        return os.path.getsize(out_path), video_kbps, audio_kbps, scale_h

    new_size, v_k, a_k, sc_h = _encode_attempt(0.90)
    # Refinement pass if slightly over target
    if new_size > target_bytes and new_size > 0:
        ratio = (target_bytes / float(new_size)) * 0.86
        new_size, v_k, a_k, sc_h = _encode_attempt(max(0.25, 0.90 * ratio))

    res_tag = f"{sc_h}p" if sc_h else "orig"
    return {
        "out_path": out_path,
        "orig_size": orig_size,
        "new_size": new_size,
        "hit_target": new_size <= target_bytes,
        "note": f"MP4 {v_k}k/{a_k}k ({res_tag})",
    }


def compress_audio_to_target(src_path, dst_dir, target_bytes, suffix="_compressed"):
    """Compress an audio file to <= target_bytes via FFmpeg MP3 bitrate calculation."""
    ff = get_ffmpeg_path()
    if not ff:
        raise RuntimeError("FFmpeg not found. Install via Menu [D] Dependency Manager.")

    orig_size = os.path.getsize(src_path)
    stem, _ = os.path.splitext(os.path.basename(src_path))
    out_path = os.path.join(dst_dir, f"{stem}{suffix}.mp3")

    duration = _probe_media_duration(ff, src_path) or 10.0
    raw_kbps = int((target_bytes * 8.0 * 0.92) / (duration * 1000.0))
    # Snap down to valid MP3 bitrate
    valid = [320, 256, 192, 160, 128, 96, 64, 48, 32, 24, 16]
    chosen = valid[-1]
    for br in valid:
        if br <= raw_kbps:
            chosen = br
            break

    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "error",
        "-i", src_path,
        "-vn",
        "-acodec", "libmp3lame",
        "-b:a", f"{chosen}k",
        "-ac", "1" if chosen <= 64 else "2",
        out_path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW_FLAGS)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[-200:] or f"FFmpeg exited {proc.returncode}")

    new_size = os.path.getsize(out_path)
    return {
        "out_path": out_path,
        "orig_size": orig_size,
        "new_size": new_size,
        "hit_target": new_size <= target_bytes,
        "note": f"MP3 {chosen}kbps" + (" Mono" if chosen <= 64 else ""),
    }


# ==============================================================================
# ENGINE 5: ANY OTHER FILE EXTENSION (JSON / TEXT / UNIVERSAL LZMA ARCHIVE)
# ==============================================================================
def compress_generic_to_target(src_path, dst_dir, target_bytes, suffix="_compressed"):
    """
    Universal lossless compressor for ANY file extension:
    - For .json: tries lossless minification first (keeps .json if <= target).
    - Otherwise compares ZIP (DEFLATE-9) vs LZMA (.xz) and saves the smallest lossless archive!
    """
    orig_size = os.path.getsize(src_path)
    basename = os.path.basename(src_path)
    stem, ext = os.path.splitext(basename)
    ext_l = ext.lower()

    # Special case: JSON minification keeps native .json if it hits target!
    if ext_l == ".json":
        try:
            with open(src_path, "r", encoding="utf-8") as fh:
                parsed = json.load(fh)
            minified = json.dumps(parsed, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            if len(minified) <= target_bytes and len(minified) < orig_size:
                out_path = os.path.join(dst_dir, f"{stem}{suffix}.json")
                with open(out_path, "wb") as fout:
                    fout.write(minified)
                return {
                    "out_path": out_path,
                    "orig_size": orig_size,
                    "new_size": len(minified),
                    "hit_target": True,
                    "note": "JSON Minified (Native)",
                }
        except Exception:
            pass

    # Compare ZIP (DEFLATE-9) vs ZIP (LZMA) — both open cleanly in 7-Zip/WinRAR/Python!
    zip_deflate = os.path.join(dst_dir, f"{basename}.deflate.tmp")
    zip_lzma = os.path.join(dst_dir, f"{basename}.lzma.tmp")
    out_zip = os.path.join(dst_dir, f"{stem}{suffix}.zip")

    try:
        with zipfile.ZipFile(zip_deflate, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.write(src_path, arcname=basename)
        with zipfile.ZipFile(zip_lzma, "w", compression=zipfile.ZIP_LZMA) as zf:
            zf.write(src_path, arcname=basename)

        sz_def = os.path.getsize(zip_deflate)
        sz_lz = os.path.getsize(zip_lzma)

        if sz_lz < sz_def:
            os.replace(zip_lzma, out_zip)
            os.remove(zip_deflate)
            new_size, note = sz_lz, "ZIP (LZMA Ultra)"
        else:
            os.replace(zip_deflate, out_zip)
            os.remove(zip_lzma)
            new_size, note = sz_def, "ZIP (DEFLATE-9)"
    finally:
        for tmp in (zip_deflate, zip_lzma):
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    return {
        "out_path": out_zip,
        "orig_size": orig_size,
        "new_size": new_size,
        "hit_target": new_size <= target_bytes,
        "note": note,
    }


def split_file_into_chunks(src_path, chunk_bytes, dst_dir=None):
    """Split an oversize file into exact <= chunk_bytes parts (.part001, .part002, ...)."""
    out_dir = dst_dir or os.path.dirname(os.path.abspath(src_path))
    basename = os.path.basename(src_path)
    parts = []
    idx = 1
    with open(src_path, "rb") as fin:
        while True:
            data = fin.read(chunk_bytes)
            if not data:
                break
            part_path = os.path.join(out_dir, f"{basename}.part{idx:03d}")
            with open(part_path, "wb") as fout:
                fout.write(data)
            parts.append(part_path)
            idx += 1
    return parts


def rejoin_split_chunks(first_part_path):
    """Rejoin .part001, .part002, ... chunks back into the original file."""
    base = re.sub(r"\.part\d+$", "", first_part_path, flags=re.IGNORECASE)
    if base == first_part_path:
        raise ValueError("Select a '.part001' chunk file to rejoin.")

    parts = []
    idx = 1
    while True:
        cand = f"{base}.part{idx:03d}"
        if not os.path.isfile(cand):
            break
        parts.append(cand)
        idx += 1

    if not parts:
        raise ValueError("No matching .part001+ files found.")

    out_path = base
    if os.path.exists(out_path):
        stem, ext = os.path.splitext(base)
        out_path = f"{stem}_rejoined{ext}"

    total = 0
    with open(out_path, "wb") as fout:
        for p in parts:
            with open(p, "rb") as fin:
                shutil.copyfileobj(fin, fout, length=65536)
            total += os.path.getsize(p)
    return out_path, len(parts), total


# ==============================================================================
# UNIVERSAL SMART ROUTER (ALL EXTENSIONS -> TARGET SIZE)
# ==============================================================================
def compress_any_to_target(src_path, dst_dir, target_bytes, suffix="_compressed"):
    """
    Automatically dispatch ANY file extension to the best target-size engine.
    If the file is already <= target_bytes, copies it cleanly without degrading quality.
    """
    orig_size = os.path.getsize(src_path)
    basename = os.path.basename(src_path)
    stem, ext = os.path.splitext(basename)
    ext_l = ext.lower()

    if orig_size <= target_bytes:
        out_path = os.path.join(dst_dir, f"{stem}{suffix}{ext}")
        shutil.copy2(src_path, out_path)
        return {
            "out_path": out_path,
            "orig_size": orig_size,
            "new_size": orig_size,
            "hit_target": True,
            "note": "Already <= Target (Kept Original)",
        }

    if ext_l in IMAGE_EXTS:
        return compress_image_to_target(src_path, dst_dir, target_bytes, suffix=suffix)
    if ext_l == ".pdf":
        return compress_pdf_to_target(src_path, dst_dir, target_bytes, suffix=suffix)
    if ext_l in OFFICE_EXTS:
        return compress_office_to_target(src_path, dst_dir, target_bytes, suffix=suffix)
    if ext_l in VIDEO_EXTS:
        return compress_video_to_target(src_path, dst_dir, target_bytes, suffix=suffix)
    if ext_l in AUDIO_EXTS:
        return compress_audio_to_target(src_path, dst_dir, target_bytes, suffix=suffix)
    return compress_generic_to_target(src_path, dst_dir, target_bytes, suffix=suffix)


def _target_size_compressor_ui():
    """Interactive Universal Target-Size Compressor for ALL extensions."""
    footer = f"Universal Compressor | {OPERATOR_NAME}"
    clear_screen()
    display_banner("UNIVERSAL TARGET-SIZE FILE COMPRESSOR")

    print(
        f"{CYAN}{BOLD}[*]{RESET} {WHITE}Supports ALL file formats automatically:{RESET}\n"
        f"    {GREEN}PDF{RESET} | {GREEN}JPG / PNG / WebP / BMP / TIFF{RESET} | "
        f"{GREEN}DOCX / XLSX / PPTX{RESET} | {GREEN}MP4 / MKV / MP3{RESET} | {GREEN}ANY File (*.*){RESET}\n"
    )

    raw_path = prompt_input("File or Folder path to compress (0 to cancel)")
    if not raw_path or raw_path.lower() in ("0", "back", "exit"):
        return

    clean = _clean_path(raw_path)
    if not os.path.exists(clean):
        print(f"{RED}[!] Path not found: {clean}{RESET}\n")
        pause_and_return()
        return

    if os.path.isfile(clean):
        files = [clean]
        base_dir = os.path.dirname(clean)
    else:
        files = []
        for name in sorted(os.listdir(clean)):
            full = os.path.join(clean, name)
            if os.path.isfile(full):
                files.append(full)
        base_dir = clean

    if not files:
        print(f"{YELLOW}[!] No files found inside '{clean}'.{RESET}\n")
        pause_and_return()
        return

    print(f"\n{GREEN}{BOLD}[+]{RESET} {WHITE}Loaded {CYAN}{len(files)}{WHITE} file(s).{RESET}")
    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Presets: 100KB | 200KB | 500KB | 1MB | 2MB | 5MB (or any custom size){RESET}\n")

    raw_target = prompt_input("Target max size per file (e.g. 200KB, 1.5MB) [default=200KB]") or "200KB"
    try:
        target_bytes = parse_target_size(raw_target)
    except ValueError as exc:
        print(f"{RED}[!] {exc}{RESET}\n")
        pause_and_return()
        return

    tag_slug = re.sub(r"[^a-zA-Z0-9]+", "", raw_target.lower()) or "target"
    output_dir = os.path.join(base_dir, f"compressed_{tag_slug}")
    os.makedirs(output_dir, exist_ok=True)

    results = []
    oversized = []
    errors = []
    start_t = time.perf_counter()

    print(
        f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Compressing {len(files)} file(s) -> "
        f"Target <= {GREEN}{BOLD}{format_bytes(target_bytes)}{RESET}...\n"
    )

    for idx, fpath in enumerate(files, 1):
        fname = os.path.basename(fpath)
        print(f"  {CYAN}[{idx}/{len(files)}]{RESET} {WHITE}Processing {fname} ({format_bytes(os.path.getsize(fpath))})...{RESET}")
        try:
            res = compress_any_to_target(fpath, output_dir, target_bytes, suffix=f"_{tag_slug}")
            results.append((fname, res))
            if not res["hit_target"]:
                oversized.append(res["out_path"])
        except Exception as exc:
            errors.append((fname, str(exc)))
            print(f"    {RED}[!] Error: {exc}{RESET}")

    elapsed = time.perf_counter() - start_t

    table_rows = []
    orig_sum = 0
    new_sum = 0
    hit_count = 0
    for fname, res in results:
        orig_sum += res["orig_size"]
        new_sum += res["new_size"]
        if res["hit_target"]:
            hit_count += 1
        col = f"{GREEN}" if res["hit_target"] else f"{YELLOW}"
        status = "HIT OK" if res["hit_target"] else "MIN SIZE"
        table_rows.append(
            (
                [
                    fname,
                    format_bytes(res["orig_size"]),
                    format_bytes(res["new_size"]),
                    res["note"],
                    status,
                ],
                col,
            )
        )

    render_table(
        f"[ TARGET COMPRESSION REPORT (TARGET <= {format_bytes(target_bytes)}) ]",
        ["File", "Before", "After", "Method", "Result"],
        table_rows,
        [16, 10, 10, 14, 8],
        border_color=GREEN if hit_count == len(results) and not errors else YELLOW,
        footer=f"Hit Target: {hit_count}/{len(results)} | Time: {elapsed:.1f}s",
    )

    saved = max(0, orig_sum - new_sum)
    saved_pct = (saved / orig_sum * 100.0) if orig_sum else 0.0
    render_card(
        "[ COMPRESSION SUMMARY ]",
        [
            ("Output Folder", output_dir, CYAN),
            ("Total Before", format_bytes(orig_sum), WHITE),
            ("Total After", format_bytes(new_sum), f"{GREEN}{BOLD}"),
            ("Space Saved", f"{format_bytes(saved)} ({saved_pct:.1f}%)", f"{GREEN}{BOLD}"),
            ("Errors", str(len(errors)), RED if errors else GREEN),
            ("Finished At", get_wib_timestamp(), CYAN),
        ],
        GREEN if not errors else YELLOW,
        footer=footer,
    )

    if oversized:
        print(
            f"{YELLOW}{BOLD}[*]{RESET} {WHITE}{len(oversized)} file(s) reached their smallest lossless/min-quality "
            f"floor above {format_bytes(target_bytes)}.{RESET}"
        )
        if prompt_yes_no(
            f"Split oversized output file(s) into exact <= {format_bytes(target_bytes)} parts (.part001)?",
            default=False,
        ):
            for op in oversized:
                parts = split_file_into_chunks(op, target_bytes, dst_dir=output_dir)
                print(
                    f"  {GREEN}[+]{RESET} {WHITE}{os.path.basename(op)} -> "
                    f"{CYAN}{len(parts)} parts{RESET} (rejoin anytime via Menu [4])"
                )
            print()

    pause_and_return()


# ==============================================================================
# EXISTING PRESET MODES (BATCH IMAGE & BATCH VIDEO) + UNIVERSAL ARCHIVER
# ==============================================================================
def _collect_targets(raw_path, allowed_exts):
    """Collect matching files from a single file path or directory."""
    clean_path = _clean_path(raw_path)
    if os.path.isfile(clean_path):
        _, ext = os.path.splitext(clean_path.lower())
        if ext in allowed_exts:
            return [clean_path], os.path.dirname(clean_path)
        return [], None

    if os.path.isdir(clean_path):
        files = []
        with os.scandir(clean_path) as entries:
            for entry in entries:
                if entry.is_file(follow_symlinks=False):
                    _, ext = os.path.splitext(entry.name.lower())
                    if ext in allowed_exts:
                        files.append(entry.path)
        files.sort()
        return files, clean_path

    return [], None


def _compress_images():
    """Batch compress and optionally resize images using Pillow (quality preset mode)."""
    footer = f"Compressed by {OPERATOR_NAME}"
    try:
        from PIL import Image, ImageOps  # type: ignore
    except ImportError:
        fix_cmd = "pkg install python-pillow (or Menu [D])" if is_termux() else "Menu [D] Dependency Manager or: pip install Pillow"
        rows = [
            ("Status", "DEPENDENCY MISSING", f"{RED}{BOLD}"),
            ("Required", "Pillow (PIL)", YELLOW),
            ("Fix", fix_cmd, WHITE),
        ]
        render_card("[ IMAGE COMPRESSOR :: MISSING LIBRARY ]", rows, RED, footer=footer)
        pause_and_return()
        return

    clear_screen()
    display_banner("BATCH IMAGE COMPRESSOR & RESIZER")
    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Enter an image file or folder containing images (type 0 to go back).{RESET}\n")

    raw_path = prompt_input("Image / Folder path")
    if not raw_path or raw_path.lower() in ("0", "back"):
        return

    files, base_dir = _collect_targets(raw_path, IMAGE_EXTS)
    if not files:
        rows = [
            ("Target Path", raw_path, WHITE),
            ("Status", "NO SUPPORTED IMAGES FOUND", f"{RED}{BOLD}"),
            ("Supported", ", ".join(sorted(IMAGE_EXTS)), CYAN),
        ]
        render_card("[ IMAGE COMPRESSOR ERROR ]", rows, RED, footer=footer)
        pause_and_return()
        return

    print(f"\n{GREEN}{BOLD}[+]{RESET} {WHITE}Found {CYAN}{len(files)}{WHITE} image(s) ready to compress.{RESET}\n")

    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}High Quality (85%){RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Balanced (70% - Recommended){RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Compact / Smallest Size (50%){RESET}")
    q_choice = prompt_input("Quality preset [1-3]") or "2"
    quality = {"1": 85, "2": 70, "3": 50}.get(q_choice, 70)

    print(f"\n  {RED}{BOLD}[1]{RESET} {WHITE}Keep Original Resolution{RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Resize Max Width -> 1920px (Full HD){RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Resize Max Width -> 1280px (HD / Web){RESET}")
    r_choice = prompt_input("Resize option [1-3]") or "1"
    max_width = {"1": None, "2": 1920, "3": 1280}.get(r_choice, None)

    print(f"\n  {RED}{BOLD}[1]{RESET} {WHITE}Keep Original Format{RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Convert All to JPEG (.jpg){RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Convert All to WebP (.webp - Best Compression){RESET}")
    f_choice = prompt_input("Output format [1-3]") or "1"
    target_fmt = {"1": "KEEP", "2": "JPEG", "3": "WEBP"}.get(f_choice, "KEEP")

    output_dir = os.path.join(base_dir, "compressed_images")
    os.makedirs(output_dir, exist_ok=True)

    orig_total = 0
    comp_total = 0
    success = 0
    failed = 0
    start_t = time.perf_counter()

    print()
    for idx, src in enumerate(files, 1):
        pct = int((idx / len(files)) * 100)
        filled = int((pct / 100) * 18)
        bar = "#" * filled + "." * (18 - filled)
        sys.stdout.write(
            f"\r{RED}{BOLD}[*]{RESET} {WHITE}Compressing {idx}/{len(files)}{RESET} "
            f"{CYAN}[{bar}]{RESET} {WHITE}{BOLD}{pct:3d}%{RESET}   "
        )
        sys.stdout.flush()

        try:
            orig_size = os.path.getsize(src)
            stem, ext = os.path.splitext(os.path.basename(src))
            ext_lower = ext.lower()

            with Image.open(src) as img:
                img = ImageOps.exif_transpose(img)
                if max_width and img.width > max_width:
                    ratio = max_width / float(img.width)
                    new_height = max(1, int(img.height * ratio))
                    img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

                if target_fmt == "JPEG" or (target_fmt == "KEEP" and ext_lower in (".jpg", ".jpeg", ".bmp")):
                    out_path = os.path.join(output_dir, stem + ".jpg")
                    _flatten_rgb(img).save(out_path, format="JPEG", quality=quality, optimize=True)
                elif target_fmt == "WEBP" or (target_fmt == "KEEP" and ext_lower == ".webp"):
                    out_path = os.path.join(output_dir, stem + ".webp")
                    img.save(out_path, format="WEBP", quality=quality, method=4)
                else:
                    out_path = os.path.join(output_dir, stem + ".png")
                    img.save(out_path, format="PNG", optimize=True, compress_level=9)

            comp_size = os.path.getsize(out_path)
            orig_total += orig_size
            comp_total += comp_size
            success += 1
        except Exception:
            failed += 1

    sys.stdout.write("\r" + (" " * 76) + "\r")
    sys.stdout.flush()

    elapsed = time.perf_counter() - start_t
    saved_bytes = orig_total - comp_total
    saved_pct = (saved_bytes / orig_total * 100.0) if orig_total else 0.0

    rows = [
        ("Output Dir", output_dir, CYAN),
        ("Processed", f"{success} succeeded | {failed} failed", f"{GREEN}{BOLD}" if not failed else YELLOW),
        ("Original Size", format_bytes(orig_total), WHITE),
        ("New Size", format_bytes(comp_total), f"{GREEN}{BOLD}"),
        ("Space Saved", f"{format_bytes(max(0, saved_bytes))} ({saved_pct:.1f}%)", f"{GREEN}{BOLD}"),
        ("Elapsed", f"{elapsed:.2f} sec", WHITE),
        ("Finished At", get_wib_timestamp(), CYAN),
    ]
    render_card("[ BATCH IMAGE COMPRESSION COMPLETE ]", rows, GREEN, footer=footer)
    pause_and_return()


def _compress_videos():
    """Batch compress videos using FFmpeg (H.264 + AAC preset CRF)."""
    footer = f"Compressed by {OPERATOR_NAME}"
    ffmpeg_exe = get_ffmpeg_path()
    if not ffmpeg_exe:
        ff_fix = "Run: pkg install ffmpeg (or Menu [D])" if is_termux() else "Open Menu [D] Dependency Manager to install imageio-ffmpeg."
        rows = [
            ("Status", "FFMPEG NOT FOUND", f"{RED}{BOLD}"),
            ("Required", "FFmpeg executable", YELLOW),
            ("Fix", ff_fix, WHITE),
        ]
        render_card("[ VIDEO COMPRESSOR :: MISSING FFMPEG ]", rows, RED, footer=footer)
        pause_and_return()
        return

    clear_screen()
    display_banner("BATCH VIDEO COMPRESSOR (FFMPEG)")
    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}FFmpeg Engine :{RESET} {GREEN}{ffmpeg_exe}{RESET}")
    print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Enter a video file or folder containing videos (type 0 to go back).{RESET}\n")

    raw_path = prompt_input("Video / Folder path")
    if not raw_path or raw_path.lower() in ("0", "back"):
        return

    files, base_dir = _collect_targets(raw_path, VIDEO_EXTS)
    if not files:
        rows = [
            ("Target Path", raw_path, WHITE),
            ("Status", "NO SUPPORTED VIDEOS FOUND", f"{RED}{BOLD}"),
            ("Supported", ", ".join(sorted(VIDEO_EXTS)), CYAN),
        ]
        render_card("[ VIDEO COMPRESSOR ERROR ]", rows, RED, footer=footer)
        pause_and_return()
        return

    print(f"\n{GREEN}{BOLD}[+]{RESET} {WHITE}Found {CYAN}{len(files)}{WHITE} video(s) ready to compress.{RESET}\n")

    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Light Compression / High Quality (CRF 23){RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Balanced Quality & Size (CRF 28 - Recommended){RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Heavy Compression / Smallest Size (CRF 32){RESET}")
    c_choice = prompt_input("Compression preset [1-3]") or "2"
    crf = {"1": "23", "2": "28", "3": "32"}.get(c_choice, "28")

    print(f"\n  {RED}{BOLD}[1]{RESET} {WHITE}Keep Original Resolution{RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Scale Down to 720p{RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Scale Down to 480p{RESET}")
    s_choice = prompt_input("Resolution option [1-3]") or "1"
    vf_scale = {"1": None, "2": "scale=-2:720", "3": "scale=-2:480"}.get(s_choice, None)

    output_dir = os.path.join(base_dir, "compressed_videos")
    os.makedirs(output_dir, exist_ok=True)

    orig_total = 0
    comp_total = 0
    success = 0
    failed = 0
    start_t = time.perf_counter()

    print()
    for idx, src in enumerate(files, 1):
        name = os.path.basename(src)
        stem, _ = os.path.splitext(name)
        out_path = os.path.join(output_dir, f"{stem}_compressed.mp4")

        print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}[{idx}/{len(files)}] Encoding {name}...{RESET}")
        cmd = [
            ffmpeg_exe, "-y", "-hide_banner", "-loglevel", "error",
            "-i", src, "-c:v", "libx264", "-crf", crf, "-preset", "medium",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        ]
        if vf_scale:
            cmd.extend(["-vf", vf_scale])
        cmd.append(out_path)

        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW_FLAGS)
            if proc.returncode == 0 and os.path.exists(out_path):
                o_sz = os.path.getsize(src)
                c_sz = os.path.getsize(out_path)
                orig_total += o_sz
                comp_total += c_sz
                success += 1
                print(f"  {GREEN}[+]{RESET} {WHITE}{format_bytes(o_sz)} -> {GREEN}{format_bytes(c_sz)}{RESET}")
            else:
                failed += 1
                print(f"  {RED}[!]{RESET} {YELLOW}Failed: {proc.stderr.strip()[:70]}{RESET}")
        except Exception as exc:
            failed += 1
            print(f"  {RED}[!]{RESET} {YELLOW}Error: {exc}{RESET}")

    elapsed = time.perf_counter() - start_t
    saved_bytes = orig_total - comp_total
    saved_pct = (saved_bytes / orig_total * 100.0) if orig_total else 0.0

    rows = [
        ("Output Dir", output_dir, CYAN),
        ("Processed", f"{success} succeeded | {failed} failed", f"{GREEN}{BOLD}" if not failed else YELLOW),
        ("Original Size", format_bytes(orig_total), WHITE),
        ("New Size", format_bytes(comp_total), f"{GREEN}{BOLD}"),
        ("Space Saved", f"{format_bytes(max(0, saved_bytes))} ({saved_pct:.1f}%)", f"{GREEN}{BOLD}"),
        ("Elapsed", f"{elapsed:.2f} sec", WHITE),
        ("Finished At", get_wib_timestamp(), CYAN),
    ]
    render_card("[ BATCH VIDEO COMPRESSION COMPLETE ]", rows, GREEN if success else RED, footer=footer)
    pause_and_return()


def _archive_and_split_ui():
    """Ultra-ratio LZMA/ZIP archiver for ANY file/folder + split/rejoin utility."""
    clear_screen()
    display_banner("UNIVERSAL ARCHIVER (ZIP / LZMA) & CHUNK REJOINER")
    print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Compress ANY File / Folder -> Ultra ZIP (LZMA / DEFLATE-9){RESET}")
    print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Compress Single File -> .XZ (Maximum LZMA Ratio){RESET}")
    print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Rejoin Split Parts (.part001 + .part002 -> Original File){RESET}")
    print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back{RESET}\n")

    ch = prompt_input("Select action [0-3]").strip()
    if ch == "1":
        raw = prompt_input("File or Folder path (0 to cancel)")
        if not raw or raw == "0":
            return
        target = _clean_path(raw)
        if not os.path.exists(target):
            print(f"{RED}[!] Path not found.{RESET}\n")
            pause_and_return()
            return

        print(f"  {RED}[1]{RESET} LZMA Ultra (Smallest Size)   {RED}[2]{RESET} DEFLATE-9 (Max Compatibility)")
        mc = prompt_input("Method [1-2, default=1]").strip() or "1"
        use_lzma = (mc == "1")

        out_zip = target.rstrip("\\/") + "_ultra.zip"
        orig_total = 0
        t0 = time.perf_counter()
        comp_mode = zipfile.ZIP_LZMA if use_lzma else zipfile.ZIP_DEFLATED
        kwargs = {} if use_lzma else {"compresslevel": 9}

        print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Packing archive...{RESET}")
        with zipfile.ZipFile(out_zip, "w", compression=comp_mode, **kwargs) as zf:
            if os.path.isfile(target):
                orig_total = os.path.getsize(target)
                zf.write(target, arcname=os.path.basename(target))
            else:
                parent = os.path.dirname(target)
                for root, _, files in os.walk(target):
                    for fn in files:
                        fp = os.path.join(root, fn)
                        orig_total += os.path.getsize(fp)
                        zf.write(fp, arcname=os.path.relpath(fp, parent))

        new_sz = os.path.getsize(out_zip)
        saved = max(0, orig_total - new_sz)
        pct = (saved / orig_total * 100.0) if orig_total else 0.0
        render_card(
            "[ ULTRA ARCHIVE CREATED ]",
            [
                ("Archive", out_zip, f"{GREEN}{BOLD}"),
                ("Method", "ZIP-LZMA Ultra" if use_lzma else "ZIP-DEFLATE Level 9", CYAN),
                ("Before -> After", f"{format_bytes(orig_total)} -> {format_bytes(new_sz)}", WHITE),
                ("Saved", f"{format_bytes(saved)} ({pct:.1f}%)", GREEN),
                ("Elapsed", f"{time.perf_counter() - t0:.2f}s", WHITE),
            ],
            GREEN,
        )
        pause_and_return()

    elif ch == "2":
        raw = prompt_input("Single file path for .xz compression (0 to cancel)")
        if not raw or raw == "0":
            return
        target = _clean_path(raw)
        if not os.path.isfile(target):
            print(f"{RED}[!] Regular file not found.{RESET}\n")
            pause_and_return()
            return
        out_xz = target + ".xz"
        orig_sz = os.path.getsize(target)
        t0 = time.perf_counter()
        print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Compressing with LZMA preset 9...{RESET}")
        with open(target, "rb") as fin, lzma.open(out_xz, "wb", preset=9) as fout:
            shutil.copyfileobj(fin, fout, length=65536)
        new_sz = os.path.getsize(out_xz)
        saved = max(0, orig_sz - new_sz)
        pct = (saved / orig_sz * 100.0) if orig_sz else 0.0
        render_card(
            "[ .XZ LZMA COMPRESSION COMPLETE ]",
            [
                ("Output File", out_xz, f"{GREEN}{BOLD}"),
                ("Before -> After", f"{format_bytes(orig_sz)} -> {format_bytes(new_sz)}", WHITE),
                ("Saved", f"{format_bytes(saved)} ({pct:.1f}%)", GREEN),
                ("Elapsed", f"{time.perf_counter() - t0:.2f}s", WHITE),
            ],
            GREEN,
        )
        pause_and_return()

    elif ch == "3":
        raw = prompt_input("Path to .part001 file (0 to cancel)")
        if not raw or raw == "0":
            return
        target = _clean_path(raw)
        try:
            out_path, cnt, total = rejoin_split_chunks(target)
            render_card(
                "[ CHUNKS REJOINED SUCCESSFULLY ]",
                [
                    ("Restored File", out_path, f"{GREEN}{BOLD}"),
                    ("Parts Merged", str(cnt), CYAN),
                    ("Total Size", format_bytes(total), WHITE),
                ],
                GREEN,
            )
        except Exception as exc:
            print(f"{RED}[!] Rejoin failed: {exc}{RESET}\n")
        pause_and_return()


def run():
    """Interactive menu for the Universal File & Media Compressor module."""
    try:
        while True:
            clear_screen()
            display_banner("UNIVERSAL FILE & TARGET-SIZE COMPRESSOR")
            print(f"  {RED}{BOLD}[1]{RESET} {GREEN}{BOLD}Target-Size Compressor (PDF / JPG / PNG / Office / Video / ALL -> e.g. 200KB){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Batch Image Compressor & Resizer (Quality Preset){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Batch Video Compressor (CRF Preset via FFmpeg){RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Universal Ultra-Archive (ZIP/LZMA/XZ) & Split-Chunk Rejoiner{RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select mode [0-4]")
            if choice == "1":
                _target_size_compressor_ui()
            elif choice == "2":
                _compress_images()
            elif choice == "3":
                _compress_videos()
            elif choice == "4":
                _archive_and_split_ui()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection. Choose 0-4.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
