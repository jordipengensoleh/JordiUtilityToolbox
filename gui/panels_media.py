"""
PySide6 GUI Panels for Media, PDF, Creator & Dev Tools:
[7] Universal Target-Size Compressor, [8] Media Downloader, [9] Price Tracker,
[14] Media Studio, [15] Quick Utils (Password, Custom QR, Timed Hotspot),
[17] PDF Pro Suite, [19] Creator Extras, [20] Dev Swiss-Army
Created By: Jordi Si Kasep Soleh
"""

import json
import os
import re
import time

from PIL import Image
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from gui.theme import NeonCard, OutputBox, PathPickerRow, make_page_header, pil_to_qpixmap, run_async, set_status_state
from tools import creator_extras, dev_toolbox, media_compressor, media_studio, pdf_pro, price_tracker, quick_utils
from tools.ui import copy_to_clipboard, format_bytes, format_duration, get_downloads_dir


# ==============================================================================
# [7] UNIVERSAL TARGET-SIZE FILE COMPRESSOR
# ==============================================================================
class CompressorPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[7] Universal File & Target-Size Compressor", "Compress PDF, JPG, PNG, WebP, DOCX/XLSX/PPTX, Video, Audio, JSON, or ANY file to an exact target size (e.g. 200KB)."))

        card = NeonCard("Target-Size Compression")
        self.pick = PathPickerRow("Drop file or folder (PDF, JPG, PNG, Office, Video, Any)...", mode="both")
        card.main_layout.addWidget(self.pick)

        h = QHBoxLayout()
        self.target_in = QLineEdit("200KB")
        self.target_in.setMaximumWidth(150)
        for preset in ("100KB", "200KB", "500KB", "1MB", "2MB"):
            b = QPushButton(preset)
            b.clicked.connect(lambda _, p=preset: self.target_in.setText(p))
            h.addWidget(b)
        h.addWidget(QLabel("Custom:"))
        h.addWidget(self.target_in)
        self.btn_go = QPushButton("Compress to Target")
        self.btn_go.setObjectName("PrimaryBtn")
        self.btn_go.clicked.connect(self._compress)
        h.addWidget(self.btn_go)
        card.main_layout.addLayout(h)
        lay.addWidget(card)

        self.tbl = QTableWidget(0, 5)
        self.tbl.setHorizontalHeaderLabels(["File", "Before", "After", "Method", "Result"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl, 1)

    def _compress(self):
        path = self.pick.text()
        if not os.path.exists(path):
            return
        try:
            target_b = media_compressor.parse_target_size(self.target_in.text())
        except ValueError as e:
            QMessageBox.warning(self, "Invalid Size", str(e))
            return

        files = [path] if os.path.isfile(path) else [
            os.path.join(path, fn) for fn in sorted(os.listdir(path)) if os.path.isfile(os.path.join(path, fn))
        ]
        base_dir = os.path.dirname(path) if os.path.isfile(path) else path
        tag = re.sub(r"[^a-zA-Z0-9]+", "", self.target_in.text().lower()) or "target"
        out_dir = os.path.join(base_dir, f"compressed_{tag}")
        os.makedirs(out_dir, exist_ok=True)
        self.btn_go.setEnabled(False)
        self.log_fn(f"[Compressor] Compressing {len(files)} file(s) -> <= {format_bytes(target_b)}...")

        def _work():
            res_list = []
            for fp in files:
                try:
                    r = media_compressor.compress_any_to_target(fp, out_dir, target_b, suffix=f"_{tag}")
                    res_list.append((os.path.basename(fp), r, None))
                except Exception as exc:
                    res_list.append((os.path.basename(fp), None, str(exc)))
            return res_list

        def _done(res_list):
            self.tbl.setRowCount(len(res_list))
            for row, (fn, r, err) in enumerate(res_list):
                self.tbl.setItem(row, 0, QTableWidgetItem(fn))
                if r:
                    self.tbl.setItem(row, 1, QTableWidgetItem(format_bytes(r["orig_size"])))
                    self.tbl.setItem(row, 2, QTableWidgetItem(format_bytes(r["new_size"])))
                    self.tbl.setItem(row, 3, QTableWidgetItem(r["note"]))
                    self.tbl.setItem(row, 4, QTableWidgetItem("HIT OK" if r["hit_target"] else "MIN SIZE"))
                else:
                    self.tbl.setItem(row, 3, QTableWidgetItem(err or "Error"))
                    self.tbl.setItem(row, 4, QTableWidgetItem("FAILED"))
            self.btn_go.setEnabled(True)
            self.log_fn(f"[Compressor] Saved outputs in {out_dir}")

        run_async(self, _work, _done)


# ==============================================================================
# [8] MEDIA & AUDIO DOWNLOADER
# ==============================================================================
class DownloaderPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[8] Media & Audio Downloader", "Download Video (MP4) or Extract Audio (MP3) from YouTube, TikTok, Instagram, etc. via yt-dlp."))

        card = NeonCard("Download Media")
        self.url_in = QLineEdit()
        self.url_in.setPlaceholderText("Paste YouTube / TikTok / Video URL...")
        card.main_layout.addWidget(self.url_in)
        h = QHBoxLayout()
        self.mode_cb = QComboBox()
        self.mode_cb.addItems(["Best Video (MP4)", "HD 720p Video (MP4)", "Audio Only (MP3 192k)"])
        self.btn_dl = QPushButton("Download Now")
        self.btn_dl.setObjectName("PrimaryBtn")
        self.btn_dl.clicked.connect(self._download)
        h.addWidget(self.mode_cb, 1)
        h.addWidget(self.btn_dl)
        card.main_layout.addLayout(h)
        lay.addWidget(card)

        self.out = OutputBox(260)
        lay.addWidget(self.out, 1)

    def _download(self):
        url = self.url_in.text().strip()
        if not url:
            return
        mode = self.mode_cb.currentIndex()
        out_dir = get_downloads_dir()
        os.makedirs(out_dir, exist_ok=True)
        self.btn_dl.setEnabled(False)
        self.out.setPlainText(f"Downloading from {url}...\nTarget folder: {out_dir}\n")
        self.log_fn(f"[Downloader] Starting {url}...")

        def _work():
            import yt_dlp  # type: ignore

            opts = {
                "outtmpl": os.path.join(out_dir, "%(title).60s.%(ext)s"),
                "quiet": True,
                "no_warnings": True,
            }
            if mode == 2:
                opts["format"] = "bestaudio/best"
                opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
            elif mode == 1:
                opts["format"] = "bestvideo[height<=720]+bestaudio/best[height<=720]/best"
                opts["merge_output_format"] = "mp4"
            else:
                opts["format"] = "bestvideo+bestaudio/best"
                opts["merge_output_format"] = "mp4"

            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                return info.get("title", "Media")

        run_async(
            self,
            _work,
            lambda t: (self.out.append_line(f"\n[DONE] Saved '{t}' to {out_dir}"), self.btn_dl.setEnabled(True), self.log_fn(f"[Downloader] Finished {t}")),
            lambda e: (self.out.append_line(f"\n[ERROR] {e}"), self.btn_dl.setEnabled(True)),
        )


# ==============================================================================
# [9] PRODUCT PRICE TRACKER
# ==============================================================================
class PriceTrackerPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[9] Product Price & Discount Tracker", "Check product page prices using Schema.org JSON-LD & OpenGraph metadata."))

        card = NeonCard("Product URL & Target Threshold")
        self.url_in = QLineEdit()
        self.url_in.setPlaceholderText("Paste product page URL...")
        self.target_in = QLineEdit("0")
        self.target_in.setPlaceholderText("Optional target alert price (e.g. 150000)")
        btn = QPushButton("Check Current Price")
        btn.setObjectName("PrimaryBtn")
        btn.clicked.connect(self._check)
        card.main_layout.addWidget(self.url_in)
        h = QHBoxLayout()
        h.addWidget(QLabel("Target Price:"))
        h.addWidget(self.target_in, 1)
        h.addWidget(btn)
        card.main_layout.addLayout(h)
        lay.addWidget(card)
        self.out = OutputBox(240)
        lay.addWidget(self.out, 1)

    def _check(self):
        url = self.url_in.text().strip()
        if not url:
            return
        self.out.setPlainText("Fetching product metadata...\n")

        def _work():
            return price_tracker._fetch_product_info(url)

        def _done(info):
            lines = [f"{k}: {v}" for k, v in info.items()] if isinstance(info, dict) else [str(info)]
            self.out.setPlainText("\n".join(lines))

        run_async(self, _work, _done, lambda e: self.out.setPlainText(f"Error: {e}"))


# ==============================================================================
# [14] MEDIA STUDIO (6-IN-1)
# ==============================================================================
class MediaStudioPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[14] Media Studio Toolkit", "Convert Images (WEBP/PNG/JPG/ICO), Merge Images to PDF, Watermark, Video Trim, Audio Extract & Video-to-GIF."))

        tabs = QTabWidget()
        tabs.addTab(self._build_conv_tab(), "Image Converter")
        tabs.addTab(self._build_pdf_tab(), "Images to PDF")
        tabs.addTab(self._build_wm_tab(), "Watermark")
        tabs.addTab(self._build_vid_tab(), "Trim / Audio / GIF")
        lay.addWidget(tabs, 1)

    def _build_conv_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.conv_pick = PathPickerRow("Image or Folder...", mode="both")
        self.conv_fmt = QComboBox()
        self.conv_fmt.addItems(["webp", "png", "jpg", "bmp", "ico"])
        b = QPushButton("Convert Images")
        b.setObjectName("PrimaryBtn")
        b.clicked.connect(self._do_convert)
        v.addWidget(self.conv_pick)
        h = QHBoxLayout()
        h.addWidget(QLabel("Target Format:"))
        h.addWidget(self.conv_fmt)
        h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.conv_out = OutputBox(160)
        v.addWidget(self.conv_out, 1)
        return w

    def _do_convert(self):
        p = self.conv_pick.text()
        files = media_studio._collect_images(p)
        if not files:
            return
        fmt = self.conv_fmt.currentText()
        _, ext = media_studio.FORMAT_META[fmt]
        base = os.path.dirname(files[0]) if os.path.isfile(p) else p
        out_dir = os.path.join(base, f"converted_{fmt}")
        os.makedirs(out_dir, exist_ok=True)
        for fp in files:
            stem = os.path.splitext(os.path.basename(fp))[0]
            media_studio.convert_image_format(fp, os.path.join(out_dir, stem + ext), fmt, 90)
        self.conv_out.setPlainText(f"Converted {len(files)} image(s) to {fmt.upper()} in:\n{out_dir}")

    def _build_pdf_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.ipdf_pick = PathPickerRow("Folder containing images...", mode="dir")
        b = QPushButton("Merge Folder Images to PDF")
        b.setObjectName("PrimaryBtn")
        b.clicked.connect(self._do_img_pdf)
        v.addWidget(self.ipdf_pick)
        v.addWidget(b)
        self.ipdf_out = OutputBox(160)
        v.addWidget(self.ipdf_out, 1)
        return w

    def _do_img_pdf(self):
        p = self.ipdf_pick.text()
        files = media_studio._collect_images(p)
        if not files:
            return
        out = os.path.join(p, "merged_images.pdf")
        pages, sz = media_studio.merge_images_to_pdf(files, out)
        self.ipdf_out.setPlainText(f"Merged {pages} pages ({format_bytes(sz)}) -> {out}")

    def _build_wm_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.wm_pick = PathPickerRow("Image or Folder...", mode="both")
        self.wm_txt = QLineEdit("© Jordi Si Kasep Soleh")
        self.wm_pos = QComboBox()
        self.wm_pos.addItems(["bottom-right", "bottom-left", "center", "top-right", "top-left"])
        b = QPushButton("Apply Watermark")
        b.setObjectName("PrimaryBtn")
        b.clicked.connect(self._do_wm)
        v.addWidget(self.wm_pick)
        h = QHBoxLayout()
        h.addWidget(self.wm_txt, 1)
        h.addWidget(self.wm_pos)
        h.addWidget(b)
        v.addLayout(h)
        self.wm_out = OutputBox(160)
        v.addWidget(self.wm_out, 1)
        return w

    def _do_wm(self):
        p = self.wm_pick.text()
        files = media_studio._collect_images(p)
        if not files:
            return
        base = os.path.dirname(files[0]) if os.path.isfile(p) else p
        out_dir = os.path.join(base, "watermarked")
        os.makedirs(out_dir, exist_ok=True)
        for fp in files:
            media_studio.apply_text_watermark(fp, os.path.join(out_dir, os.path.basename(fp)), self.wm_txt.text(), self.wm_pos.currentText(), 55)
        self.wm_out.setPlainText(f"Watermarked {len(files)} image(s) -> {out_dir}")

    def _build_vid_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.vid_pick = PathPickerRow("Select video file (.mp4/.mkv/.mov)...", mode="file")
        h = QHBoxLayout()
        self.vid_start = QLineEdit("0")
        self.vid_dur = QLineEdit("5")
        b_trim = QPushButton("Trim Video")
        b_trim.clicked.connect(self._do_trim)
        b_mp3 = QPushButton("Extract MP3")
        b_mp3.clicked.connect(self._do_mp3)
        b_gif = QPushButton("Convert to GIF")
        b_gif.setObjectName("PrimaryBtn")
        b_gif.clicked.connect(self._do_gif)
        h.addWidget(QLabel("Start (s):"))
        h.addWidget(self.vid_start)
        h.addWidget(QLabel("Duration (s):"))
        h.addWidget(self.vid_dur)
        h.addWidget(b_trim)
        h.addWidget(b_mp3)
        h.addWidget(b_gif)
        v.addWidget(self.vid_pick)
        v.addLayout(h)
        self.vid_out = OutputBox(160)
        v.addWidget(self.vid_out, 1)
        return w

    def _do_trim(self):
        src = self.vid_pick.text()
        if not os.path.isfile(src):
            return
        b, e = os.path.splitext(src)
        dst = f"{b}_trimmed{e or '.mp4'}"
        run_async(self, lambda: media_studio.trim_video(src, dst, self.vid_start.text(), duration=self.vid_dur.text()), lambda sz: self.vid_out.setPlainText(f"Trimmed ({format_bytes(sz)}) -> {dst}"), lambda err: self.vid_out.setPlainText(str(err)))

    def _do_mp3(self):
        src = self.vid_pick.text()
        if not os.path.isfile(src):
            return
        dst = os.path.splitext(src)[0] + ".mp3"
        run_async(self, lambda: media_studio.extract_audio(src, dst, "mp3", "192k"), lambda sz: self.vid_out.setPlainText(f"Extracted MP3 ({format_bytes(sz)}) -> {dst}"), lambda err: self.vid_out.setPlainText(str(err)))

    def _do_gif(self):
        src = self.vid_pick.text()
        if not os.path.isfile(src):
            return
        dst = os.path.splitext(src)[0] + ".gif"
        run_async(self, lambda: media_studio.convert_video_to_gif(src, dst, self.vid_start.text(), self.vid_dur.text()), lambda sz: self.vid_out.setPlainText(f"Created GIF ({format_bytes(sz)}) -> {dst}"), lambda err: self.vid_out.setPlainText(str(err)))


# ==============================================================================
# [15] QUICK UTILS (PASSWORD FORTRESS + CUSTOM QR PNG + TIMED HOTSPOT)
# ==============================================================================
class QuickUtilsPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self.hs_active = False
        self.hs_end = 0.0
        self.hs_orig = None
        self.hs_modified = False
        self.hs_timer = QTimer(self)
        self.hs_timer.timeout.connect(self._hs_tick)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[15] Password, Custom QR (.PNG) & Timed Hotspot", "Generate strong passwords, export custom styled QR codes with center logos, and run an auto-off Windows Guest Wi-Fi."))

        tabs = QTabWidget()
        tabs.addTab(self._build_pw_tab(), "Password Fortress")
        tabs.addTab(self._build_qr_tab(), "Custom QR Code (.PNG)")
        tabs.addTab(self._build_hs_tab(), "Timed Guest Hotspot")
        lay.addWidget(tabs, 1)

    def _build_pw_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        h = QHBoxLayout()
        self.pw_len = QSpinBox()
        self.pw_len.setRange(8, 64)
        self.pw_len.setValue(16)
        self.pw_sym = QCheckBox("Symbols (!@#$)")
        self.pw_sym.setChecked(True)
        b_gen = QPushButton("Generate Password")
        b_gen.setObjectName("PrimaryBtn")
        b_gen.clicked.connect(self._gen_pw)
        b_phr = QPushButton("Generate Passphrase")
        b_phr.setObjectName("AccentBtn")
        b_phr.clicked.connect(self._gen_phrase)
        b_cpy = QPushButton("Copy")
        b_cpy.clicked.connect(lambda: copy_to_clipboard(self.pw_in.text()))
        h.addWidget(QLabel("Length:"))
        h.addWidget(self.pw_len)
        h.addWidget(self.pw_sym)
        h.addWidget(b_gen)
        h.addWidget(b_phr)
        h.addWidget(b_cpy)
        v.addLayout(h)

        self.pw_in = QLineEdit()
        self.pw_in.setPlaceholderText("Type or generate a password to inspect its strength...")
        self.pw_in.textChanged.connect(self._analyze_pw)
        v.addWidget(self.pw_in)
        self.pw_out = OutputBox(160)
        v.addWidget(self.pw_out, 1)
        return w

    def _gen_pw(self):
        self.pw_in.setText(quick_utils.generate_password(self.pw_len.value(), use_symbols=self.pw_sym.isChecked()))

    def _gen_phrase(self):
        self.pw_in.setText(quick_utils.generate_passphrase(4, "-", True))

    def _analyze_pw(self, txt):
        if not txt:
            self.pw_out.clear()
            return
        res = quick_utils.analyze_password_strength(txt)
        self.pw_out.setPlainText(
            f"Rating     : {res['rating']} ({res['score']}/100)\n"
            f"Entropy    : {res['entropy']} bits\n"
            f"Crack Time : {res['crack_time']}\n"
            f"Advice     : {' '.join(res['tips'])}"
        )

    def _build_qr_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.qr_data = QLineEdit()
        self.qr_data.setPlaceholderText("Enter URL/Link (e.g. https://instagram.com/jordi), text, or WIFI:T:WPA;S:Name;P:Pass;;")
        v.addWidget(self.qr_data)

        r1 = QHBoxLayout()
        self.qr_fg = QLineEdit("#000000")
        self.qr_bg = QLineEdit("#FFFFFF")
        self.qr_shape = QComboBox()
        self.qr_shape.addItems(["rounded", "dots", "square"])
        self.qr_cap = QLineEdit()
        self.qr_cap.setPlaceholderText("Optional bottom label (e.g. SCAN ME!)")
        r1.addWidget(QLabel("FG:"))
        r1.addWidget(self.qr_fg)
        r1.addWidget(QLabel("BG:"))
        r1.addWidget(self.qr_bg)
        r1.addWidget(QLabel("Style:"))
        r1.addWidget(self.qr_shape)
        r1.addWidget(self.qr_cap, 2)
        v.addLayout(r1)

        self.qr_logo = PathPickerRow("Optional center logo (.png/.jpg)...", mode="file", file_filter="Images (*.png *.jpg *.jpeg)")
        v.addWidget(self.qr_logo)

        h2 = QHBoxLayout()
        b_prev = QPushButton("Preview QR")
        b_prev.setObjectName("AccentBtn")
        b_prev.clicked.connect(self._render_qr_preview)
        b_save = QPushButton("Save High-Res .PNG")
        b_save.setObjectName("PrimaryBtn")
        b_save.clicked.connect(self._save_qr_png)
        h2.addWidget(b_prev)
        h2.addWidget(b_save)
        h2.addStretch(1)
        v.addLayout(h2)

        self.qr_img_lbl = QLabel("QR Preview")
        self.qr_img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_img_lbl.setMinimumHeight(210)
        v.addWidget(self.qr_img_lbl, 1)
        return w

    def _build_qr_image_temp(self, out_path):
        txt = self.qr_data.text().strip()
        if not txt:
            raise ValueError("Enter a URL or text first.")
        logo = self.qr_logo.text()
        ecc = "H" if logo and os.path.isfile(logo) else "L"
        mat = quick_utils.encode_qr_matrix(txt, ecc=ecc)
        quick_utils.save_styled_qr_png(
            mat,
            out_path,
            fg_color=self.qr_fg.text() or "#000000",
            bg_color=self.qr_bg.text() or "#FFFFFF",
            style=self.qr_shape.currentText(),
            caption=self.qr_cap.text().strip(),
            logo_path=logo if os.path.isfile(logo) else None,
            scale=12,
            quiet=4,
        )

    def _render_qr_preview(self):
        import tempfile

        try:
            fd, tmp = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            self._build_qr_image_temp(tmp)
            with Image.open(tmp) as im:
                self.qr_img_lbl.setPixmap(pil_to_qpixmap(im, 230))
            os.remove(tmp)
        except Exception as e:
            QMessageBox.warning(self, "QR Error", str(e))

    def _save_qr_png(self):
        default_p = os.path.join(get_downloads_dir(), f"jordi_qr_{time.strftime('%Y%m%d_%H%M%S')}.png")
        out_p, _ = QFileDialog.getSaveFileName(self, "Save QR PNG", default_p, "PNG Image (*.png)")
        if not out_p:
            return
        try:
            self._build_qr_image_temp(out_p)
            self._render_qr_preview()
            self.log_fn(f"[QR Generator] Saved {out_p}")
            QMessageBox.information(self, "Saved", f"QR Code saved to:\n{out_p}")
        except Exception as e:
            QMessageBox.warning(self, "Error", str(e))

    HOTSPOT_PRESETS = [
        ("5 min (5m)", "5m"),
        ("10 min (10m)", "10m"),
        ("15 min (15m)", "15m"),
        ("30 min (30m)", "30m"),
        ("1 hour (60m)", "60m"),
        ("1 min (Test)", "1m"),
        ("Custom...", None),
    ]

    def _build_hs_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(10)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        self.hs_ssid = QLineEdit()
        self.hs_ssid.setPlaceholderText("Optional Guest SSID (blank = Windows default)")
        self.hs_pass = QLineEdit()
        self.hs_pass.setPlaceholderText("Optional Password (8+ chars)")
        r1.addWidget(self.hs_ssid, 1)
        r1.addWidget(self.hs_pass, 1)
        v.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        self.hs_dur = QComboBox()
        self.hs_dur.setMinimumWidth(165)
        for label, val in self.HOTSPOT_PRESETS:
            self.hs_dur.addItem(label, val)
        self.hs_dur.setCurrentIndex(1)  # Default: 10 min (10m)
        self.hs_dur.currentIndexChanged.connect(self._on_hs_dur_changed)

        self.hs_custom_dur = QLineEdit()
        self.hs_custom_dur.setPlaceholderText("Custom e.g. 2m, 7m, 90s")
        self.hs_custom_dur.setMinimumWidth(165)
        self.hs_custom_dur.setMaximumWidth(210)
        self.hs_custom_dur.setVisible(False)

        self.btn_hs = QPushButton("Start Timed Hotspot + QR")
        self.btn_hs.setObjectName("PrimaryBtn")
        self.btn_hs.clicked.connect(self._toggle_hotspot)

        r2.addWidget(QLabel("Auto-Off Timer:"))
        r2.addWidget(self.hs_dur)
        r2.addWidget(self.hs_custom_dur)
        r2.addStretch(1)
        r2.addWidget(self.btn_hs)
        v.addLayout(r2)

        dh = QHBoxLayout()
        self.hs_qr_lbl = QLabel("Hotspot Offline")
        self.hs_qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hs_qr_lbl.setMinimumSize(210, 210)
        self.hs_stat = QLabel("Select a duration preset (5m / 10m / 15m / 30m / 1h / Custom) and click Start. Hotspot automatically turns OFF when timer expires!")
        self.hs_stat.setWordWrap(True)
        dh.addWidget(self.hs_qr_lbl)
        dh.addWidget(self.hs_stat, 1)
        v.addLayout(dh, 1)
        return w

    def _on_hs_dur_changed(self, idx):
        is_custom = self.hs_dur.itemData(idx) is None
        self.hs_custom_dur.setVisible(is_custom)
        if is_custom:
            self.hs_custom_dur.setFocus()

    def _get_hs_duration_text(self):
        val = self.hs_dur.currentData()
        return val if val is not None else self.hs_custom_dur.text().strip()

    def _toggle_hotspot(self):
        if self.hs_active:
            self._stop_hotspot("Stopped early by user")
            return

        raw_dur = self._get_hs_duration_text()
        if not raw_dur:
            QMessageBox.warning(self, "Duration Required", "Please enter a custom duration (e.g. 5m, 12m, 90s).")
            return

        try:
            secs = quick_utils.parse_duration_seconds(raw_dur)
        except ValueError as e:
            QMessageBox.warning(self, "Duration Error", str(e))
            return

        req_ssid = self.hs_ssid.text().strip()
        req_pw = self.hs_pass.text().strip()
        self.btn_hs.setEnabled(False)
        self.hs_stat.setText(f"Starting Windows Mobile Hotspot for {quick_utils._fmt_mmss(secs)} (silent background)...")

        def _work():
            info = quick_utils.get_windows_hotspot_info()
            if not info.get("ok"):
                return {"ok": False, "error": info.get("error", "Unavailable")}
            orig = (info["ssid"], info["passphrase"], info["state"])
            ssid = req_ssid or info["ssid"]
            pw = req_pw or info["passphrase"]
            modified = (ssid != info["ssid"] or pw != info["passphrase"])
            if modified:
                if len(pw) < 8:
                    return {"ok": False, "error": "WPA2 password must be >= 8 characters."}
                if info["state"] == "On":
                    quick_utils.set_windows_hotspot_state(False)
                quick_utils.configure_windows_hotspot(ssid, pw)
            res = quick_utils.set_windows_hotspot_state(True)
            if not res.get("ok"):
                return {"ok": False, "error": str(res)}
            return {"ok": True, "orig": orig, "ssid": ssid, "pw": pw, "modified": modified}

        def _done(out):
            self.btn_hs.setEnabled(True)
            if not out.get("ok"):
                self.hs_stat.setText(f"Could not start hotspot: {out.get('error')}")
                QMessageBox.warning(self, "Hotspot Error", str(out.get("error")))
                return
            self.hs_orig = out["orig"]
            self.hs_modified = out["modified"]
            ssid, pw = out["ssid"], out["pw"]

            payload = f"WIFI:T:WPA;S:{quick_utils._escape_wifi_field(ssid)};P:{quick_utils._escape_wifi_field(pw)};;"
            mat = quick_utils.encode_qr_matrix(payload)
            size = len(mat)
            im = Image.new("RGB", ((size + 6) * 7, (size + 6) * 7), (255, 255, 255))
            px = im.load()
            for r in range(size):
                for c in range(size):
                    if mat[r][c]:
                        for dy in range(7):
                            for dx in range(7):
                                px[(c + 3) * 7 + dx, (r + 3) * 7 + dy] = (0, 0, 0)
            self.hs_qr_lbl.setPixmap(pil_to_qpixmap(im, 210))
            self.hs_active = True
            self.hs_end = time.monotonic() + secs
            self.btn_hs.setText("Stop Hotspot Now")
            self.hs_timer.start(1000)
            self._hs_tick()
            self.log_fn(f"[Hotspot] Started '{ssid}' for {secs}s")

        def _err(e):
            self.btn_hs.setEnabled(True)
            self.hs_stat.setText(f"Hotspot error: {e}")
            QMessageBox.warning(self, "Hotspot Error", str(e))

        run_async(self, _work, _done, _err)

    def _hs_tick(self):
        rem = self.hs_end - time.monotonic()
        if rem <= 0:
            self._stop_hotspot("Auto-Off Timer Expired")
            return
        self.hs_stat.setText(f"HOTSPOT ACTIVE!\n\nTime Left: {quick_utils._fmt_mmss(rem)}\n\nGuests can scan the QR code to join. It will auto-disconnect when time reaches 00:00.")

    def _stop_hotspot(self, reason):
        self.hs_timer.stop()
        self.hs_active = False
        orig = self.hs_orig
        modified = self.hs_modified
        self.btn_hs.setEnabled(False)
        self.hs_stat.setText("Turning off Windows Mobile Hotspot...")

        def _work():
            quick_utils.set_windows_hotspot_state(False)
            if modified and orig:
                quick_utils.configure_windows_hotspot(orig[0], orig[1])
            return True

        def _done(_):
            self.btn_hs.setEnabled(True)
            self.hs_qr_lbl.clear()
            self.hs_qr_lbl.setText("Hotspot Expired / Off")
            self.hs_stat.setText(f"Hotspot OFF ({reason}).")
            self.btn_hs.setText("Start Timed Hotspot + QR")
            self.log_fn(f"[Hotspot] Turned OFF ({reason}).")

        run_async(self, _work, _done, lambda _: _done(None))


# ==============================================================================
# [17] PDF PRO SUITE
# ==============================================================================
class PdfProPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[17] PDF Pro Suite", "Merge PDFs, Split/Extract Pages, Password Lock & Unlock, Rotate Pages, and Extract Text."))

        card = NeonCard("PDF Input")
        self.pick = PathPickerRow("Select PDF file (or folder of PDFs for Merge)...", mode="both", file_filter="PDF (*.pdf)")
        card.main_layout.addWidget(self.pick)

        r = QHBoxLayout()
        self.arg_in = QLineEdit()
        self.arg_in.setPlaceholderText("Page range (e.g. 1-3,5) OR Password OR Angle (90/180/270)")
        r.addWidget(self.arg_in, 1)
        card.main_layout.addLayout(r)

        btns = QHBoxLayout()
        for label, fn in [
            ("Merge Folder PDFs", self._merge),
            ("Extract Pages", self._extract),
            ("Lock Password", self._lock),
            ("Unlock Password", self._unlock),
            ("Rotate Pages", self._rotate),
            ("Extract Text", self._text),
        ]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            btns.addWidget(b)
        card.main_layout.addLayout(btns)
        lay.addWidget(card)

        self.out = OutputBox(230)
        lay.addWidget(self.out, 1)

    def _merge(self):
        p = self.pick.text()
        if not os.path.isdir(p):
            QMessageBox.warning(self, "Info", "Select a folder containing 2+ PDF files to merge.")
            return
        pdfs = [os.path.join(p, fn) for fn in sorted(os.listdir(p)) if fn.lower().endswith(".pdf")]
        out = os.path.join(p, "merged_output.pdf")
        pages, sz = pdf_pro.merge_pdfs(pdfs, out)
        self.out.setPlainText(f"Merged {len(pdfs)} PDFs ({pages} pages, {format_bytes(sz)}) ->\n{out}")

    def _extract(self):
        import pypdf

        p = self.pick.text()
        if not os.path.isfile(p):
            return
        total = len(pypdf.PdfReader(p).pages)
        idx = pdf_pro.parse_page_ranges(self.arg_in.text() or "1", total)
        out = os.path.splitext(p)[0] + "_extracted.pdf"
        cnt, sz = pdf_pro.split_pdf_extract(p, out, idx)
        self.out.setPlainText(f"Extracted {cnt} page(s) ({format_bytes(sz)}) ->\n{out}")

    def _lock(self):
        p = self.pick.text()
        pw = self.arg_in.text()
        if not os.path.isfile(p) or not pw:
            QMessageBox.warning(self, "Info", "Select PDF file and enter password in the box above.")
            return
        out = os.path.splitext(p)[0] + "_locked.pdf"
        algo, sz = pdf_pro.lock_pdf(p, out, pw)
        self.out.setPlainText(f"Locked PDF ({algo}, {format_bytes(sz)}) ->\n{out}")

    def _unlock(self):
        p = self.pick.text()
        pw = self.arg_in.text()
        if not os.path.isfile(p) or not pw:
            return
        out = os.path.splitext(p)[0] + "_unlocked.pdf"
        pages, sz = pdf_pro.unlock_pdf(p, out, pw)
        self.out.setPlainText(f"Unlocked PDF ({pages} pages, {format_bytes(sz)}) ->\n{out}")

    def _rotate(self):
        p = self.pick.text()
        if not os.path.isfile(p):
            return
        ang = int(self.arg_in.text()) if self.arg_in.text().isdigit() else 90
        out = os.path.splitext(p)[0] + "_rotated.pdf"
        cnt, sz = pdf_pro.rotate_pdf_pages(p, out, ang)
        self.out.setPlainText(f"Rotated {cnt} page(s) by {ang} deg ->\n{out}")

    def _text(self):
        p = self.pick.text()
        if not os.path.isfile(p):
            return
        out = os.path.splitext(p)[0] + "_extracted.txt"
        info = pdf_pro.extract_pdf_text(p, out_txt=out)
        self.out.setPlainText(f"Extracted {info['chars']:,} chars from {info['pages']} pages -> {out}\n\n{info['text'][:2500]}")


# ==============================================================================
# [19] CREATOR EXTRAS (PASFOTO + YT SUBTITLES)
# ==============================================================================
class CreatorExtrasPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self._pf_last_out = None
        self._pf_busy = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[19] Creator Extras: Auto Pasfoto & YT Subtitles", "AI Portrait Background Remover (Red/Blue/White/Transparent + 3x4/4x6 + 200KB) and clean YouTube transcripts."))

        tabs = QTabWidget()
        tabs.addTab(self._build_pasfoto_tab(), "Auto Pasfoto && BG Remover")
        tabs.addTab(self._build_yt_tab(), "YT Subtitles && Chapters")
        lay.addWidget(tabs, 1)

    def _build_pasfoto_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(10)

        eng_lbl = QLabel(f"Active AI Engine: {creator_extras.get_active_bg_engine_label()}")
        set_status_state(eng_lbl, "ok")
        v.addWidget(eng_lbl)

        self.pf_pick = PathPickerRow("Select portrait photo (.jpg/.png/.webp)...", mode="file", file_filter="Images (*.jpg *.jpeg *.png *.webp)")
        self.pf_pick.edit.textChanged.connect(self._pf_load_original_preview)
        v.addWidget(self.pf_pick)

        # Row 1: Background & Size dropdowns (spacious, never clipped!)
        r1 = QHBoxLayout()
        r1.setSpacing(12)
        self.pf_bg = QComboBox()
        self.pf_bg.setMinimumWidth(165)
        self.pf_bg.addItem("Red (Merah Pasfoto)", "red")
        self.pf_bg.addItem("Blue (Biru Pasfoto)", "blue")
        self.pf_bg.addItem("White (Putih Bersih)", "white")
        self.pf_bg.addItem("Transparent (.PNG)", "transparent")

        self.pf_sz = QComboBox()
        self.pf_sz.setMinimumWidth(145)
        self.pf_sz.addItem("3x4 cm (300 DPI)", "3x4")
        self.pf_sz.addItem("4x6 cm (300 DPI)", "4x6")
        self.pf_sz.addItem("2x3 cm (300 DPI)", "2x3")
        self.pf_sz.addItem("Original Size", "original")

        r1.addWidget(QLabel("Background:"))
        r1.addWidget(self.pf_bg)
        r1.addSpacing(8)
        r1.addWidget(QLabel("Crop Size:"))
        r1.addWidget(self.pf_sz)
        r1.addStretch(1)
        v.addLayout(r1)

        # Row 2: Auto-compress checkbox + Create / Reset / Open Folder buttons (generous breathing room!)
        r2 = QHBoxLayout()
        r2.setSpacing(12)
        self.pf_200 = QCheckBox("Auto-compress <= 200KB (ready for CPNS/campus upload)")
        self.btn_pf_go = QPushButton("Create Pasfoto")
        self.btn_pf_go.setObjectName("PrimaryBtn")
        self.btn_pf_go.clicked.connect(self._make_pasfoto)

        self.btn_pf_reset = QPushButton("Reset / New Photo")
        self.btn_pf_reset.setObjectName("AccentBtn")
        self.btn_pf_reset.clicked.connect(self._reset_pasfoto)

        self.btn_pf_open = QPushButton("Open Folder")
        self.btn_pf_open.setEnabled(False)
        self.btn_pf_open.clicked.connect(self._open_pasfoto_folder)

        r2.addWidget(self.pf_200)
        r2.addStretch(1)
        r2.addWidget(self.btn_pf_reset)
        r2.addWidget(self.btn_pf_open)
        r2.addWidget(self.btn_pf_go)
        v.addLayout(r2)

        self.pf_status = QLabel("Select a portrait photo and click 'Create Pasfoto'. You can repeat or click 'Reset / New Photo' anytime.")
        self.pf_status.setObjectName("Muted")
        self.pf_status.setWordWrap(True)
        self.pf_busy = QProgressBar()
        self.pf_busy.setRange(0, 0)
        self.pf_busy.setMaximumHeight(9)
        self.pf_busy.setTextVisible(False)
        self.pf_busy.setVisible(False)
        v.addWidget(self.pf_status)
        v.addWidget(self.pf_busy)

        # Side-by-side Live Preview: Original vs Result
        prev_row = QHBoxLayout()
        prev_row.setSpacing(14)

        orig_card = NeonCard("Original Photo")
        self.pf_orig_lbl = QLabel("No photo selected")
        self.pf_orig_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pf_orig_lbl.setMinimumSize(180, 190)
        orig_card.main_layout.addWidget(self.pf_orig_lbl, 1)

        res_card = NeonCard("Pasfoto Result")
        self.pf_res_lbl = QLabel("Result preview appears here")
        self.pf_res_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pf_res_lbl.setMinimumSize(180, 190)
        res_card.main_layout.addWidget(self.pf_res_lbl, 1)

        prev_row.addWidget(orig_card, 1)
        prev_row.addWidget(res_card, 1)
        v.addLayout(prev_row, 1)

        self.pf_out = OutputBox(85)
        v.addWidget(self.pf_out)
        return w

    def _pf_load_original_preview(self, path_text):
        p = path_text.strip().strip('"').strip("'")
        if p and os.path.isfile(p):
            try:
                with Image.open(p) as im:
                    self.pf_orig_lbl.setPixmap(pil_to_qpixmap(im, 200))
                self.pf_res_lbl.clear()
                self.pf_res_lbl.setText("Click 'Create Pasfoto' to process")
            except Exception:
                self.pf_orig_lbl.setText("Preview unavailable")
        else:
            self.pf_orig_lbl.clear()
            self.pf_orig_lbl.setText("No photo selected")

    def _reset_pasfoto(self):
        if self._pf_busy:
            return
        self.pf_pick.setText("")
        self.pf_bg.setCurrentIndex(0)
        self.pf_sz.setCurrentIndex(0)
        self.pf_200.setChecked(False)
        self.pf_orig_lbl.clear()
        self.pf_orig_lbl.setText("No photo selected")
        self.pf_res_lbl.clear()
        self.pf_res_lbl.setText("Result preview appears here")
        self.pf_out.clear()
        set_status_state(self.pf_status, "idle", "Reset complete. Choose a new portrait photo to process.")
        self._pf_last_out = None
        self.btn_pf_open.setEnabled(False)

    def _open_pasfoto_folder(self):
        if self._pf_last_out and os.path.exists(self._pf_last_out):
            folder = os.path.dirname(os.path.abspath(self._pf_last_out))
            if os.name == "nt":
                os.startfile(folder)

    def _make_pasfoto(self):
        if self._pf_busy:
            return
        src = self.pf_pick.text()
        if not os.path.isfile(src):
            QMessageBox.warning(self, "No Photo Selected", "Please select a portrait photo (.jpg / .png) first.")
            return

        # Read ALL Qt widget values safely on main thread before spawning worker
        bg_key = self.pf_bg.currentData() or "red"
        sz_raw = self.pf_sz.currentData() or "3x4"
        sz_key = None if sz_raw == "original" else sz_raw
        want_200kb = self.pf_200.isChecked()
        _, bg_rgb = creator_extras.BG_PRESETS[bg_key]
        ext = ".png" if bg_rgb is None else ".jpg"
        ts_tag = time.strftime("%H%M%S")
        dst = f"{os.path.splitext(src)[0]}_pasfoto_{bg_key}_{sz_key or 'cutout'}_{ts_tag}{ext}"

        self._pf_busy = True
        self.btn_pf_go.setEnabled(False)
        self.btn_pf_reset.setEnabled(False)
        self.pf_busy.setVisible(True)
        set_status_state(self.pf_status, "busy", f"Processing portrait with {creator_extras.get_active_bg_engine_label()}...")
        self.pf_out.setPlainText(f"[*] Segmenting subject & applying {bg_key.upper()} background...\n")
        self.log_fn(f"[Pasfoto] Processing {os.path.basename(src)} ({bg_key}, {sz_raw})...")

        def _work():
            eng, dims, sz = creator_extras.create_pasfoto(src, dst, bg_rgb=bg_rgb, size_key=sz_key)
            final_path = dst
            final_sz = sz
            lines = [
                f"Engine   : {eng}",
                f"Saved    : {dst}",
                f"Size     : {dims[0]}x{dims[1]} px ({format_bytes(sz)})",
            ]
            if want_200kb:
                if sz > 200 * 1024:
                    r = media_compressor.compress_image_to_target(dst, os.path.dirname(dst), 200 * 1024, suffix="_200kb")
                    final_path = r["out_path"]
                    final_sz = r["new_size"]
                    lines.append(f"<= 200KB : {final_path} ({format_bytes(final_sz)})")
                else:
                    lines.append(f"<= 200KB : Already under 200KB ({format_bytes(sz)}), no extra compression needed.")
            return {"msg": "\n".join(lines), "out_path": final_path, "size": final_sz, "eng": eng}

        def _done(res):
            self._pf_busy = False
            self.pf_busy.setVisible(False)
            self.btn_pf_go.setEnabled(True)
            self.btn_pf_reset.setEnabled(True)
            self._pf_last_out = res["out_path"]
            self.btn_pf_open.setEnabled(True)
            self.pf_out.setPlainText(res["msg"])
            set_status_state(self.pf_status, "ok", f"Saved ({format_bytes(res['size'])}) via {res['eng']}. Process again or click 'Reset / New Photo'.")
            try:
                with Image.open(res["out_path"]) as im:
                    self.pf_res_lbl.setPixmap(pil_to_qpixmap(im, 200))
            except Exception:
                pass
            self.log_fn(f"[Pasfoto] Saved -> {res['out_path']}")

        def _err(e):
            self._pf_busy = False
            self.pf_busy.setVisible(False)
            self.btn_pf_go.setEnabled(True)
            self.btn_pf_reset.setEnabled(True)
            set_status_state(self.pf_status, "error", f"Processing failed: {e}")
            self.pf_out.setPlainText(f"Error: {e}")

        run_async(self, _work, _done, _err)

    def _build_yt_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        h = QHBoxLayout()
        self.yt_url = QLineEdit()
        self.yt_url.setPlaceholderText("Paste YouTube URL...")
        self.yt_lang = QLineEdit("id")
        self.yt_lang.setMaximumWidth(70)
        b = QPushButton("Extract Subtitles && Chapters")
        b.setObjectName("PrimaryBtn")
        b.clicked.connect(self._get_subs)
        h.addWidget(self.yt_url, 1)
        h.addWidget(QLabel("Lang:"))
        h.addWidget(self.yt_lang)
        h.addWidget(b)
        v.addLayout(h)
        self.yt_out = OutputBox(170)
        v.addWidget(self.yt_out, 1)
        return w

    def _get_subs(self):
        url = self.yt_url.text().strip()
        lang = self.yt_lang.text().strip() or "en"
        if not url:
            return
        self.yt_out.setPlainText("Fetching YouTube subtitles & chapters...\n")

        def _work():
            import yt_dlp

            out_dir = os.path.join(get_downloads_dir(), "jordi_transcripts")
            os.makedirs(out_dir, exist_ok=True)
            with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True}) as ydl:
                info = ydl.extract_info(url, download=False)
            title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", info.get("title", "video"))[:50]
            opts = {
                "quiet": True,
                "skip_download": True,
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": [lang],
                "subtitlesformat": "vtt/srt/best",
                "outtmpl": os.path.join(out_dir, f"{title}.%(ext)s"),
            }
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            for fn in sorted(os.listdir(out_dir), reverse=True):
                if fn.startswith(title) and fn.endswith((".vtt", ".srt")):
                    raw = open(os.path.join(out_dir, fn), encoding="utf-8", errors="replace").read()
                    clean = creator_extras.clean_vtt_to_text(raw)
                    txt_p = os.path.join(out_dir, f"{title}_{lang}_transcript.txt")
                    open(txt_p, "w", encoding="utf-8").write(clean)
                    return f"Saved transcript: {txt_p}\n\n{clean[:2500]}"
            return "No subtitle found for that language."

        run_async(self, _work, self.yt_out.setPlainText, lambda e: self.yt_out.setPlainText(str(e)))


# ==============================================================================
# [20] DEV SWISS-ARMY & SMART BACKUP
# ==============================================================================
class DevToolboxPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[20] Dev Swiss-Army, API Tester & Smart Auto-Backup", "Base64/URL/Hex/JWT/JSON tools, HTTP API & Webhook Tester, and Incremental SHA-256 Folder Backup."))

        tabs = QTabWidget()
        tabs.addTab(self._build_enc_tab(), "Encoder / JWT / JSON")
        tabs.addTab(self._build_api_tab(), "API && Webhook Tester")
        tabs.addTab(self._build_bk_tab(), "Smart Auto-Backup")
        lay.addWidget(tabs, 1)

    def _build_enc_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.dev_in = QTextEdit()
        self.dev_in.setPlaceholderText("Paste text, Base64, URL, Hex, JWT token, or JSON here...")
        self.dev_in.setMaximumHeight(100)
        v.addWidget(self.dev_in)
        h = QHBoxLayout()
        for lbl, mode in [("B64 Enc", "b64e"), ("B64 Dec", "b64d"), ("URL Enc", "urle"), ("URL Dec", "urld"), ("Decode JWT", "jwt"), ("Beautify JSON", "json")]:
            b = QPushButton(lbl)
            b.clicked.connect(lambda _, m=mode: self._run_codec(m))
            h.addWidget(b)
        v.addLayout(h)
        self.dev_out = OutputBox(160)
        v.addWidget(self.dev_out, 1)
        return w

    def _run_codec(self, mode):
        import base64
        import urllib.parse

        raw = self.dev_in.toPlainText().strip()
        try:
            if mode == "b64e":
                res = base64.b64encode(raw.encode()).decode()
            elif mode == "b64d":
                res = base64.b64decode(raw + "=" * ((4 - len(raw) % 4) % 4)).decode("utf-8", errors="replace")
            elif mode == "urle":
                res = urllib.parse.quote(raw, safe="")
            elif mode == "urld":
                res = urllib.parse.unquote(raw)
            elif mode == "jwt":
                info = dev_toolbox.decode_jwt_token(raw)
                res = f"Expiry: {info['exp_status']}\n\nHEADER:\n{json.dumps(info['header'], indent=2)}\n\nPAYLOAD:\n{json.dumps(info['payload'], indent=2)}"
            else:
                res = json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
            self.dev_out.setPlainText(res)
        except Exception as e:
            self.dev_out.setPlainText(f"Error: {e}")

    def _build_api_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        h = QHBoxLayout()
        self.api_method = QComboBox()
        self.api_method.addItems(["GET", "POST", "PUT", "DELETE"])
        self.api_url = QLineEdit()
        self.api_url.setPlaceholderText("https://httpbin.org/get or Discord Webhook URL...")
        b = QPushButton("Send Request")
        b.setObjectName("PrimaryBtn")
        b.clicked.connect(self._send_api)
        h.addWidget(self.api_method)
        h.addWidget(self.api_url, 1)
        h.addWidget(b)
        v.addLayout(h)
        self.api_body = QLineEdit()
        self.api_body.setPlaceholderText('Optional JSON body e.g. {"content": "Hello from JORDI Toolbox!"}')
        v.addWidget(self.api_body)
        self.api_out = OutputBox(160)
        v.addWidget(self.api_out, 1)
        return w

    def _send_api(self):
        url = self.api_url.text().strip()
        if not url:
            return
        body_s = self.api_body.text().strip()
        body_obj = json.loads(body_s) if body_s else None
        run_async(
            self,
            lambda: dev_toolbox.send_http_request(self.api_method.currentText(), url, json_body=body_obj),
            lambda r: self.api_out.setPlainText(f"HTTP {r['status']} {r['reason']} ({r['latency_ms']:.1f} ms)\n\n{r['body'][:2500]}"),
            lambda e: self.api_out.setPlainText(str(e)),
        )

    def _build_bk_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.bk_src = PathPickerRow("Source folder to auto-backup...", mode="dir")
        b = QPushButton("Run Smart Incremental Backup")
        b.setObjectName("PrimaryBtn")
        b.clicked.connect(self._do_bk)
        v.addWidget(self.bk_src)
        v.addWidget(b)
        self.bk_out = OutputBox(160)
        v.addWidget(self.bk_out, 1)
        return w

    def _do_bk(self):
        src = self.bk_src.text()
        if not os.path.isdir(src):
            return
        run_async(
            self,
            lambda: dev_toolbox.run_smart_backup(src),
            lambda r: self.bk_out.setPlainText(
                f"Skipped (No changes): {r['unchanged']} unchanged files"
                if r["skipped"]
                else f"Backup ZIP: {r['zip_path']} ({format_bytes(r['zip_size'])})\nAdded: {r['added']} | Modified: {r['modified']} | Removed: {r['removed']}"
            ),
            lambda e: self.bk_out.setPlainText(str(e)),
        )
