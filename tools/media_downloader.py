#!/usr/bin/env python3
"""
[7] Media & Audio Downloader Module (Video / MP3)
Created By: Jordi Si Kasep Soleh

Uses yt-dlp (and optional FFmpeg / imageio-ffmpeg) to download videos or
extract high-quality MP3 audio straight from the terminal with zero pop-ups.
"""

import os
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
    format_duration,
    get_downloads_dir,
    get_ffmpeg_path,
    get_wib_timestamp,
    is_termux,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
)


def _progress_hook(status_dict):
    """Render live single-line download progress for yt-dlp."""
    status = status_dict.get("status")
    if status == "downloading":
        total = status_dict.get("total_bytes") or status_dict.get("total_bytes_estimate") or 0
        downloaded = status_dict.get("downloaded_bytes") or 0
        speed = status_dict.get("speed") or 0
        eta = status_dict.get("eta")

        pct = (downloaded / total * 100.0) if total else 0.0
        filled = int((min(100.0, pct) / 100.0) * 16)
        bar = "#" * filled + "." * (16 - filled)
        spd_str = f"{format_bytes(speed)}/s" if speed else "---"
        eta_str = f"{eta}s" if eta is not None else "--"

        sys.stdout.write(
            f"\r{RED}{BOLD}[*]{RESET} {CYAN}[{bar}]{RESET} "
            f"{WHITE}{BOLD}{pct:5.1f}%{RESET} | {GREEN}{spd_str:<11}{RESET} | ETA {eta_str:<5}  "
        )
        sys.stdout.flush()
    elif status == "finished":
        sys.stdout.write("\r" + (" " * 76) + "\r")
        sys.stdout.flush()
        print(f"{GREEN}{BOLD}[+]{RESET} {WHITE}Download complete. Finalizing media stream...{RESET}")


def _inspect_media(yt_dlp, url):
    """Fetch metadata without downloading."""
    footer = f"Inspected by {OPERATOR_NAME}"
    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Fetching media metadata...{RESET}")
    opts = {"quiet": True, "no_warnings": True, "skip_download": True}

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        rows = [
            ("Title", info.get("title") or "Unknown", f"{WHITE}{BOLD}"),
            ("Channel", info.get("uploader") or info.get("channel") or "Unknown", CYAN),
            ("Duration", format_duration(info.get("duration") or 0), WHITE),
            ("Platform", info.get("extractor_key") or "Web", WHITE),
            ("Formats", f"{len(info.get('formats') or [])} available stream(s)", GREEN),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ MEDIA STREAM METADATA ]", rows, CYAN, footer=footer)
    except Exception as exc:
        rows = [
            ("Status", "METADATA FETCH FAILED", f"{RED}{BOLD}"),
            ("Detail", str(exc), YELLOW),
            ("Checked At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ MEDIA INSPECTOR ERROR ]", rows, RED, footer=footer)


def _download_media(yt_dlp, url, mode, output_dir):
    """Download video or audio using yt-dlp."""
    footer = f"Downloaded by {OPERATOR_NAME}"
    ffmpeg_exe = get_ffmpeg_path()
    os.makedirs(output_dir, exist_ok=True)

    ydl_opts = {
        "outtmpl": os.path.join(output_dir, "%(title).120s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [_progress_hook],
    }
    if ffmpeg_exe:
        ydl_opts["ffmpeg_location"] = ffmpeg_exe

    if mode == "video":
        print(f"\n  {RED}{BOLD}[1]{RESET} {WHITE}Best Available Quality{RESET}")
        print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Full HD (1080p Max){RESET}")
        print(f"  {RED}{BOLD}[3]{RESET} {WHITE}HD (720p Max){RESET}")
        print(f"  {RED}{BOLD}[4]{RESET} {WHITE}Data Saver (480p Max){RESET}")
        q = prompt_input("Select quality [1-4]") or "1"

        if ffmpeg_exe:
            fmt_map = {
                "1": "bestvideo+bestaudio/best",
                "2": "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
                "3": "bestvideo[height<=720]+bestaudio/best[height<=720]/best",
                "4": "bestvideo[height<=480]+bestaudio/best[height<=480]/best",
            }
            ydl_opts["format"] = fmt_map.get(q, fmt_map["1"])
            ydl_opts["merge_output_format"] = "mp4"
        else:
            # Progressive single-stream fallback when FFmpeg is unavailable
            fmt_map = {
                "1": "best[ext=mp4]/best",
                "2": "best[height<=1080][ext=mp4]/best[height<=1080]/best",
                "3": "best[height<=720][ext=mp4]/best[height<=720]/best",
                "4": "best[height<=480][ext=mp4]/best[height<=480]/best",
            }
            ydl_opts["format"] = fmt_map.get(q, fmt_map["1"])
            print(
                f"{YELLOW}[!] FFmpeg not detected — downloading single combined stream "
                f"(install FFmpeg via Menu [D] for 1080p+ merging).{RESET}"
            )
    else:
        # Audio mode
        ydl_opts["format"] = "bestaudio/best"
        if ffmpeg_exe:
            ydl_opts["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "320",
                }
            ]
        else:
            print(
                f"{YELLOW}[!] FFmpeg not detected — saving native audio stream (M4A/WebM). "
                f"Install FFmpeg via Menu [D] for MP3 conversion.{RESET}"
            )

    print(f"\n{CYAN}{BOLD}[*]{RESET} {WHITE}Connecting to media source...{RESET}")
    start_t = time.perf_counter()

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get("title") or "Unknown Media"
            duration = format_duration(info.get("duration") or 0)
            filepath = ydl.prepare_filename(info)

            # Resolve post-processed filename if converted to mp3/mp4
            if mode == "audio" and ffmpeg_exe:
                candidate = os.path.splitext(filepath)[0] + ".mp3"
                if os.path.exists(candidate):
                    filepath = candidate
            elif mode == "video" and ffmpeg_exe:
                candidate = os.path.splitext(filepath)[0] + ".mp4"
                if os.path.exists(candidate):
                    filepath = candidate

        size_str = format_bytes(os.path.getsize(filepath)) if os.path.exists(filepath) else "Saved"
        elapsed = time.perf_counter() - start_t

        rows = [
            ("Title", title, f"{WHITE}{BOLD}"),
            ("Mode", "VIDEO (MP4)" if mode == "video" else ("AUDIO (MP3 320k)" if ffmpeg_exe else "AUDIO (NATIVE)"), CYAN),
            ("Duration", duration, WHITE),
            ("File Size", size_str, f"{GREEN}{BOLD}"),
            ("Saved To", filepath, WHITE),
            ("Elapsed", f"{elapsed:.2f} sec", WHITE),
            ("Finished At", get_wib_timestamp(), CYAN),
        ]
        render_card("[ MEDIA DOWNLOAD COMPLETE ]", rows, GREEN, footer=footer)
    except Exception as exc:
        sys.stdout.write("\r" + (" " * 76) + "\r")
        sys.stdout.flush()
        rows = [
            ("Status", "DOWNLOAD FAILED", f"{RED}{BOLD}"),
            ("Detail", str(exc), YELLOW),
            ("Timestamp", get_wib_timestamp(), CYAN),
        ]
        render_card("[ MEDIA DOWNLOADER ERROR ]", rows, RED, footer=footer)


def run():
    """Interactive menu for the Media & Audio Downloader module."""
    footer = f"Powered by {OPERATOR_NAME}"
    default_out = os.path.join(get_downloads_dir(), "JordiMedia")

    try:
        import yt_dlp  # type: ignore
    except ImportError:
        clear_screen()
        display_banner("MEDIA & AUDIO DOWNLOADER (VIDEO / MP3)")
        rows = [
            ("Status", "DEPENDENCY MISSING", f"{RED}{BOLD}"),
            ("Required", "yt-dlp (and optional FFmpeg for MP3 extraction)", YELLOW),
            ("Fix", "Open Menu [D] Dependency Manager or run: pip install yt-dlp", WHITE),
        ]
        render_card("[ MEDIA DOWNLOADER :: MISSING LIBRARY ]", rows, RED, footer=footer)
        pause_and_return()
        return

    try:
        while True:
            clear_screen()
            display_banner("MEDIA & AUDIO DOWNLOADER (VIDEO / MP3)")
            ff_status = f"{GREEN}READY{RESET}" if get_ffmpeg_path() else f"{YELLOW}MISSING (MP3/1080p merge limited){RESET}"
            print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}FFmpeg Status :{RESET} {ff_status}")
            print(f"{CYAN}{BOLD}[*]{RESET} {WHITE}Output Folder :{RESET} {CYAN}{default_out}{RESET}\n")

            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Download Video (MP4){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Extract Audio (High-Quality MP3){RESET}")
            print(f"  {RED}{BOLD}[3]{RESET} {WHITE}Inspect Media Link Info{RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            choice = prompt_input("Select mode [0-3]")
            if choice in ("0", "back", "menu", "exit"):
                return
            if choice not in ("1", "2", "3"):
                print(f"{YELLOW}[!] Invalid selection. Choose 0-3.{RESET}")
                time.sleep(0.8)
                continue

            url = prompt_input("Insert link")
            if not url or url.lower() in ("0", "back"):
                continue

            if choice == "3":
                _inspect_media(yt_dlp, url)
            else:
                custom_out = prompt_input("Output folder (Enter for default)")
                out_dir = (
                    os.path.abspath(os.path.expanduser(custom_out.strip('"').strip("'")))
                    if custom_out
                    else default_out
                )
                _download_media(yt_dlp, url, "video" if choice == "1" else "audio", out_dir)

            if not prompt_yes_no("Process another media link?"):
                return
    except (KeyboardInterrupt, EOFError):
        print()
