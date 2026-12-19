#!/usr/bin/env python3
"""
[14] Media Studio Toolkit: Batch Image Format Converter, Images-to-PDF Merger,
     Batch Watermark Tool, Video Trimmer, Audio Extractor, and Video-to-GIF
Created By: Jordi Si Kasep Soleh

Powered by Pillow (images/PDF/watermark) and FFmpeg / imageio-ffmpeg (video/audio/GIF).
"""

import os
import re
import subprocess
import time

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps  # type: ignore

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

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
    pause_and_return,
    prompt_input,
    render_card,
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
FORMAT_META = {
    "jpg": ("JPEG", ".jpg"),
    "jpeg": ("JPEG", ".jpg"),
    "png": ("PNG", ".png"),
    "webp": ("WEBP", ".webp"),
    "bmp": ("BMP", ".bmp"),
    "ico": ("ICO", ".ico"),
}


def _clean_path(raw):
    return raw.strip().strip('"').strip("'")


def _natural_sort_key(text):
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", text)]


def _collect_images(target):
    if os.path.isfile(target):
        return [target]
    if os.path.isdir(target):
        files = []
        for name in sorted(os.listdir(target), key=_natural_sort_key):
            full = os.path.join(target, name)
            if os.path.isfile(full) and os.path.splitext(name)[1].lower() in IMAGE_EXTS:
                files.append(full)
        return files
    return []


def _load_watermark_font(size_px):
    """Find a crisp system TrueType font across Windows, Linux, and Android/Termux."""
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/system/fonts/Roboto-Bold.ttf",
        "/system/fonts/DroidSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size_px)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size_px)
    except TypeError:
        return ImageFont.load_default()


# ==============================================================================
# [1] BATCH IMAGE FORMAT CONVERTER
# ==============================================================================
def convert_image_format(src_path, dst_path, target_fmt="webp", quality=90):
    """Convert an image cleanly to target_fmt (jpg, png, webp, bmp, ico)."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")
    pil_fmt, _ = FORMAT_META[target_fmt.lower()]

    with Image.open(src_path) as img:
        img = ImageOps.exif_transpose(img)

        if pil_fmt in ("JPEG", "BMP"):
            if img.mode in ("RGBA", "LA", "P"):
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                out_img = bg
            else:
                out_img = img.convert("RGB")
        elif pil_fmt == "ICO":
            out_img = img.convert("RGBA")
            out_img.thumbnail((256, 256), Image.Resampling.LANCZOS)
        else:
            out_img = img.copy()

        kwargs = {}
        if pil_fmt == "JPEG":
            kwargs = {"quality": quality, "optimize": True}
        elif pil_fmt == "WEBP":
            kwargs = {"quality": quality, "method": 4}
        elif pil_fmt == "PNG":
            kwargs = {"optimize": True}
        elif pil_fmt == "ICO":
            kwargs = {"sizes": [(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)]}

        out_img.save(dst_path, format=pil_fmt, **kwargs)


def _image_converter_ui():
    if not HAS_PILLOW:
        print(f"{YELLOW}[!] Pillow is required. Install via Dependency Manager [D].{RESET}\n")
        pause_and_return()
        return

    clear_screen()
    display_banner("MEDIA STUDIO :: BATCH IMAGE CONVERTER")
    target = _clean_path(prompt_input("Image file or Folder path (0 to cancel)"))
    if not target or target == "0":
        return
    files = _collect_images(target)
    if not files:
        print(f"{RED}[!] No supported images found at '{target}'.{RESET}\n")
        pause_and_return()
        return

    print(
        f"\n{GREEN}[+]{RESET} {WHITE}Found {len(files)} image(s). Target format:{RESET}\n"
        f"  {RED}[1]{RESET} WEBP   {RED}[2]{RESET} PNG   {RED}[3]{RESET} JPG   {RED}[4]{RESET} BMP   {RED}[5]{RESET} ICO"
    )
    fc = prompt_input("Select format [1-5, default=1]").strip() or "1"
    fmt_key = {"1": "webp", "2": "png", "3": "jpg", "4": "bmp", "5": "ico"}.get(fc, "webp")
    _, ext = FORMAT_META[fmt_key]

    quality = 90
    if fmt_key in ("jpg", "webp"):
        q_raw = prompt_input("Quality 10-100 [default=90]").strip()
        if q_raw.isdigit() and 10 <= int(q_raw) <= 100:
            quality = int(q_raw)

    base_dir = os.path.dirname(os.path.abspath(files[0])) if len(files) == 1 else os.path.abspath(target)
    out_dir = os.path.join(base_dir, f"converted_{fmt_key}")
    os.makedirs(out_dir, exist_ok=True)

    converted = 0
    errors = 0
    orig_bytes = 0
    new_bytes = 0
    for fpath in files:
        stem = os.path.splitext(os.path.basename(fpath))[0]
        dst = os.path.join(out_dir, f"{stem}{ext}")
        try:
            orig_bytes += os.path.getsize(fpath)
            convert_image_format(fpath, dst, fmt_key, quality)
            new_bytes += os.path.getsize(dst)
            converted += 1
        except Exception as exc:
            errors += 1
            print(f"{RED}[!] Failed {os.path.basename(fpath)}: {exc}{RESET}")

    render_card(
        "[ IMAGE CONVERSION COMPLETE ]",
        [
            ("Converted", f"{converted} / {len(files)} image(s)", f"{GREEN}{BOLD}"),
            ("Target Format", fmt_key.upper(), CYAN),
            ("Size Change", f"{format_bytes(orig_bytes)} -> {format_bytes(new_bytes)}", WHITE),
            ("Output Folder", out_dir, CYAN),
            ("Errors", str(errors), RED if errors else GREEN),
        ],
        GREEN if converted else RED,
    )
    pause_and_return()


# ==============================================================================
# [2] IMAGES TO PDF MERGER
# ==============================================================================
def merge_images_to_pdf(image_paths, out_pdf):
    """Merge a list of image paths into a single multi-page PDF using Pillow."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")
    if not image_paths:
        raise ValueError("No images provided.")

    pages = []
    try:
        for path in image_paths:
            with Image.open(path) as img:
                img = ImageOps.exif_transpose(img)
                if img.mode in ("RGBA", "LA", "P"):
                    rgba = img.convert("RGBA")
                    bg = Image.new("RGB", rgba.size, (255, 255, 255))
                    bg.paste(rgba, mask=rgba.split()[-1])
                    pages.append(bg)
                else:
                    pages.append(img.convert("RGB"))

        first, rest = pages[0], pages[1:]
        first.save(out_pdf, "PDF", resolution=150.0, save_all=True, append_images=rest)
    finally:
        for p in pages:
            try:
                p.close()
            except Exception:
                pass

    return len(image_paths), os.path.getsize(out_pdf)


def _images_to_pdf_ui():
    if not HAS_PILLOW:
        print(f"{YELLOW}[!] Pillow is required. Install via Dependency Manager [D].{RESET}\n")
        pause_and_return()
        return

    clear_screen()
    display_banner("MEDIA STUDIO :: IMAGES TO PDF MERGER")
    folder = _clean_path(prompt_input("Folder containing images (0 to cancel)"))
    if not folder or folder == "0":
        return
    files = _collect_images(folder)
    if not files:
        print(f"{RED}[!] No supported images found.{RESET}\n")
        pause_and_return()
        return

    default_pdf = os.path.join(
        os.path.abspath(folder) if os.path.isdir(folder) else os.path.dirname(os.path.abspath(folder)),
        "merged_images.pdf",
    )
    out_raw = _clean_path(prompt_input(f"Output PDF path (Enter for {os.path.basename(default_pdf)})"))
    out_pdf = out_raw or default_pdf
    if not out_pdf.lower().endswith(".pdf"):
        out_pdf += ".pdf"

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Merging {len(files)} image(s) in natural filename order...{RESET}")
    try:
        pages, sz = merge_images_to_pdf(files, out_pdf)
        render_card(
            "[ PDF MERGED SUCCESSFULLY ]",
            [
                ("Total Pages", str(pages), f"{GREEN}{BOLD}"),
                ("PDF Size", format_bytes(sz), WHITE),
                ("Saved To", out_pdf, CYAN),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] PDF merge failed: {exc}{RESET}\n")
    pause_and_return()


# ==============================================================================
# [3] BATCH TEXT WATERMARK TOOL
# ==============================================================================
def apply_text_watermark(src_path, dst_path, text, position="bottom-right", opacity=55):
    """Render a translucent text watermark with subtle drop shadow onto an image."""
    if not HAS_PILLOW:
        raise RuntimeError("Pillow is not installed.")

    with Image.open(src_path) as img:
        img = ImageOps.exif_transpose(img)
        orig_mode = img.mode
        base = img.convert("RGBA")
        w, h = base.size

        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        font_size = max(16, int(min(w, h) * 0.045))
        font = _load_watermark_font(font_size)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]

        # Scale down slightly if text is wider than 85% of image width
        if tw > int(w * 0.85) and font_size > 14:
            font_size = max(12, int(font_size * (w * 0.85) / max(1, tw)))
            font = _load_watermark_font(font_size)
            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]

        margin = max(14, int(min(w, h) * 0.03))
        if position == "top-left":
            x, y = margin, margin
        elif position == "top-right":
            x, y = w - tw - margin, margin
        elif position == "bottom-left":
            x, y = margin, h - th - margin
        elif position == "center":
            x, y = (w - tw) // 2, (h - th) // 2
        else:  # bottom-right
            x, y = w - tw - margin, h - th - margin

        alpha = max(20, min(255, int((opacity / 100.0) * 255)))
        shadow_alpha = max(15, int(alpha * 0.7))
        shadow_off = max(1, font_size // 18)

        draw.text((x + shadow_off, y + shadow_off), text, font=font, fill=(0, 0, 0, shadow_alpha))
        draw.text((x, y), text, font=font, fill=(255, 255, 255, alpha))

        watermarked = Image.alpha_composite(base, overlay)
        ext = os.path.splitext(dst_path)[1].lower()
        if ext in (".jpg", ".jpeg", ".bmp"):
            watermarked.convert("RGB").save(dst_path, quality=92)
        elif orig_mode != "RGBA" and ext == ".webp":
            watermarked.convert("RGB").save(dst_path, quality=92)
        else:
            watermarked.save(dst_path)


def _watermark_ui():
    if not HAS_PILLOW:
        print(f"{YELLOW}[!] Pillow is required. Install via Dependency Manager [D].{RESET}\n")
        pause_and_return()
        return

    clear_screen()
    display_banner("MEDIA STUDIO :: BATCH TEXT WATERMARK")
    target = _clean_path(prompt_input("Image file or Folder path (0 to cancel)"))
    if not target or target == "0":
        return
    files = _collect_images(target)
    if not files:
        print(f"{RED}[!] No supported images found.{RESET}\n")
        pause_and_return()
        return

    wm_text = prompt_input(f"Watermark text [Enter for '© {OPERATOR_NAME}']") or f"© {OPERATOR_NAME}"
    print(
        f"  {RED}[1]{RESET} Bottom-Right  {RED}[2]{RESET} Bottom-Left  "
        f"{RED}[3]{RESET} Center  {RED}[4]{RESET} Top-Right  {RED}[5]{RESET} Top-Left"
    )
    pos_c = prompt_input("Position [1-5, default=1]").strip() or "1"
    pos = {
        "1": "bottom-right",
        "2": "bottom-left",
        "3": "center",
        "4": "top-right",
        "5": "top-left",
    }.get(pos_c, "bottom-right")

    op_raw = prompt_input("Opacity % (15-100) [default=55]").strip()
    opacity = int(op_raw) if op_raw.isdigit() and 15 <= int(op_raw) <= 100 else 55

    base_dir = os.path.dirname(os.path.abspath(files[0])) if len(files) == 1 else os.path.abspath(target)
    out_dir = os.path.join(base_dir, "watermarked")
    os.makedirs(out_dir, exist_ok=True)

    done = 0
    errors = 0
    for fpath in files:
        dst = os.path.join(out_dir, os.path.basename(fpath))
        try:
            apply_text_watermark(fpath, dst, wm_text, pos, opacity)
            done += 1
        except Exception as exc:
            errors += 1
            print(f"{RED}[!] Failed {os.path.basename(fpath)}: {exc}{RESET}")

    render_card(
        "[ WATERMARKING COMPLETE ]",
        [
            ("Processed", f"{done} / {len(files)} image(s)", f"{GREEN}{BOLD}"),
            ("Watermark", f"'{wm_text}' ({pos}, {opacity}%)", WHITE),
            ("Output Folder", out_dir, CYAN),
            ("Errors", str(errors), RED if errors else GREEN),
        ],
        GREEN if done else RED,
    )
    pause_and_return()


# ==============================================================================
# [4] VIDEO TRIMMER, [5] AUDIO EXTRACTOR, [6] VIDEO TO GIF (FFMPEG)
# ==============================================================================
def _require_ffmpeg():
    exe = get_ffmpeg_path()
    if not exe:
        print(f"{YELLOW}[!] FFmpeg is required. Install it via Dependency Manager [D].{RESET}\n")
        pause_and_return()
    return exe


def trim_video(src_path, dst_path, start_time, end_time=None, duration=None, accurate=False):
    """Trim video segment via FFmpeg (fast stream copy or accurate re-encode)."""
    ff = get_ffmpeg_path()
    if not ff:
        raise RuntimeError("FFmpeg not found.")

    cmd = [ff, "-y", "-ss", str(start_time), "-i", src_path]
    if duration:
        cmd.extend(["-t", str(duration)])
    elif end_time:
        cmd.extend(["-to", str(end_time)])

    if accurate:
        cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.extend(["-c", "copy"])
    cmd.append(dst_path)

    proc = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW_FLAGS)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[-260:] or f"FFmpeg exited with code {proc.returncode}")
    return os.path.getsize(dst_path)


def extract_audio(src_path, dst_path, fmt="mp3", bitrate="192k"):
    """Extract audio track from local video via FFmpeg."""
    ff = get_ffmpeg_path()
    if not ff:
        raise RuntimeError("FFmpeg not found.")

    cmd = [ff, "-y", "-i", src_path, "-vn"]
    f = fmt.lower()
    if f == "mp3":
        cmd.extend(["-acodec", "libmp3lame", "-ab", bitrate])
    elif f == "m4a":
        cmd.extend(["-acodec", "aac", "-ab", bitrate])
    else:  # wav
        cmd.extend(["-acodec", "pcm_s16le"])
    cmd.append(dst_path)

    proc = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW_FLAGS)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[-260:] or f"FFmpeg exited with code {proc.returncode}")
    return os.path.getsize(dst_path)


def convert_video_to_gif(src_path, dst_path, start_time="0", duration="5", fps=12, width=480):
    """Convert a video clip to a crisp palette-optimized animated GIF."""
    ff = get_ffmpeg_path()
    if not ff:
        raise RuntimeError("FFmpeg not found.")

    vf = (
        f"fps={fps},scale={width}:-1:flags=lanczos,"
        f"split[s0][s1];[s0]palettegen=stats_mode=diff[p];"
        f"[s1][p]paletteuse=dither=bayer:bayer_scale=5"
    )
    cmd = [
        ff, "-y",
        "-ss", str(start_time),
        "-t", str(duration),
        "-i", src_path,
        "-vf", vf,
        "-loop", "0",
        dst_path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW_FLAGS)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[-260:] or f"FFmpeg exited with code {proc.returncode}")
    return os.path.getsize(dst_path)


def _video_trimmer_ui():
    clear_screen()
    display_banner("MEDIA STUDIO :: VIDEO TRIMMER")
    if not _require_ffmpeg():
        return

    src = _clean_path(prompt_input("Video file path (0 to cancel)"))
    if not src or src == "0" or not os.path.isfile(src):
        if src and src != "0":
            print(f"{RED}[!] File not found.{RESET}\n")
            pause_and_return()
        return

    start_t = prompt_input("Start time (e.g. 00:00:05 or 5) [default=0]") or "0"
    dur_t = prompt_input("Duration in seconds (e.g. 15, or leave blank to use End Time)")
    end_t = None
    if not dur_t:
        end_t = prompt_input("End time from start of clip (e.g. 00:00:30)")
        if not end_t:
            print(f"{YELLOW}[!] Provide either Duration or End Time.{RESET}\n")
            pause_and_return()
            return

    print(
        f"  {RED}[1]{RESET} Fast Lossless Copy (Instant)   "
        f"{RED}[2]{RESET} Accurate Re-Encode (H.264)"
    )
    mc = prompt_input("Mode [1-2, default=1]").strip() or "1"
    accurate = (mc == "2")

    base, ext = os.path.splitext(src)
    dst = f"{base}_trimmed{ext or '.mp4'}"

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Trimming video via FFmpeg...{RESET}")
    t0 = time.perf_counter()
    try:
        sz = trim_video(src, dst, start_t, end_time=end_t, duration=dur_t or None, accurate=accurate)
        render_card(
            "[ VIDEO TRIMMED SUCCESSFULLY ]",
            [
                ("Output File", dst, f"{GREEN}{BOLD}"),
                ("Output Size", format_bytes(sz), WHITE),
                ("Mode", "Accurate Re-Encode" if accurate else "Fast Stream Copy", CYAN),
                ("Elapsed", f"{time.perf_counter() - t0:.2f}s", WHITE),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] Trim failed: {exc}{RESET}\n")
    pause_and_return()


def _audio_extractor_ui():
    clear_screen()
    display_banner("MEDIA STUDIO :: VIDEO TO AUDIO EXTRACTOR")
    if not _require_ffmpeg():
        return

    src = _clean_path(prompt_input("Video file path (0 to cancel)"))
    if not src or src == "0" or not os.path.isfile(src):
        if src and src != "0":
            print(f"{RED}[!] File not found.{RESET}\n")
            pause_and_return()
        return

    print(
        f"  {RED}[1]{RESET} MP3 (192k)   {RED}[2]{RESET} MP3 (320k HQ)   "
        f"{RED}[3]{RESET} M4A (AAC)    {RED}[4]{RESET} WAV (Lossless)"
    )
    fc = prompt_input("Output format [1-4, default=1]").strip() or "1"
    fmt_cfg = {
        "1": ("mp3", "192k"),
        "2": ("mp3", "320k"),
        "3": ("m4a", "192k"),
        "4": ("wav", "lossless"),
    }.get(fc, ("mp3", "192k"))

    base, _ = os.path.splitext(src)
    dst = f"{base}.{fmt_cfg[0]}"

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Extracting {fmt_cfg[0].upper()} audio track...{RESET}")
    t0 = time.perf_counter()
    try:
        sz = extract_audio(src, dst, fmt=fmt_cfg[0], bitrate=fmt_cfg[1])
        render_card(
            "[ AUDIO EXTRACTED SUCCESSFULLY ]",
            [
                ("Output Audio", dst, f"{GREEN}{BOLD}"),
                ("Format", f"{fmt_cfg[0].upper()} ({fmt_cfg[1]})", CYAN),
                ("File Size", format_bytes(sz), WHITE),
                ("Elapsed", f"{time.perf_counter() - t0:.2f}s", WHITE),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] Audio extraction failed: {exc}{RESET}\n")
    pause_and_return()


def _video_to_gif_ui():
    clear_screen()
    display_banner("MEDIA STUDIO :: VIDEO TO ANIMATED GIF")
    if not _require_ffmpeg():
        return

    src = _clean_path(prompt_input("Video file path (0 to cancel)"))
    if not src or src == "0" or not os.path.isfile(src):
        if src and src != "0":
            print(f"{RED}[!] File not found.{RESET}\n")
            pause_and_return()
        return

    start_t = prompt_input("Start time (e.g. 00:00:02 or 2) [default=0]") or "0"
    dur_t = prompt_input("GIF duration in seconds [default=5]") or "5"
    fps_s = prompt_input("FPS (5-24) [default=12]").strip()
    width_s = prompt_input("Width in pixels (240-960) [default=480]").strip()

    fps = int(fps_s) if fps_s.isdigit() and 5 <= int(fps_s) <= 24 else 12
    width = int(width_s) if width_s.isdigit() and 240 <= int(width_s) <= 960 else 480

    base, _ = os.path.splitext(src)
    dst = f"{base}.gif"

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Generating palette-optimized GIF ({width}px @ {fps} FPS)...{RESET}")
    t0 = time.perf_counter()
    try:
        sz = convert_video_to_gif(src, dst, start_t, dur_t, fps=fps, width=width)
        render_card(
            "[ ANIMATED GIF CREATED ]",
            [
                ("Output GIF", dst, f"{GREEN}{BOLD}"),
                ("Settings", f"{width}px width | {fps} FPS | {dur_t}s from {start_t}", CYAN),
                ("File Size", format_bytes(sz), WHITE),
                ("Elapsed", f"{time.perf_counter() - t0:.2f}s", WHITE),
            ],
            GREEN,
        )
    except Exception as exc:
        print(f"{RED}[!] GIF conversion failed: {exc}{RESET}\n")
    pause_and_return()


# ==============================================================================
# MODULE ENTRYPOINT
# ==============================================================================
def run():
    """Interactive Media Studio hub."""
    try:
        while True:
            clear_screen()
            display_banner("MEDIA STUDIO :: IMAGES, PDF & VIDEO TOOLKIT")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Batch Image Format Converter (WEBP / PNG / JPG / BMP / ICO){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Images to PDF Merger (Combine Folder into 1 PDF){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Batch Text Watermark Tool (Auto-Scaled Translucent Stamp){RESET}")
            print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Video Trimmer (Cut Start -> End / Fast or Accurate){RESET}")
            print(f"  {RED}{BOLD}[5]{RESET} {WHITE}Video to Audio Extractor (MP3 / M4A / WAV){RESET}")
            print(f"  {RED}{BOLD}[6]{RESET} {WHITE}Video to Animated GIF Converter (Palette-Optimized){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select studio tool [0-6]").lower()
            if choice == "1":
                _image_converter_ui()
            elif choice == "2":
                _images_to_pdf_ui()
            elif choice == "3":
                _watermark_ui()
            elif choice == "4":
                _video_trimmer_ui()
            elif choice == "5":
                _audio_extractor_ui()
            elif choice == "6":
                _video_to_gif_ui()
            elif choice in ("0", "back", "menu", "exit"):
                return
            else:
                print(f"{YELLOW}[!] Invalid selection.{RESET}")
                time.sleep(0.8)
    except (KeyboardInterrupt, EOFError):
        print()
