"""
PySide6 GUI Panels for Storage, Privacy & Transfer:
[5] Folder Organizer, [6] Large & Duplicate Finder, [12] Privacy & Security Vault,
[13] Bulk File Renamer, [16] Wi-Fi File Drop, [18] Cyber Secrets
Created By: Jordi Si Kasep Soleh
"""

import os

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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
    QVBoxLayout,
    QWidget,
)

from gui.theme import NeonCard, OutputBox, PathPickerRow, make_page_header, pil_to_qpixmap, run_async, set_status_state
from tools import bulk_renamer, cyber_secrets, folder_organizer, network_recon, privacy_vault, quick_utils, storage_hunter, wifi_drop
from tools.ui import format_bytes, get_downloads_dir


# ==============================================================================
# [5] AUTO FOLDER ORGANIZER
# ==============================================================================
class FolderOrganizerPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self.plan = []
        self.summary = {}
        self._busy = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[5] Auto Folder Organizer & Cleaner", "Automatically sort cluttered folders (like Downloads) into Images, Documents, Videos, Audio, Installers, Archives, and Code."))

        card = NeonCard("Target Folder")
        self.picker = PathPickerRow(mode="dir")
        self.picker.setText(get_downloads_dir())
        card.main_layout.addWidget(self.picker)

        btns = QHBoxLayout()
        btns.setSpacing(12)
        self.btn_prev = QPushButton("Preview Organization")
        self.btn_prev.setObjectName("AccentBtn")
        self.btn_prev.clicked.connect(self._preview)
        self.btn_exec = QPushButton("Organize Files Now")
        self.btn_exec.setObjectName("PrimaryBtn")
        self.btn_exec.clicked.connect(self._execute)
        btns.addWidget(self.btn_prev)
        btns.addWidget(self.btn_exec)
        btns.addStretch(1)
        card.main_layout.addLayout(btns)

        opt_row = QHBoxLayout()
        opt_row.setContentsMargins(2, 4, 2, 0)
        self.chk_others = QCheckBox("Also sort unknown file extensions into 'Others/' folder")
        opt_row.addWidget(self.chk_others)
        opt_row.addStretch(1)
        card.main_layout.addLayout(opt_row)

        self.status_lbl = QLabel("Ready. Select a folder and click 'Preview Organization' to scan.")
        self.status_lbl.setObjectName("StatusText")
        self.status_lbl.setWordWrap(True)
        self.busy_bar = QProgressBar()
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setMaximumHeight(9)
        self.busy_bar.setTextVisible(False)
        self.busy_bar.setVisible(False)
        card.main_layout.addWidget(self.status_lbl)
        card.main_layout.addWidget(self.busy_bar)
        lay.addWidget(card)

        self.tbl = QTableWidget(0, 3)
        self.tbl.setHorizontalHeaderLabels(["Filename", "Target Category", "Size"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl, 1)

    def _set_scanning(self, active, msg=""):
        self._busy = active
        self.btn_prev.setEnabled(not active)
        self.btn_exec.setEnabled(not active)
        self.busy_bar.setVisible(active)
        if msg:
            self.status_lbl.setText(msg)

    def _preview(self, after_done=None):
        if self._busy:
            return
        folder = self.picker.text()
        if not os.path.isdir(folder):
            set_status_state(self.status_lbl, "error", f"Folder not found: {folder or '(empty)'}")
            QMessageBox.warning(self, "Invalid Folder", f"Folder does not exist:\n{folder}")
            return

        include_others = self.chk_others.isChecked()
        set_status_state(self.status_lbl, "busy", f"Scanning folder '{folder}'...")
        self._set_scanning(True)
        self.log_fn(f"[Folder Organizer] Scanning {folder}...")

        def _work():
            return folder_organizer._plan_organization(folder, include_others=include_others)

        def _done(res):
            plan, summary = res
            self.plan = plan
            self.summary = summary
            self._set_scanning(False)
            if plan:
                self.tbl.setRowCount(len(plan))
                tot_bytes = 0
                for r, (_, name, cat, sz) in enumerate(plan):
                    tot_bytes += sz
                    self.tbl.setItem(r, 0, QTableWidgetItem(name))
                    self.tbl.setItem(r, 1, QTableWidgetItem(cat))
                    self.tbl.setItem(r, 2, QTableWidgetItem(format_bytes(sz)))
                set_status_state(
                    self.status_lbl,
                    "ok",
                    f"Scan complete: {len(plan)} file(s) ready to organize across "
                    f"{len(summary)} category folder(s) ({format_bytes(tot_bytes)} total).",
                )
                self.log_fn(f"[Folder Organizer] Preview found {len(plan)} file(s) in {folder}.")
            else:
                self.tbl.setRowCount(1)
                self.tbl.setItem(0, 0, QTableWidgetItem("Folder is already organized"))
                self.tbl.setItem(0, 1, QTableWidgetItem("0 loose files"))
                self.tbl.setItem(0, 2, QTableWidgetItem("0 B"))
                set_status_state(
                    self.status_lbl,
                    "warn",
                    f"Scan complete: 0 categorizable loose files found in '{folder}'. "
                    f"(Subfolders stay untouched; check 'Others/' to sort unknown extensions.)",
                )
                self.log_fn(f"[Folder Organizer] 0 categorizable files found in {folder}.")

            if callable(after_done):
                after_done()

        def _err(err):
            self._set_scanning(False)
            set_status_state(self.status_lbl, "error", f"Scan failed: {err}")
            self.log_fn(f"[Folder Organizer] Scan error: {err}")
            QMessageBox.warning(self, "Scan Error", str(err))

        run_async(self, _work, _done, _err)

    def _execute(self):
        if self._busy:
            return
        if not self.plan:
            self._preview(after_done=self._confirm_and_move)
            return
        self._confirm_and_move()

    def _confirm_and_move(self):
        if not self.plan:
            QMessageBox.information(self, "Already Clean", "No categorizable loose files found in this folder.")
            return
        if QMessageBox.question(self, "Confirm Organize", f"Move {len(self.plan)} file(s) into category subfolders?") != QMessageBox.StandardButton.Yes:
            return
        folder = self.picker.text()
        plan_copy = list(self.plan)
        set_status_state(self.status_lbl, "busy", f"Organizing {len(plan_copy)} file(s)...")
        self._set_scanning(True)

        def _work():
            import shutil

            moved = 0
            errors = 0
            for src, name, cat, _ in plan_copy:
                dst_dir = os.path.join(folder, cat)
                os.makedirs(dst_dir, exist_ok=True)
                dst = folder_organizer._unique_destination(dst_dir, name)
                try:
                    shutil.move(src, dst)
                    moved += 1
                except OSError:
                    errors += 1
            return moved, errors

        def _done(res):
            moved, errors = res
            self._set_scanning(False)
            self.plan = []
            self.log_fn(f"[Folder Organizer] Moved {moved} file(s) in {folder} (errors: {errors}).")
            QMessageBox.information(
                self,
                "Organization Complete",
                f"Organized {moved} file(s)." + (f"\nSkipped {errors} locked/in-use file(s)." if errors else ""),
            )
            self._preview()

        def _err(err):
            self._set_scanning(False)
            set_status_state(self.status_lbl, "error", f"Organize error: {err}")
            QMessageBox.warning(self, "Organize Error", str(err))

        run_async(self, _work, _done, _err)


# ==============================================================================
# [6] LARGE FILE & DUPLICATE FINDER
# ==============================================================================
class StorageHunterPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[6] Large File & Duplicate Finder", "Find the Top 20 largest files and exact SHA-256 duplicates."))

        card = NeonCard("Scan Directory")
        self.picker = PathPickerRow(mode="dir")
        self.picker.setText(get_downloads_dir())
        card.main_layout.addWidget(self.picker)
        self.btn_scan = QPushButton("Scan Top 20 Largest + SHA-256 Duplicates")
        self.btn_scan.setObjectName("PrimaryBtn")
        self.btn_scan.clicked.connect(self._scan)
        card.main_layout.addWidget(self.btn_scan)

        self.scan_status = QLabel("Ready. Select a directory and click Scan.")
        self.scan_status.setObjectName("StatusText")
        self.scan_busy = QProgressBar()
        self.scan_busy.setRange(0, 0)
        self.scan_busy.setMaximumHeight(9)
        self.scan_busy.setTextVisible(False)
        self.scan_busy.setVisible(False)
        card.main_layout.addWidget(self.scan_status)
        card.main_layout.addWidget(self.scan_busy)
        lay.addWidget(card)

        tabs = QTabWidget()
        self.top_tbl = QTableWidget(0, 3)
        self.top_tbl.setHorizontalHeaderLabels(["Size", "Filename", "Full Path"])
        self.top_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.dup_tbl = QTableWidget(0, 4)
        self.dup_tbl.setHorizontalHeaderLabels(["File Size", "Wasted Space", "SHA-256 (short)", "Duplicate Paths"])
        self.dup_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        tabs.addTab(self.top_tbl, "Top 20 Largest Files")
        tabs.addTab(self.dup_tbl, "Exact SHA-256 Duplicates")
        lay.addWidget(tabs, 1)

    def _scan(self):
        folder = self.picker.text()
        if not os.path.isdir(folder):
            QMessageBox.warning(self, "Invalid Folder", f"Folder not found:\n{folder}")
            return
        self.btn_scan.setEnabled(False)
        self.scan_busy.setVisible(True)
        set_status_state(self.scan_status, "busy", f"Scanning & hashing files in '{folder}'...")
        self.log_fn(f"[Storage Hunter] Scanning {folder}...")

        def _work():
            top20, dups, total_files, total_b, wasted = storage_hunter.scan_storage(folder)
            return top20, dups, total_files, total_b, wasted

        def _done(res):
            top20, dups, total_files, total_b, wasted = res
            self.scan_busy.setVisible(False)
            self.btn_scan.setEnabled(True)
            self.top_tbl.setRowCount(len(top20))
            for r, (sz, fp) in enumerate(top20):
                self.top_tbl.setItem(r, 0, QTableWidgetItem(format_bytes(sz)))
                self.top_tbl.setItem(r, 1, QTableWidgetItem(os.path.basename(fp)))
                self.top_tbl.setItem(r, 2, QTableWidgetItem(fp))

            if dups:
                self.dup_tbl.setRowCount(len(dups))
                for r, (sz, grp_wasted, digest, paths) in enumerate(dups):
                    self.dup_tbl.setItem(r, 0, QTableWidgetItem(format_bytes(sz)))
                    self.dup_tbl.setItem(r, 1, QTableWidgetItem(format_bytes(grp_wasted)))
                    self.dup_tbl.setItem(r, 2, QTableWidgetItem(f"{digest}..."))
                    self.dup_tbl.setItem(r, 3, QTableWidgetItem(" | ".join(paths)))
            else:
                self.dup_tbl.setRowCount(1)
                self.dup_tbl.setItem(0, 0, QTableWidgetItem("0 B"))
                self.dup_tbl.setItem(0, 1, QTableWidgetItem("0 B"))
                self.dup_tbl.setItem(0, 2, QTableWidgetItem("CLEAN"))
                self.dup_tbl.setItem(0, 3, QTableWidgetItem("No exact duplicate files found in this folder."))

            set_status_state(
                self.scan_status,
                "ok",
                f"Done: scanned {total_files:,} file(s) ({format_bytes(total_b)}) | "
                f"Top {len(top20)} largest | {len(dups)} duplicate group(s) ({format_bytes(wasted)} reclaimable).",
            )
            self.log_fn(f"[Storage Hunter] Scanned {total_files:,} files ({format_bytes(total_b)}), found {len(dups)} duplicate group(s).")

        def _err(e):
            self.scan_busy.setVisible(False)
            self.btn_scan.setEnabled(True)
            set_status_state(self.scan_status, "error", f"Scan error: {e}")

        run_async(self, _work, _done, _err)


# ==============================================================================
# [12] PRIVACY & SECURITY VAULT
# ==============================================================================
class PrivacyVaultPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[12] Privacy & Security Vault", "EXIF/GPS Stripper, File & Folder Encryptor (.jordienc), Secure File Shredder, and Checksum Verifier."))

        tabs = QTabWidget()
        tabs.addTab(self._build_exif_tab(), "EXIF / GPS Stripper")
        tabs.addTab(self._build_enc_tab(), "File && Folder Locker")
        tabs.addTab(self._build_shred_tab(), "Secure Shredder")
        tabs.addTab(self._build_hash_tab(), "Checksum Verifier")
        lay.addWidget(tabs, 1)

    def _build_exif_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.exif_pick = PathPickerRow("Drop image or folder...", mode="both", file_filter="Images (*.jpg *.jpeg *.png *.webp *.tiff)")
        v.addWidget(self.exif_pick)
        h = QHBoxLayout()
        b_insp = QPushButton("Inspect Metadata / GPS")
        b_insp.setObjectName("AccentBtn")
        b_insp.clicked.connect(self._inspect_exif)
        b_strip = QPushButton("Strip All Metadata (Clean Copy)")
        b_strip.setObjectName("PrimaryBtn")
        b_strip.clicked.connect(self._strip_exif)
        h.addWidget(b_insp)
        h.addWidget(b_strip)
        h.addStretch(1)
        v.addLayout(h)
        self.exif_out = OutputBox(220)
        v.addWidget(self.exif_out, 1)
        return w

    def _inspect_exif(self):
        p = self.exif_pick.text()
        if not os.path.isfile(p):
            QMessageBox.warning(self, "Error", "Select a single image file to inspect.")
            return
        meta = privacy_vault.inspect_image_metadata(p)
        lines = [
            f"File       : {os.path.basename(p)}",
            f"Format     : {meta['format']} | {meta['dimensions']} | {meta['mode']}",
            f"GPS Exposed: {meta['gps'] or 'None (Safe)'}",
            f"EXIF Tags  : {len(meta['exif_tags'])}",
            "-" * 45,
        ]
        for k, val in meta["exif_tags"].items():
            lines.append(f"{k:<20}: {val}")
        self.exif_out.setPlainText("\n".join(lines))

    def _strip_exif(self):
        p = self.exif_pick.text()
        if not os.path.exists(p):
            return
        if os.path.isfile(p):
            base, ext = os.path.splitext(p)
            out = f"{base}_clean{ext}"
            privacy_vault.strip_image_metadata(p, out)
            self.exif_out.setPlainText(f"Metadata stripped cleanly!\nSaved to: {out}")
            self.log_fn(f"[Privacy Vault] Stripped EXIF -> {out}")
        else:
            out_dir = os.path.join(p, "clean_no_exif")
            os.makedirs(out_dir, exist_ok=True)
            cnt = 0
            for fn in os.listdir(p):
                fp = os.path.join(p, fn)
                if os.path.isfile(fp) and os.path.splitext(fn)[1].lower() in privacy_vault.IMAGE_EXTS:
                    privacy_vault.strip_image_metadata(fp, os.path.join(out_dir, fn))
                    cnt += 1
            self.exif_out.setPlainText(f"Cleaned {cnt} image(s) into: {out_dir}")

    def _build_enc_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.enc_pick = PathPickerRow("Drop file, folder, or .jordienc file...", mode="both")
        self.enc_pw = QLineEdit()
        self.enc_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.enc_pw.setPlaceholderText("Enter password (min 4 chars)...")
        v.addWidget(QLabel("Target File / Folder:"))
        v.addWidget(self.enc_pick)
        v.addWidget(QLabel("Password:"))
        v.addWidget(self.enc_pw)
        h = QHBoxLayout()
        b_lock = QPushButton("Encrypt (.jordienc)")
        b_lock.setObjectName("PrimaryBtn")
        b_lock.clicked.connect(self._do_encrypt)
        b_unlock = QPushButton("Decrypt (Unlock .jordienc)")
        b_unlock.setObjectName("AccentBtn")
        b_unlock.clicked.connect(self._do_decrypt)
        h.addWidget(b_lock)
        h.addWidget(b_unlock)
        h.addStretch(1)
        v.addLayout(h)
        self.enc_out = OutputBox(180)
        v.addWidget(self.enc_out, 1)
        return w

    def _do_encrypt(self):
        src = self.enc_pick.text()
        pw = self.enc_pw.text()
        if not os.path.exists(src) or len(pw) < 4:
            QMessageBox.warning(self, "Error", "Valid file/folder and password (>=4 chars) required.")
            return
        is_dir = os.path.isdir(src)
        dst = f"{src.rstrip(os.sep)}.zip.jordienc" if is_dir else f"{src}.jordienc"
        self.enc_out.setPlainText("Encrypting with PBKDF2-SHA256 + CTR-HMAC...")

        def _work():
            if is_dir:
                nb, fc = privacy_vault.encrypt_folder(src, dst, pw)
                return f"Encrypted folder ({fc} files, {format_bytes(nb)}) ->\n{dst}"
            nb = privacy_vault.encrypt_file(src, dst, pw)
            return f"Encrypted file ({format_bytes(nb)}) ->\n{dst}"

        run_async(self, _work, lambda m: (self.enc_out.setPlainText(m), self.log_fn(f"[Privacy Vault] {m}")), lambda e: self.enc_out.setPlainText(str(e)))

    def _do_decrypt(self):
        import zipfile

        src = self.enc_pick.text()
        pw = self.enc_pw.text()
        if not os.path.isfile(src) or not pw:
            QMessageBox.warning(self, "Error", "Select a .jordienc file and enter password.")
            return
        dst = src[:-9] if src.lower().endswith(".jordienc") else src + ".decrypted"
        if os.path.exists(dst):
            b, e = os.path.splitext(dst)
            dst = f"{b}_unlocked{e}"
        self.enc_out.setPlainText("Verifying HMAC & decrypting...")

        def _work():
            nb = privacy_vault.decrypt_file(src, dst, pw)
            note = f"Decrypted ({format_bytes(nb)}) ->\n{dst}"
            if dst.lower().endswith(".zip") and zipfile.is_zipfile(dst):
                ext_dir = os.path.dirname(os.path.abspath(dst))
                with zipfile.ZipFile(dst, "r") as zf:
                    zf.extractall(ext_dir)
                note += f"\nAuto-extracted folder archive into: {ext_dir}"
            return note

        run_async(self, _work, lambda m: (self.enc_out.setPlainText(m), self.log_fn("[Privacy Vault] Decryption succeeded.")), lambda e: self.enc_out.setPlainText(f"Decryption Failed: {e}"))

    def _build_shred_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.shred_pick = PathPickerRow("Select file to permanently shred...", mode="file")
        self.shred_passes = QSpinBox()
        self.shred_passes.setRange(1, 7)
        self.shred_passes.setValue(3)
        self.shred_passes.setSuffix(" passes")
        b_shred = QPushButton("PERMANENTLY SHRED FILE")
        b_shred.setObjectName("PrimaryBtn")
        b_shred.clicked.connect(self._do_shred)
        v.addWidget(QLabel("WARNING: Shredded files CANNOT be recovered from Recycle Bin!"))
        v.addWidget(self.shred_pick)
        h = QHBoxLayout()
        h.addWidget(QLabel("Overwrite Passes:"))
        h.addWidget(self.shred_passes)
        h.addWidget(b_shred)
        h.addStretch(1)
        v.addLayout(h)
        v.addStretch(1)
        return w

    def _do_shred(self):
        p = self.shred_pick.text()
        if not os.path.isfile(p):
            return
        if QMessageBox.warning(self, "Confirm Permanent Shred", f"Permanently overwrite and destroy:\n{p}?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            sz = privacy_vault.shred_file(p, passes=self.shred_passes.value())
            self.log_fn(f"[Shredder] Destroyed {p} ({format_bytes(sz)})")
            QMessageBox.information(self, "Shredded", f"Permanently shredded {os.path.basename(p)} ({format_bytes(sz)}).")

    def _build_hash_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.hash_pick = PathPickerRow("Drop file to compute hashes...", mode="file")
        self.hash_expected = QLineEdit()
        self.hash_expected.setPlaceholderText("Optional: paste expected MD5 / SHA-1 / SHA-256 / SHA-512 to verify...")
        b_calc = QPushButton("Compute && Verify Hashes")
        b_calc.setObjectName("PrimaryBtn")
        b_calc.clicked.connect(self._do_hash)
        v.addWidget(self.hash_pick)
        v.addWidget(self.hash_expected)
        v.addWidget(b_calc)
        self.hash_out = OutputBox(190)
        v.addWidget(self.hash_out, 1)
        return w

    def _do_hash(self):
        p = self.hash_pick.text()
        if not os.path.isfile(p):
            return
        exp = self.hash_expected.text().strip()

        def _work():
            hashes, sz = privacy_vault.compute_file_hashes(p)
            lines = [f"File: {os.path.basename(p)} ({format_bytes(sz)})"]
            for k, val in hashes.items():
                lines.append(f"{k:<8}: {val}")
            if exp:
                algo, ok = privacy_vault.verify_checksum(hashes, exp)
                lines.append("-" * 50)
                lines.append(f"Verify ({algo or 'Unknown'}): {'MATCH! 100% AUTHENTIC' if ok else 'MISMATCH!'}")
            return "\n".join(lines)

        run_async(self, _work, self.hash_out.setPlainText)


# ==============================================================================
# [13] BULK FILE RENAMER
# ==============================================================================
class BulkRenamerPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self.plan = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[13] Bulk File Renamer (Dry-Run & Undo)", "Batch rename files using Prefix/Suffix, Sequential Numbering, Find & Replace (Regex), Case Format, or Date."))

        card = NeonCard("Rename Configuration")
        self.picker = PathPickerRow("Select target folder...", mode="dir")
        card.main_layout.addWidget(self.picker)

        r1 = QHBoxLayout()
        self.mode_cb = QComboBox()
        self.mode_cb.addItems(["affix (Prefix/Suffix)", "sequence (Base_001)", "replace (Find/Replace)", "case (snake_case/lower/UPPER)", "date (YYYY-MM-DD_)"])
        self.ext_in = QLineEdit()
        self.ext_in.setPlaceholderText("Filter ext e.g. .jpg,.png (blank=ALL)")
        r1.addWidget(QLabel("Rule:"))
        r1.addWidget(self.mode_cb, 1)
        r1.addWidget(self.ext_in, 1)
        card.main_layout.addLayout(r1)

        r2 = QHBoxLayout()
        self.arg1 = QLineEdit()
        self.arg1.setPlaceholderText("Prefix / BaseName / Find / Case(snake|kebab|lower|upper|title)")
        self.arg2 = QLineEdit()
        self.arg2.setPlaceholderText("Suffix / StartNum / ReplaceWith")
        self.chk_regex = QCheckBox("Regex")
        r2.addWidget(self.arg1, 1)
        r2.addWidget(self.arg2, 1)
        r2.addWidget(self.chk_regex)
        card.main_layout.addLayout(r2)

        btns = QHBoxLayout()
        b_prev = QPushButton("Dry-Run Preview")
        b_prev.setObjectName("AccentBtn")
        b_prev.clicked.connect(self._preview)
        b_apply = QPushButton("Apply Rename")
        b_apply.setObjectName("PrimaryBtn")
        b_apply.clicked.connect(self._apply)
        b_undo = QPushButton("Undo Last Batch")
        b_undo.clicked.connect(self._undo)
        btns.addWidget(b_prev)
        btns.addWidget(b_apply)
        btns.addWidget(b_undo)
        btns.addStretch(1)
        card.main_layout.addLayout(btns)
        lay.addWidget(card)

        self.tbl = QTableWidget(0, 2)
        self.tbl.setHorizontalHeaderLabels(["Original Name", "New Name"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl, 1)

    def _preview(self):
        folder = self.picker.text()
        if not os.path.isdir(folder):
            return
        files = bulk_renamer.list_target_files(folder, self.ext_in.text().strip() or None)
        mode = self.mode_cb.currentText().split(" ")[0]
        a1, a2 = self.arg1.text(), self.arg2.text()
        params = {}
        if mode == "affix":
            params = {"prefix": a1, "suffix": a2}
        elif mode == "sequence":
            params = {"base": a1 or "File_", "start": int(a2) if a2.isdigit() else 1, "pad": 3}
        elif mode == "replace":
            params = {"find": a1, "replace": a2, "regex": self.chk_regex.isChecked(), "ignore_case": True}
        elif mode == "case":
            params = {"style": a1.strip().lower() or "snake"}
        elif mode == "date":
            params = {"date_fmt": "%Y-%m-%d_"}

        plan, errs = bulk_renamer.build_rename_plan(folder, files, mode, params)
        if errs:
            QMessageBox.warning(self, "Collision Detected", "\n".join(errs[:5]))
            self.plan = []
            return
        self.plan = plan
        self.tbl.setRowCount(len(plan))
        for r, (old, new) in enumerate(plan):
            self.tbl.setItem(r, 0, QTableWidgetItem(old))
            self.tbl.setItem(r, 1, QTableWidgetItem(new))

    def _apply(self):
        if not self.plan:
            self._preview()
        if not self.plan:
            return
        folder = self.picker.text()
        cnt = bulk_renamer.execute_rename_plan(folder, self.plan, record_undo=True)
        self.log_fn(f"[Bulk Renamer] Renamed {cnt} file(s) in {folder}.")
        QMessageBox.information(self, "Renamed", f"Successfully renamed {cnt} file(s) (Undo saved).")
        self.plan = []
        self._preview()

    def _undo(self):
        ok, msg = bulk_renamer.undo_last_rename()
        QMessageBox.information(self, "Undo Rename", msg)
        self._preview()


# ==============================================================================
# [16] INSTANT WI-FI FILE DROP
# ==============================================================================
class WifiDropPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self.server = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[16] Wi-Fi File Drop (PC and Phone via QR)", "Start a local web transfer server and scan the QR code from your phone on the same Wi-Fi."))

        card = NeonCard("Server Controls")
        self.dir_pick = PathPickerRow("Folder to share/receive...", mode="dir")
        self.dir_pick.setText(get_downloads_dir())
        card.main_layout.addWidget(self.dir_pick)

        h = QHBoxLayout()
        self.pin_in = QLineEdit()
        self.pin_in.setPlaceholderText("Optional 4-digit PIN (blank = no PIN)")
        self.btn_start = QPushButton("Start Wi-Fi File Drop Server")
        self.btn_start.setObjectName("PrimaryBtn")
        self.btn_start.clicked.connect(self._toggle_server)
        h.addWidget(self.pin_in, 1)
        h.addWidget(self.btn_start)
        card.main_layout.addLayout(h)
        lay.addWidget(card)

        disp = NeonCard("Live QR Code & URL")
        dh = QHBoxLayout()
        self.qr_lbl = QLabel("Server Offline")
        self.qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_lbl.setMinimumSize(230, 230)
        self.info_lbl = QLabel("Click 'Start Wi-Fi File Drop Server' to generate your local URL & QR Code.")
        self.info_lbl.setWordWrap(True)
        dh.addWidget(self.qr_lbl)
        dh.addWidget(self.info_lbl, 1)
        disp.main_layout.addLayout(dh)
        lay.addWidget(disp, 1)

    def _toggle_server(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            self.btn_start.setText("Start Wi-Fi File Drop Server")
            self.qr_lbl.clear()
            self.qr_lbl.setText("Server Stopped")
            self.info_lbl.setText("Server stopped.")
            self.log_fn("[Wi-Fi Drop] Server stopped.")
            return

        folder = self.dir_pick.text()
        pin = self.pin_in.text().strip()
        srv, _, port, _ = wifi_drop.start_drop_server(folder, port=8000, pin_code=pin)
        self.server = srv
        ip = network_recon.get_local_ipv4()
        url = f"http://{ip}:{port}/"
        qr_url = f"{url}?pin={pin}" if pin else url

        mat = quick_utils.encode_qr_matrix(qr_url)
        size = len(mat)
        scale = 7
        quiet = 3
        tot = (size + 2 * quiet) * scale
        im = Image.new("RGB", (tot, tot), (255, 255, 255))
        px = im.load()
        for r in range(size):
            for c in range(size):
                if mat[r][c]:
                    for dy in range(scale):
                        for dx in range(scale):
                            px[(c + quiet) * scale + dx, (r + quiet) * scale + dy] = (0, 0, 0)

        self.qr_lbl.setPixmap(pil_to_qpixmap(im, 220))
        self.info_lbl.setText(
            f"ONLINE!\n\nOpen on Phone / PC (same Wi-Fi):\n{url}\n\n"
            f"Shared Folder: {folder}\n"
            f"PIN: {pin or 'None (Open)'}\n\n"
            f"Scan the QR code with your phone camera to upload or download files."
        )
        self.btn_start.setText("Stop Server")
        self.log_fn(f"[Wi-Fi Drop] Live at {url}")


# ==============================================================================
# [18] CYBER SECRETS
# ==============================================================================
class CyberSecretsPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[18] Cyber Secrets Suite", "PNG Image Steganography, Saved Windows Wi-Fi Passwords + QR, and HaveIBeenPwned Leak Checker."))

        tabs = QTabWidget()
        tabs.addTab(self._build_stego_tab(), "PNG Steganography")
        tabs.addTab(self._build_wifi_tab(), "Saved Wi-Fi Passwords")
        tabs.addTab(self._build_leak_tab(), "Password Breach Check")
        lay.addWidget(tabs, 1)

    def _build_stego_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.st_pick = PathPickerRow("Cover image (.png/.jpg) or Stego .png...", mode="file", file_filter="Images (*.png *.jpg *.jpeg)")
        self.st_msg = QLineEdit()
        self.st_msg.setPlaceholderText("Secret message to hide...")
        self.st_pw = QLineEdit()
        self.st_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.st_pw.setPlaceholderText("Optional password (recommended)...")
        v.addWidget(self.st_pick)
        v.addWidget(self.st_msg)
        v.addWidget(self.st_pw)
        h = QHBoxLayout()
        b_hide = QPushButton("Hide Secret (_secret.png)")
        b_hide.setObjectName("PrimaryBtn")
        b_hide.clicked.connect(self._stego_hide)
        b_rev = QPushButton("Reveal Secret from PNG")
        b_rev.setObjectName("AccentBtn")
        b_rev.clicked.connect(self._stego_reveal)
        h.addWidget(b_hide)
        h.addWidget(b_rev)
        h.addStretch(1)
        v.addLayout(h)
        self.st_out = OutputBox(170)
        v.addWidget(self.st_out, 1)
        return w

    def _stego_hide(self):
        src = self.st_pick.text()
        msg = self.st_msg.text()
        if not os.path.isfile(src) or not msg:
            return
        dst = os.path.splitext(src)[0] + "_secret.png"
        try:
            nb, cap = cyber_secrets.stego_hide_message(src, dst, msg, password=self.st_pw.text())
            self.st_out.setPlainText(f"Hidden {nb} bytes inside lossless PNG (max {cap} B):\n{dst}")
            self.log_fn(f"[Stego] Secret embedded -> {dst}")
        except Exception as e:
            self.st_out.setPlainText(f"Error: {e}")

    def _stego_reveal(self):
        src = self.st_pick.text()
        if not os.path.isfile(src):
            return
        try:
            txt, enc = cyber_secrets.stego_reveal_message(src, password=self.st_pw.text())
            if txt is None and enc:
                self.st_out.setPlainText("This image is password-protected. Enter the password above and click Reveal again.")
            else:
                self.st_out.setPlainText(f"Revealed Secret ({'Encrypted' if enc else 'Plain'}):\n\n{txt}")
        except Exception as e:
            self.st_out.setPlainText(f"Error: {e}")

    def _build_wifi_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        btn = QPushButton("Load Saved Windows Wi-Fi Passwords")
        btn.setObjectName("PrimaryBtn")
        btn.clicked.connect(self._load_saved_wifi)
        v.addWidget(btn)
        self.wifi_tbl = QTableWidget(0, 2)
        self.wifi_tbl.setHorizontalHeaderLabels(["Wi-Fi Name (SSID)", "Password"])
        self.wifi_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.wifi_tbl, 1)
        return w

    def _load_saved_wifi(self):
        def _done(res):
            profiles, err = res
            if err:
                QMessageBox.warning(self, "Error", err)
                return
            self.wifi_tbl.setRowCount(len(profiles))
            for r, (ssid, pw) in enumerate(profiles):
                self.wifi_tbl.setItem(r, 0, QTableWidgetItem(ssid))
                self.wifi_tbl.setItem(r, 1, QTableWidgetItem(pw))

        run_async(self, cyber_secrets.get_saved_wifi_profiles, _done)

    def _build_leak_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.leak_in = QLineEdit()
        self.leak_in.setEchoMode(QLineEdit.EchoMode.Password)
        self.leak_in.setPlaceholderText("Enter password to check (k-Anonymity: password never leaves PC)...")
        btn = QPushButton("Check HaveIBeenPwned Database")
        btn.setObjectName("PrimaryBtn")
        btn.clicked.connect(self._check_leak)
        v.addWidget(self.leak_in)
        v.addWidget(btn)
        self.leak_out = OutputBox(170)
        v.addWidget(self.leak_out, 1)
        return w

    def _check_leak(self):
        pw = self.leak_in.text()
        if not pw:
            return
        self.leak_out.setPlainText("Checking k-Anonymity prefix...")

        def _done(cnt):
            if cnt == 0:
                self.leak_out.setPlainText("SAFE! This password was NOT found in any known public data breach (0 leaks).")
            else:
                self.leak_out.setPlainText(f"COMPROMISED! Seen {cnt:,} times in leaked password dumps! Change it immediately.")

        run_async(self, lambda: cyber_secrets.check_password_breach(pw), _done, lambda e: self.leak_out.setPlainText(str(e)))
