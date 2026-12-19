#!/usr/bin/env python3
"""
[8] Product Price & Discount Tracker Module
Created By: Jordi Si Kasep Soleh

Fetches product pages and extracts price data using Schema.org JSON-LD,
OpenGraph/meta tags, and currency pattern matching. Alerts when the price
drops to or below the user's target threshold.
"""

import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from tools.ui import (
    BOLD,
    CYAN,
    DEFAULT_HEADERS,
    GREEN,
    OPERATOR_NAME,
    RED,
    RESET,
    WHITE,
    YELLOW,
    clear_screen,
    display_banner,
    get_wib_timestamp,
    pause_and_return,
    prompt_input,
    prompt_yes_no,
    render_card,
    scanning_animation,
    trigger_alert,
)


def _parse_number(raw_val):
    """Parse flexible currency numbers like '1.499.000', '1,299.99', or '49.90'."""
    if isinstance(raw_val, (int, float)):
        return float(raw_val)

    text = str(raw_val).strip()
    cleaned = re.sub(r"[^\d.,]", "", text)
    if not cleaned:
        return None

    # Handle European / Indonesian thousand dots vs decimals
    if "." in cleaned and "," in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            # e.g. 1.250.000,50
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            # e.g. 1,250,000.50
            cleaned = cleaned.replace(",", "")
    elif "." in cleaned:
        parts = cleaned.split(".")
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
            # Thousand separators like 150.000 or 1.250.000
            cleaned = cleaned.replace(".", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
            cleaned = cleaned.replace(",", "")
        else:
            cleaned = cleaned.replace(",", ".")

    try:
        val = float(cleaned)
        return val if val > 0 else None
    except ValueError:
        return None


def _format_currency(amount, currency=""):
    """Format price nicely according to currency."""
    cur = (currency or "").upper()
    if cur in ("IDR", "RP") or (not cur and amount >= 1000 and amount.is_integer()):
        return f"Rp {amount:,.0f}".replace(",", ".")
    if cur in ("USD", "$"):
        return f"${amount:,.2f}"
    if cur:
        return f"{cur} {amount:,.2f}"
    return f"{amount:,.2f}"


def _extract_from_jsonld(html_text):
    """Search application/ld+json blocks for schema.org Product price."""
    scripts = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    def _walk(node):
        if isinstance(node, list):
            for item in node:
                res = _walk(item)
                if res:
                    return res
            return None
        if not isinstance(node, dict):
            return None

        node_type = node.get("@type", "")
        types = node_type if isinstance(node_type, list) else [node_type]
        if any(str(t).lower() == "product" for t in types):
            title = node.get("name")
            offers = node.get("offers")
            offer_list = offers if isinstance(offers, list) else ([offers] if isinstance(offers, dict) else [])
            for offer in offer_list:
                if not isinstance(offer, dict):
                    continue
                raw_price = offer.get("price") or offer.get("lowPrice")
                price = _parse_number(raw_price) if raw_price is not None else None
                if price is not None:
                    currency = offer.get("priceCurrency") or ""
                    return title, price, str(currency), "JSON-LD (Schema.org)"

        for val in node.values():
            if isinstance(val, (dict, list)):
                res = _walk(val)
                if res:
                    return res
        return None

    for raw in scripts:
        try:
            parsed = json.loads(raw.strip())
            found = _walk(parsed)
            if found:
                return found
        except Exception:
            continue
    return None


def _extract_from_meta(html_text):
    """Extract price from OpenGraph / product meta tags or itemprop attributes."""
    meta_patterns = [
        r'<meta[^>]+(?:property|name)=["\'](?:product:price:amount|og:price:amount)["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:product:price:amount|og:price:amount)["\']',
        r'itemprop=["\']price["\'][^>]+content=["\']([^"\']+)["\']',
    ]
    cur_patterns = [
        r'<meta[^>]+(?:property|name)=["\'](?:product:price:currency|og:price:currency)["\'][^>]+content=["\']([^"\']+)["\']',
        r'itemprop=["\']priceCurrency["\'][^>]+content=["\']([^"\']+)["\']',
    ]

    currency = ""
    for cp in cur_patterns:
        m = re.search(cp, html_text, flags=re.IGNORECASE)
        if m:
            currency = m.group(1).strip()
            break

    for pat in meta_patterns:
        m = re.search(pat, html_text, flags=re.IGNORECASE)
        if m:
            price = _parse_number(m.group(1))
            if price is not None:
                return None, price, currency, "HTML Meta / Microdata"
    return None


def _extract_from_regex(html_text):
    """Fallback currency regex extraction on visible text."""
    stripped = re.sub(r"<(script|style).*?</\1>", " ", html_text, flags=re.IGNORECASE | re.DOTALL)
    stripped = re.sub(r"<[^>]+>", " ", stripped)
    stripped = html.unescape(stripped)

    patterns = [
        (r"(?:Rp\.?|IDR)\s*([0-9]{1,3}(?:[.,][0-9]{3})+)", "IDR"),
        (r"\$\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})?|[0-9]+(?:\.[0-9]{2})?)", "USD"),
        (r"(?:EUR|€)\s*([0-9]+(?:[.,][0-9]{2})?)", "EUR"),
    ]
    for pat, cur in patterns:
        m = re.search(pat, stripped, flags=re.IGNORECASE)
        if m:
            price = _parse_number(m.group(1))
            if price is not None:
                return None, price, cur, "Text Pattern Match"
    return None


def _extract_page_title(html_text):
    m = re.search(r"<title[^>]*>(.*?)</title>", html_text, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return " ".join(html.unescape(m.group(1)).split())
    return "Product Page"


def _fetch_product_price(url):
    """Fetch URL and extract (title, price, currency, source, error_message)."""
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read(2 * 1024 * 1024)  # Cap read at 2 MB
            charset = resp.headers.get_content_charset() or "utf-8"
            html_text = raw.decode(charset, errors="replace")
    except urllib.error.HTTPError as err:
        err.close()
        if err.code in (403, 429, 503):
            return (
                None,
                None,
                "",
                "",
                f"HTTP {err.code} ({err.reason}) - Site uses anti-bot protection or blocks automated requests.",
            )
        return None, None, "", "", f"HTTP {err.code} ({err.reason})"
    except Exception as exc:
        return None, None, "", "", str(exc)

    lower_html = html_text.lower()
    if any(marker in lower_html for marker in ("cf-turnstile", "g-recaptcha", "hcaptcha", "just a moment...")):
        return (
            None,
            None,
            "",
            "",
            "Target page is protected by anti-bot / CAPTCHA verification and cannot be tracked via CLI.",
        )

    page_title = _extract_page_title(html_text)

    for extractor in (_extract_from_jsonld, _extract_from_meta, _extract_from_regex):
        found = extractor(html_text)
        if found:
            title, price, currency, source = found
            return (title or page_title), price, currency, source, None

    return (
        page_title,
        None,
        "",
        "",
        "Could not locate price data (page may load prices dynamically via JavaScript).",
    )


def fetch_product_info(url):
    """Structured product price lookup for GUI callers."""
    clean_url = url.strip()
    if clean_url and not clean_url.lower().startswith(("http://", "https://")):
        clean_url = "https://" + clean_url
    title, price, currency, source, err = _fetch_product_price(clean_url)
    if err:
        return {
            "URL": clean_url,
            "Product": title or "-",
            "Status": "FAILED",
            "Reason": err,
            "Checked At": get_wib_timestamp(),
        }
    return {
        "URL": clean_url,
        "Product": title or "Product Page",
        "Price": _format_currency(price, currency),
        "Numeric Price": price,
        "Currency": currency or "AUTO",
        "Extraction": source,
        "Status": "OK",
        "Checked At": get_wib_timestamp(),
    }


_fetch_product_info = fetch_product_info


def run():
    """Interactive workflow for the Product Price & Discount Tracker module."""
    footer = f"Tracked by {OPERATOR_NAME}"

    try:
        while True:
            clear_screen()
            display_banner("PRODUCT PRICE & DISCOUNT TRACKER")
            print(
                f"{CYAN}{BOLD}[*]{RESET} {WHITE}Monitor product pages and trigger an alert when "
                f"price drops below target.{RESET}"
            )
            print(
                f"{YELLOW}[!]{RESET} {WHITE}Note: Sites with strict anti-bot/CAPTCHA gates "
                f"may block automated CLI checks.{RESET}\n"
            )

            raw_url = prompt_input("Insert product link")
            if not raw_url or raw_url.lower() in ("0", "back", "menu", "exit"):
                return
            url = raw_url if raw_url.lower().startswith(("http://", "https://")) else "https://" + raw_url

            raw_target = prompt_input("Target price alert (e.g. 250000 or 49.99)")
            target_price = _parse_number(raw_target)
            if target_price is None:
                print(f"{RED}[!] Invalid target price number.{RESET}")
                time.sleep(1.0)
                continue

            raw_interval = prompt_input("Check interval in minutes (0 = single check now)") or "0"
            try:
                interval_min = max(0.0, float(raw_interval))
            except ValueError:
                interval_min = 0.0

            check_count = 0
            while True:
                check_count += 1
                print()
                scanning_animation(f"Checking price (Check #{check_count})...")
                title, current_price, currency, source, error = _fetch_product_price(url)

                if error or current_price is None:
                    rows = [
                        ("Target URL", url, WHITE),
                        ("Product", title or "Unknown", WHITE),
                        ("Status", "PRICE EXTRACTION FAILED", f"{RED}{BOLD}"),
                        ("Reason", error or "No price detected.", YELLOW),
                        ("Checked At", get_wib_timestamp(), CYAN),
                    ]
                    render_card("[ PRICE TRACKER :: ERROR ]", rows, RED, footer=footer)
                else:
                    cur_fmt = _format_currency(current_price, currency)
                    tgt_fmt = _format_currency(target_price, currency)
                    diff = current_price - target_price

                    if current_price <= target_price:
                        # Trigger bell + Android Termux vibration/notification if available
                        trigger_alert("JORDI Price Alert!", f"{title}: {cur_fmt}")
                        status_str = f"TARGET REACHED! ({_format_currency(abs(diff), currency)} BELOW/AT TARGET)"
                        card_color = GREEN
                        card_title = "[ PRICE ALERT :: DISCOUNT TARGET HIT! ]"
                    else:
                        status_str = f"ABOVE TARGET (+{_format_currency(diff, currency)} remaining)"
                        card_color = YELLOW
                        card_title = f"[ PRICE TRACKER :: CHECK #{check_count} ]"

                    rows = [
                        ("Product", title, f"{WHITE}{BOLD}"),
                        ("Current Price", cur_fmt, f"{GREEN}{BOLD}" if current_price <= target_price else f"{WHITE}{BOLD}"),
                        ("Target Price", tgt_fmt, CYAN),
                        ("Status", status_str, f"{card_color}{BOLD}"),
                        ("Data Source", source, WHITE),
                        ("Checked At", get_wib_timestamp(), CYAN),
                    ]
                    render_card(card_title, rows, card_color, footer=footer)

                if interval_min <= 0:
                    break

                # Live countdown timer until next scheduled check
                wait_seconds = int(interval_min * 60)
                print(
                    f"{CYAN}{BOLD}[*]{RESET} {WHITE}Next check in {interval_min:g} min. "
                    f"Press {RED}{BOLD}Ctrl+C{RESET}{WHITE} to stop monitoring...{RESET}"
                )
                try:
                    for rem in range(wait_seconds, 0, -1):
                        mins, secs = divmod(rem, 60)
                        sys.stdout.write(
                            f"\r{RED}{BOLD}[*]{RESET} {WHITE}Countdown to Check #{check_count + 1}:{RESET} "
                            f"{CYAN}{BOLD}{mins:02d}:{secs:02d}{RESET}   "
                        )
                        sys.stdout.flush()
                        time.sleep(1)
                    sys.stdout.write("\r" + (" " * 70) + "\r")
                    sys.stdout.flush()
                except KeyboardInterrupt:
                    sys.stdout.write("\r" + (" " * 70) + "\r")
                    sys.stdout.flush()
                    print(f"{YELLOW}[!] Live monitoring stopped by user.{RESET}\n")
                    break

            if not prompt_yes_no("Track another product?"):
                return
    except (KeyboardInterrupt, EOFError):
        print()
