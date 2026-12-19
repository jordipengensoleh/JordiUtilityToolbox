#!/usr/bin/env python3
"""
[25] Office Productivity: Pomodoro Focus Timer & Quick Reply Snippets
Creator: Jordi Si Kasep Soleh

Persist reusable office text snippets (email replies, WhatsApp reports, bank info)
and daily Pomodoro focus session counters in backups/office_productivity.json.
"""

import json
import os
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
    copy_to_clipboard,
    display_banner,
    get_app_dir,
    pause_and_return,
    prompt_input,
    trigger_alert,
)

_DATA_PATH = os.path.join(get_app_dir(), "backups", "office_productivity.json")

_DEFAULT_SNIPPETS = [
    {
        "title": "Follow-Up Email Sopan",
        "category": "Email",
        "body": (
            "Halo Bapak/Ibu,\n\n"
            "Izin menindaklanjuti dokumen/permintaan yang telah kami kirimkan sebelumnya. "
            "Mohon konfirmasinya apabila ada hal yang perlu kami lengkapi.\n\n"
            "Terima kasih."
        ),
    },
    {
        "title": "Konfirmasi File Diterima (WA)",
        "category": "WhatsApp",
        "body": "Baik, file sudah saya terima dengan jelas. Akan segera saya proses dan kabari kembali setelah selesai. Terima kasih.",
    },
    {
        "title": "Info Pembayaran Transfer",
        "category": "Finance",
        "body": "Pembayaran dapat ditransfer ke:\nBank: [Nama Bank]\nNo. Rekening: [Nomor Rekening]\nAtas Nama: [Nama Pemilik]\nMohon kirimkan bukti transfer setelah selesai.",
    },
]


def load_productivity_data():
    """Load persisted snippets and daily Pomodoro stats safely."""
    today = time.strftime("%Y-%m-%d")
    data = {
        "snippets": list(_DEFAULT_SNIPPETS),
        "pomodoro_date": today,
        "pomodoro_completed": 0,
        "daily_goal": "",
    }
    try:
        if os.path.isfile(_DATA_PATH):
            with open(_DATA_PATH, "r", encoding="utf-8") as fh:
                saved = json.load(fh)
            if isinstance(saved, dict):
                if isinstance(saved.get("snippets"), list):
                    data["snippets"] = saved["snippets"]
                if saved.get("pomodoro_date") == today:
                    data["pomodoro_completed"] = int(saved.get("pomodoro_completed", 0))
                    data["daily_goal"] = str(saved.get("daily_goal", ""))
    except Exception:
        pass
    return data


def save_productivity_data(data):
    """Persist snippets and Pomodoro counters to disk."""
    try:
        os.makedirs(os.path.dirname(_DATA_PATH), exist_ok=True)
        with open(_DATA_PATH, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
    except OSError:
        pass
    return data


def add_or_update_snippet(title, category, body, index=None):
    data = load_productivity_data()
    entry = {
        "title": title.strip() or "Untitled Snippet",
        "category": category.strip() or "General",
        "body": body.strip(),
    }
    if index is not None and 0 <= index < len(data["snippets"]):
        data["snippets"][index] = entry
    else:
        data["snippets"].append(entry)
    return save_productivity_data(data)


def delete_snippet(index):
    data = load_productivity_data()
    if 0 <= index < len(data["snippets"]):
        data["snippets"].pop(index)
        save_productivity_data(data)
    return data


def increment_pomodoro_count(daily_goal=None):
    data = load_productivity_data()
    data["pomodoro_date"] = time.strftime("%Y-%m-%d")
    data["pomodoro_completed"] = int(data.get("pomodoro_completed", 0)) + 1
    if daily_goal is not None:
        data["daily_goal"] = str(daily_goal)
    return save_productivity_data(data)


def run():
    """Interactive CLI workflow for [25] Pomodoro & Quick Reply Snippets."""
    try:
        while True:
            clear_screen()
            display_banner("OFFICE PRODUCTIVITY :: POMODORO & SNIPPETS")
            data = load_productivity_data()
            print(f"{CYAN}[*]{RESET} {WHITE}Completed Focus Sessions Today:{RESET} {GREEN}{BOLD}{data['pomodoro_completed']}{RESET}\n")
            print(f"  {RED}{BOLD}[1]{RESET} {WHITE}Start Pomodoro Focus Timer (25m / Custom){RESET}")
            print(f"  {RED}{BOLD}[2]{RESET} {WHITE}Quick Reply Snippets (Copy / Add){RESET}")
            print(f"  {RED}{BOLD}[0]{RESET} {CYAN}Back to Main Menu{RESET}\n")

            ch = prompt_input("Select option [0-2]").strip()
            if ch in ("0", "back", "exit", "menu"):
                return
            if ch == "1":
                mins = int(prompt_input("Focus duration in minutes [25]").strip() or "25")
                total_s = max(10, mins * 60)
                print(f"\n{GREEN}[*] Focus timer started for {mins}m. Press Ctrl+C to stop early.{RESET}")
                try:
                    for rem in range(total_s, 0, -1):
                        m, s = divmod(rem, 60)
                        print(f"\r  Remaining: {CYAN}{BOLD}{m:02d}:{s:02d}{RESET}   ", end="", flush=True)
                        time.sleep(1)
                    print(f"\n\n{GREEN}{BOLD}[+] Session complete! Time for a short break.{RESET}\n")
                    increment_pomodoro_count()
                    trigger_alert("JORDI Pomodoro", "Focus session complete! Take a short break.")
                except KeyboardInterrupt:
                    print(f"\n{YELLOW}[!] Timer stopped early.{RESET}\n")
                pause_and_return()
            elif ch == "2":
                snips = data["snippets"]
                print()
                for idx, sn in enumerate(snips, 1):
                    print(f"  {RED}[{idx}]{RESET} [{sn['category']}] {WHITE}{sn['title']}{RESET}")
                pick = prompt_input("Enter number to Copy, 'add' to create new, or 0 to go back").strip()
                if pick.lower() == "add":
                    t = prompt_input("Snippet title")
                    c = prompt_input("Category (Email / WhatsApp / Finance)") or "General"
                    b = prompt_input("Snippet body text")
                    if t and b:
                        add_or_update_snippet(t, c, b)
                        print(f"{GREEN}[+] Snippet saved.{RESET}")
                elif pick.isdigit() and 1 <= int(pick) <= len(snips):
                    sn = snips[int(pick) - 1]
                    copy_to_clipboard(sn["body"])
                    print(f"{GREEN}[+] Copied '{sn['title']}' to clipboard.{RESET}")
                pause_and_return()
    except (KeyboardInterrupt, EOFError):
        print()
