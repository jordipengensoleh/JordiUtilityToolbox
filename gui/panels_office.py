"""
PySide6 GUI Panels for Office & Productivity Suite:
[21] Excel & CSV Data Wrangler
[22] PDF e-Sign & Office Stamp
[23] Document Compare (Diff) & Text Polisher
[24] Invoice & Kwitansi PDF Generator
[25] Office Productivity (Pomodoro Focus Timer & Quick Snippets)
Creator: Jordi Si Kasep Soleh
"""

import os
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from gui.theme import (
    KpiCard,
    NeonCard,
    OutputBox,
    PathPickerRow,
    make_page_header,
    pil_to_qpixmap,
    run_async,
    set_status_state,
)
from tools import doc_polisher, invoice_gen, office_data, office_focus, pdf_stamp
from tools.ui import copy_to_clipboard, format_bytes, get_downloads_dir, trigger_alert


def _make_busy_bar():
    bar = QProgressBar()
    bar.setRange(0, 0)
    bar.setMaximumHeight(9)
    bar.setTextVisible(False)
    bar.setVisible(False)
    return bar


# ==============================================================================
# [21] EXCEL & CSV DATA WRANGLER
# ==============================================================================
class OfficeDataPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self._last_out = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        lay.addWidget(
            make_page_header(
                "[21] Excel & CSV Data Wrangler",
                "Fix CSV files for Excel Indonesia (semicolon + UTF-8 BOM), convert CSV/XLSX/JSON, merge folders, and remove duplicate rows.",
            )
        )

        card = NeonCard("Input File or Folder")
        self.pick = PathPickerRow(
            "Drop a .csv / .xlsx / .json file (or a folder to merge)...",
            mode="both",
            file_filter="Data Files (*.csv *.xlsx *.json);;All Files (*.*)",
        )
        card.main_layout.addWidget(self.pick)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        self.target_fmt = QComboBox()
        self.target_fmt.setMinimumWidth(150)
        self.target_fmt.addItem("Excel (.xlsx)", "xlsx")
        self.target_fmt.addItem("CSV Semicolon (;)", "csv_semi")
        self.target_fmt.addItem("CSV Comma (,)", "csv_comma")
        self.target_fmt.addItem("JSON (.json)", "json")

        self.btn_fix = QPushButton("Fix CSV (Excel ID)")
        self.btn_fix.setObjectName("PrimaryBtn")
        self.btn_fix.clicked.connect(self._do_fix_id)

        self.btn_conv = QPushButton("Convert Format")
        self.btn_conv.setObjectName("AccentBtn")
        self.btn_conv.clicked.connect(self._do_convert)

        self.btn_merge = QPushButton("Merge Folder Files")
        self.btn_merge.clicked.connect(self._do_merge)

        self.btn_clean = QPushButton("Clean && Deduplicate")
        self.btn_clean.clicked.connect(self._do_clean)

        self.btn_open = QPushButton("Open Folder")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self._open_out)

        r1.addWidget(QLabel("Target:"))
        r1.addWidget(self.target_fmt)
        r1.addWidget(self.btn_fix)
        r1.addWidget(self.btn_conv)
        r1.addStretch(1)
        card.main_layout.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        r2.addWidget(self.btn_merge)
        r2.addWidget(self.btn_clean)
        r2.addWidget(self.btn_open)
        r2.addStretch(1)
        card.main_layout.addLayout(r2)

        self.status_lbl = QLabel("Ready. Select a CSV/Excel/JSON file or folder and pick an action.")
        self.status_lbl.setObjectName("StatusText")
        self.busy_bar = _make_busy_bar()
        card.main_layout.addWidget(self.status_lbl)
        card.main_layout.addWidget(self.busy_bar)
        lay.addWidget(card)

        self.tbl = QTableWidget(0, 0)
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl, 1)

    def _set_busy(self, busy, msg=""):
        for b in (self.btn_fix, self.btn_conv, self.btn_merge, self.btn_clean):
            b.setEnabled(not busy)
        self.busy_bar.setVisible(busy)
        if msg:
            set_status_state(self.status_lbl, "busy", msg)

    def _load_preview(self, path):
        try:
            headers, rows = office_data.read_tabular_file(path)
            cols = min(10, len(headers))
            preview_rows = rows[:40]
            self.tbl.setColumnCount(cols)
            self.tbl.setRowCount(len(preview_rows))
            self.tbl.setHorizontalHeaderLabels(headers[:cols])
            for r_i, row in enumerate(preview_rows):
                for c_i in range(cols):
                    self.tbl.setItem(r_i, c_i, QTableWidgetItem(row[c_i] if c_i < len(row) else ""))
        except Exception:
            pass

    def _open_out(self):
        if self._last_out and os.path.exists(self._last_out) and os.name == "nt":
            os.startfile(os.path.dirname(os.path.abspath(self._last_out)))

    def _finish(self, res, summary_msg):
        self._set_busy(False)
        self._last_out = res["out_path"]
        self.btn_open.setEnabled(True)
        set_status_state(self.status_lbl, "ok", summary_msg)
        self.log_fn(f"[Data Wrangler] {summary_msg}")
        self._load_preview(res["out_path"])

    def _fail(self, err):
        self._set_busy(False)
        set_status_state(self.status_lbl, "error", f"Error: {err}")

    def _do_fix_id(self):
        p = self.pick.text()
        if not os.path.isfile(p):
            set_status_state(self.status_lbl, "warn", "Select a .csv file first.")
            return
        self._set_busy(True, "Converting CSV delimiter to semicolon + UTF-8 BOM...")
        run_async(
            self,
            lambda: office_data.fix_csv_for_excel_id(p, target_delim=";"),
            lambda r: self._finish(r, f"Saved Excel-ID CSV ({r['rows']} rows x {r['cols']} cols, {format_bytes(r['size'])}): {r['out_path']}"),
            self._fail,
        )

    def _do_convert(self):
        p = self.pick.text()
        if not os.path.isfile(p):
            set_status_state(self.status_lbl, "warn", "Select a .csv, .xlsx, or .json file first.")
            return
        choice = self.target_fmt.currentData()
        fmt = "csv" if choice.startswith("csv") else choice
        delim = ";" if choice == "csv_semi" else ","
        self._set_busy(True, f"Converting file to {fmt.upper()}...")
        run_async(
            self,
            lambda: office_data.convert_tabular(p, target_fmt=fmt, csv_delim=delim),
            lambda r: self._finish(r, f"Converted to {r['format']} ({r['rows']} rows, {format_bytes(r['size'])}): {r['out_path']}"),
            self._fail,
        )

    def _do_merge(self):
        p = self.pick.text()
        folder = os.path.dirname(p) if os.path.isfile(p) else p
        if not os.path.isdir(folder):
            set_status_state(self.status_lbl, "warn", "Select a folder containing .csv or .xlsx files.")
            return
        choice = self.target_fmt.currentData()
        out_fmt = "csv" if choice.startswith("csv") else "xlsx"
        self._set_busy(True, f"Merging CSV/Excel files inside '{folder}'...")
        run_async(
            self,
            lambda: office_data.merge_tabular_folder(folder, out_fmt=out_fmt),
            lambda r: self._finish(r, f"Merged {r['files_merged']} file(s) ({r['total_rows']} total rows): {r['out_path']}"),
            self._fail,
        )

    def _do_clean(self):
        p = self.pick.text()
        if not os.path.isfile(p):
            set_status_state(self.status_lbl, "warn", "Select a .csv or .xlsx file to clean.")
            return
        self._set_busy(True, "Cleaning whitespace, empty rows, and exact duplicates...")
        run_async(
            self,
            lambda: office_data.clean_and_deduplicate(p),
            lambda r: self._finish(
                r,
                f"Cleaned {r['before_rows']} to {r['after_rows']} rows (removed {r['removed_dups']} duplicate, {r['removed_empty']} empty): {r['out_path']}",
            ),
            self._fail,
        )


# ==============================================================================
# [22] PDF E-SIGN & OFFICE STAMP
# ==============================================================================
class PdfStampPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self._last_out = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        lay.addWidget(
            make_page_header(
                "[22] PDF e-Sign & Office Stamp",
                "Overlay a transparent PNG signature or office stamp (LUNAS, APPROVED, DRAFT, CONFIDENTIAL, custom) onto any PDF page.",
            )
        )

        card = NeonCard("PDF & Stamp Configuration")
        self.pdf_pick = PathPickerRow("Select target PDF document...", mode="file", file_filter="PDF (*.pdf)")
        card.main_layout.addWidget(self.pdf_pick)

        r1 = QHBoxLayout()
        r1.setSpacing(10)
        self.mode_cb = QComboBox()
        self.mode_cb.setMinimumWidth(185)
        self.mode_cb.addItem("Office Text Stamp", "stamp")
        self.mode_cb.addItem("Signature Image (.PNG/.JPG)", "sig")
        self.mode_cb.currentIndexChanged.connect(self._on_mode_change)

        self.preset_cb = QComboBox()
        self.preset_cb.setMinimumWidth(160)
        for k in ("LUNAS", "APPROVED", "DRAFT", "CONFIDENTIAL", "URGENT", "COPY", "Custom"):
            self.preset_cb.addItem(k)
        self.preset_cb.currentTextChanged.connect(self._on_preset_change)

        self.stamp_txt = QLineEdit("LUNAS")
        self.stamp_txt.setPlaceholderText("Stamp label...")
        self.stamp_sub = QLineEdit()
        self.stamp_sub.setPlaceholderText("Optional date/subtitle (e.g. 18 Des 2026)")

        r1.addWidget(QLabel("Mode:"))
        r1.addWidget(self.mode_cb)
        r1.addWidget(self.preset_cb)
        r1.addWidget(self.stamp_txt, 1)
        r1.addWidget(self.stamp_sub, 1)
        card.main_layout.addLayout(r1)

        self.sig_pick = PathPickerRow("Select signature image (.png or white-bg .jpg)...", mode="file", file_filter="Images (*.png *.jpg *.jpeg)")
        self.sig_pick.setVisible(False)
        card.main_layout.addWidget(self.sig_pick)

        r2 = QHBoxLayout()
        r2.setSpacing(10)
        self.pages_in = QLineEdit("last")
        self.pages_in.setMaximumWidth(120)
        self.pages_in.setPlaceholderText("last / all / 1-3")

        self.pos_cb = QComboBox()
        self.pos_cb.setMinimumWidth(140)
        self.pos_cb.addItems(pdf_stamp.POSITION_CHOICES)

        self.size_spin = QSpinBox()
        self.size_spin.setRange(10, 65)
        self.size_spin.setValue(26)
        self.size_spin.setSuffix("% width")

        self.opac_spin = QSpinBox()
        self.opac_spin.setRange(20, 100)
        self.opac_spin.setValue(85)
        self.opac_spin.setSuffix("% opacity")

        r2.addWidget(QLabel("Pages:"))
        r2.addWidget(self.pages_in)
        r2.addWidget(QLabel("Position:"))
        r2.addWidget(self.pos_cb)
        r2.addWidget(QLabel("Size:"))
        r2.addWidget(self.size_spin)
        r2.addWidget(self.opac_spin)
        r2.addStretch(1)
        card.main_layout.addLayout(r2)

        r3 = QHBoxLayout()
        r3.setSpacing(10)
        self.btn_prev = QPushButton("Preview Stamp / Signature")
        self.btn_prev.setObjectName("AccentBtn")
        self.btn_prev.clicked.connect(self._preview_overlay)

        self.btn_apply = QPushButton("Apply to PDF")
        self.btn_apply.setObjectName("PrimaryBtn")
        self.btn_apply.clicked.connect(self._apply_pdf)

        self.btn_open = QPushButton("Open Folder")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(lambda: os.startfile(os.path.dirname(self._last_out)) if self._last_out and os.name == "nt" else None)

        r3.addWidget(self.btn_prev)
        r3.addWidget(self.btn_apply)
        r3.addWidget(self.btn_open)
        r3.addStretch(1)
        card.main_layout.addLayout(r3)

        self.status_lbl = QLabel("Ready. Preview your stamp or signature, then click 'Apply to PDF'.")
        self.status_lbl.setObjectName("StatusText")
        self.busy_bar = _make_busy_bar()
        card.main_layout.addWidget(self.status_lbl)
        card.main_layout.addWidget(self.busy_bar)
        lay.addWidget(card)

        prev_card = NeonCard("Overlay Preview")
        self.prev_lbl = QLabel("Click 'Preview Stamp / Signature' to inspect before stamping.")
        self.prev_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.prev_lbl.setMinimumHeight(180)
        prev_card.main_layout.addWidget(self.prev_lbl, 1)
        lay.addWidget(prev_card, 1)

        QTimer.singleShot(150, self._preview_overlay)

    def _on_mode_change(self, _):
        is_sig = self.mode_cb.currentData() == "sig"
        self.sig_pick.setVisible(is_sig)
        self.preset_cb.setVisible(not is_sig)
        self.stamp_txt.setVisible(not is_sig)
        self.stamp_sub.setVisible(not is_sig)

    def _on_preset_change(self, txt):
        if txt != "Custom":
            self.stamp_txt.setText(txt)
            self._preview_overlay()

    def _build_overlay(self):
        opac = self.opac_spin.value()
        if self.mode_cb.currentData() == "sig":
            sp = self.sig_pick.text()
            if not os.path.isfile(sp):
                raise FileNotFoundError("Select a signature PNG or JPG file first.")
            return pdf_stamp.load_signature_image(sp, opacity=opac, strip_white_bg=True)
        label = self.stamp_txt.text().strip() or "APPROVED"
        preset_key = self.preset_cb.currentText().upper()
        col_hex = pdf_stamp.STAMP_PRESETS.get(preset_key, ("#c81e3d", label))[0]
        return pdf_stamp.create_office_stamp_image(label, color_hex=col_hex, subtext=self.stamp_sub.text(), opacity=opac)

    def _preview_overlay(self):
        try:
            ov = self._build_overlay()
            self.prev_lbl.setPixmap(pil_to_qpixmap(ov, 220))
        except Exception as exc:
            self.prev_lbl.clear()
            self.prev_lbl.setText(str(exc))

    def _apply_pdf(self):
        pdf_p = self.pdf_pick.text()
        if not os.path.isfile(pdf_p):
            set_status_state(self.status_lbl, "warn", "Select a target PDF file first.")
            return
        try:
            ov = self._build_overlay()
            self.prev_lbl.setPixmap(pil_to_qpixmap(ov, 220))
        except Exception as exc:
            set_status_state(self.status_lbl, "error", str(exc))
            return

        pages = self.pages_in.text().strip() or "last"
        pos = self.pos_cb.currentText()
        w_ratio = self.size_spin.value() / 100.0

        self.btn_apply.setEnabled(False)
        self.busy_bar.setVisible(True)
        set_status_state(self.status_lbl, "busy", "Overlaying onto PDF pages...")

        def _done(res):
            self.busy_bar.setVisible(False)
            self.btn_apply.setEnabled(True)
            self._last_out = res["out_path"]
            self.btn_open.setEnabled(True)
            msg = f"Stamped {res['pages_stamped']}/{res['total_pages']} page(s) ({format_bytes(res['size'])}): {res['out_path']}"
            set_status_state(self.status_lbl, "ok", msg)
            self.log_fn(f"[PDF Stamp] {msg}")

        def _err(e):
            self.busy_bar.setVisible(False)
            self.btn_apply.setEnabled(True)
            set_status_state(self.status_lbl, "error", f"Failed: {e}")

        run_async(
            self,
            lambda: pdf_stamp.apply_overlay_to_pdf(pdf_p, ov, page_spec=pages, position=pos, width_ratio=w_ratio),
            _done,
            _err,
        )


# ==============================================================================
# [23] DOCUMENT COMPARE & TEXT POLISHER
# ==============================================================================
class DocPolisherPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        lay.addWidget(
            make_page_header(
                "[23] Document Compare & Text Polisher",
                "Compare two document drafts (.txt, .md, .pdf, .docx, or pasted text) and clean broken PDF copy-paste formatting.",
            )
        )

        tabs = QTabWidget()
        tabs.addTab(self._build_diff_tab(), "Document Compare (Diff)")
        tabs.addTab(self._build_polish_tab(), "Copy-Paste Text Polisher")
        lay.addWidget(tabs, 1)

    def _build_diff_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(10)

        # File loaders row
        f_row = QHBoxLayout()
        f_row.setSpacing(10)
        b_load_a = QPushButton("Load File A (.txt/.pdf/.docx)")
        b_load_a.clicked.connect(lambda: self._load_file_into(self.diff_a))
        b_load_b = QPushButton("Load File B (.txt/.pdf/.docx)")
        b_load_b.clicked.connect(lambda: self._load_file_into(self.diff_b))
        b_cmp = QPushButton("Compare Versions")
        b_cmp.setObjectName("PrimaryBtn")
        b_cmp.clicked.connect(self._run_diff)
        b_clr = QPushButton("Clear")
        b_clr.clicked.connect(self._clear_diff)
        f_row.addWidget(b_load_a)
        f_row.addWidget(b_load_b)
        f_row.addStretch(1)
        f_row.addWidget(b_clr)
        f_row.addWidget(b_cmp)
        v.addLayout(f_row)

        ed_row = QHBoxLayout()
        ed_row.setSpacing(10)
        self.diff_a = QTextEdit()
        self.diff_a.setPlaceholderText("Original text (Version A)...")
        self.diff_a.setMinimumHeight(140)
        self.diff_b = QTextEdit()
        self.diff_b.setPlaceholderText("Revised text (Version B)...")
        self.diff_b.setMinimumHeight(140)
        ed_row.addWidget(self.diff_a, 1)
        ed_row.addWidget(self.diff_b, 1)
        v.addLayout(ed_row)

        self.diff_status = QLabel("Paste text or load two files, then click 'Compare Versions'.")
        self.diff_status.setObjectName("StatusText")
        v.addWidget(self.diff_status)

        self.diff_out = OutputBox(170)
        v.addWidget(self.diff_out, 1)
        return w

    def _load_file_into(self, editor):
        p, _ = QFileDialog.getOpenFileName(
            self, "Load Document", "", "Documents (*.txt *.md *.pdf *.docx *.csv *.json *.py);;All Files (*.*)"
        )
        if not p:
            return
        try:
            txt = doc_polisher.read_document_text(p)
            editor.setPlainText(txt)
            set_status_state(self.diff_status, "idle", f"Loaded '{os.path.basename(p)}' ({len(txt):,} chars).")
        except Exception as exc:
            set_status_state(self.diff_status, "error", f"Could not read file: {exc}")

    def _clear_diff(self):
        self.diff_a.clear()
        self.diff_b.clear()
        self.diff_out.clear()
        set_status_state(self.diff_status, "idle", "Cleared. Paste text or load two files to compare.")

    def _run_diff(self):
        a = self.diff_a.toPlainText()
        b = self.diff_b.toPlainText()
        if not a and not b:
            set_status_state(self.diff_status, "warn", "Enter or load text in both boxes first.")
            return
        res = doc_polisher.compare_texts(a, b, "Version A", "Version B")
        self.diff_out.setPlainText(res["diff_text"])
        if res["identical"]:
            set_status_state(self.diff_status, "ok", "100% identical (0 differences found).")
        else:
            set_status_state(
                self.diff_status,
                "busy",
                f"Similarity: {res['similarity_pct']}%  |  +{res['added_lines']} added line(s)  |  -{res['removed_lines']} removed line(s)",
            )
        self.log_fn(f"[Doc Compare] Similarity {res['similarity_pct']}% (+{res['added_lines']}/-{res['removed_lines']})")

    def _build_polish_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(10)

        self.pol_in = QTextEdit()
        self.pol_in.setPlaceholderText("Paste messy text copied from a PDF, email, or web page here...")
        self.pol_in.setMinimumHeight(140)
        self.pol_in.textChanged.connect(self._update_stats)
        v.addWidget(self.pol_in)

        opt = QHBoxLayout()
        opt.setSpacing(12)
        self.chk_breaks = QCheckBox("Join broken PDF line breaks")
        self.chk_breaks.setChecked(True)
        self.chk_spaces = QCheckBox("Collapse extra spaces")
        self.chk_spaces.setChecked(True)
        self.chk_blanks = QCheckBox("Remove blank lines")

        self.case_cb = QComboBox()
        self.case_cb.setMinimumWidth(145)
        self.case_cb.addItem("Keep Case", "keep")
        self.case_cb.addItem("Sentence case", "sentence")
        self.case_cb.addItem("Title Case", "title")
        self.case_cb.addItem("UPPERCASE", "upper")
        self.case_cb.addItem("lowercase", "lower")

        opt.addWidget(self.chk_breaks)
        opt.addWidget(self.chk_spaces)
        opt.addWidget(self.chk_blanks)
        opt.addWidget(self.case_cb)
        opt.addStretch(1)
        v.addLayout(opt)

        act = QHBoxLayout()
        act.setSpacing(10)
        b_go = QPushButton("Polish Text")
        b_go.setObjectName("PrimaryBtn")
        b_go.clicked.connect(self._run_polish)

        b_cpy = QPushButton("Copy Result")
        b_cpy.setObjectName("AccentBtn")
        b_cpy.clicked.connect(self._copy_polished)

        self.pol_stats = QLabel("0 words | 0 chars | 0 lines | Reading time: 0s")
        self.pol_stats.setObjectName("Muted")
        act.addWidget(b_go)
        act.addWidget(b_cpy)
        act.addSpacing(8)
        act.addWidget(self.pol_stats, 1)
        v.addLayout(act)

        self.pol_out = OutputBox(150)
        v.addWidget(self.pol_out, 1)
        return w

    def _update_stats(self):
        st = doc_polisher.compute_text_stats(self.pol_in.toPlainText())
        self.pol_stats.setText(
            f"{st['words']:,} words  |  {st['chars']:,} chars ({st['chars_no_spaces']:,} no spaces)  |  "
            f"{st['lines']} lines  |  {st['paragraphs']} paragraphs  |  Est. reading time: {st['reading_time']}"
        )

    def _run_polish(self):
        raw = self.pol_in.toPlainText()
        if not raw.strip():
            return
        cleaned = doc_polisher.polish_text(
            raw,
            fix_pdf_breaks=self.chk_breaks.isChecked(),
            collapse_spaces=self.chk_spaces.isChecked(),
            remove_blank_lines=self.chk_blanks.isChecked(),
            case_mode=self.case_cb.currentData(),
        )
        self.pol_out.setPlainText(cleaned)
        st = doc_polisher.compute_text_stats(cleaned)
        self.pol_stats.setText(
            f"Polished: {st['words']:,} words  |  {st['chars']:,} chars  |  {st['paragraphs']} paragraphs  |  Est. reading time: {st['reading_time']}"
        )

    def _copy_polished(self):
        txt = self.pol_out.toPlainText()
        if txt:
            copy_to_clipboard(txt)
            self.log_fn("[Text Polisher] Copied cleaned text to clipboard.")


# ==============================================================================
# [24] INVOICE & KWITANSI PDF GENERATOR
# ==============================================================================
class InvoiceGenPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self._last_pdf = None
        self._last_preview_img = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)
        lay.addWidget(
            make_page_header(
                "[24] Invoice & Kwitansi PDF Generator",
                "Create clean printable A4 PDF Invoices and Kwitansi receipts with logo, tax/discount calculation, and Indonesian Terbilang.",
            )
        )

        body = QHBoxLayout()
        body.setSpacing(12)

        # Left column (Form + Item table)
        left = QVBoxLayout()
        left.setSpacing(8)

        meta_card = NeonCard("Document Details")
        meta_card.main_layout.setContentsMargins(12, 10, 12, 10)
        meta_card.main_layout.setSpacing(7)
        r1 = QHBoxLayout()
        r1.setSpacing(8)
        self.doc_type = QComboBox()
        self.doc_type.addItems(["INVOICE", "KWITANSI"])
        self.doc_type.setMinimumWidth(132)
        self.currency = QComboBox()
        self.currency.addItems(["IDR", "USD"])
        self.currency.setMinimumWidth(96)
        self.doc_no = QLineEdit(f"INV-{time.strftime('%Y%m%d')}-001")
        self.doc_no.setMinimumWidth(155)
        r1.addWidget(QLabel("Type:"))
        r1.addWidget(self.doc_type)
        r1.addWidget(QLabel("Currency:"))
        r1.addWidget(self.currency)
        r1.addWidget(QLabel("No:"))
        r1.addWidget(self.doc_no, 1)
        meta_card.main_layout.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        self.sender_in = QLineEdit()
        self.sender_in.setPlaceholderText("Your Name / Company...")
        self.client_in = QLineEdit()
        self.client_in.setPlaceholderText("Client / Recipient Name...")
        r2.addWidget(QLabel("From:"))
        r2.addWidget(self.sender_in, 1)
        r2.addWidget(QLabel("To:"))
        r2.addWidget(self.client_in, 1)
        meta_card.main_layout.addLayout(r2)

        r3 = QHBoxLayout()
        r3.setSpacing(8)
        self.doc_date = QLineEdit(time.strftime("%Y-%m-%d"))
        self.doc_date.setFixedWidth(108)
        self.logo_pick = PathPickerRow("Optional company logo (.png / .jpg)...", mode="file", file_filter="Images (*.png *.jpg *.jpeg)")
        r3.addWidget(QLabel("Date:"))
        r3.addWidget(self.doc_date)
        r3.addWidget(self.logo_pick, 1)
        meta_card.main_layout.addLayout(r3)
        left.addWidget(meta_card)

        items_card = NeonCard("Line Items")
        items_card.main_layout.setContentsMargins(12, 10, 12, 10)
        items_card.main_layout.setSpacing(7)
        self.item_tbl = QTableWidget(2, 3)
        self.item_tbl.setHorizontalHeaderLabels(["Item Description", "Qty", "Unit Price"])
        self.item_tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.item_tbl.setColumnWidth(1, 58)
        self.item_tbl.setColumnWidth(2, 106)
        self.item_tbl.setMinimumHeight(104)
        self.item_tbl.setMaximumHeight(170)
        self.item_tbl.setItem(0, 0, QTableWidgetItem("Jasa Desain / Layanan"))
        self.item_tbl.setItem(0, 1, QTableWidgetItem("1"))
        self.item_tbl.setItem(0, 2, QTableWidgetItem("500000"))
        self.item_tbl.setItem(1, 0, QTableWidgetItem(""))
        self.item_tbl.setItem(1, 1, QTableWidgetItem("1"))
        self.item_tbl.setItem(1, 2, QTableWidgetItem("0"))
        items_card.main_layout.addWidget(self.item_tbl)

        row_btns = QHBoxLayout()
        row_btns.setSpacing(6)
        b_add = QPushButton("+ Add Row")
        b_add.clicked.connect(self._add_row)
        b_rem = QPushButton("Remove")
        b_rem.clicked.connect(self._remove_row)
        self.disc_spin = QDoubleSpinBox()
        self.disc_spin.setRange(0, 100)
        self.disc_spin.setSuffix("% Disc")
        self.disc_spin.setMinimumWidth(124)
        self.tax_spin = QDoubleSpinBox()
        self.tax_spin.setRange(0, 50)
        self.tax_spin.setValue(0)
        self.tax_spin.setSuffix("% PPN")
        self.tax_spin.setMinimumWidth(124)
        row_btns.addWidget(b_add)
        row_btns.addWidget(b_rem)
        row_btns.addStretch(1)
        row_btns.addWidget(self.disc_spin)
        row_btns.addWidget(self.tax_spin)
        items_card.main_layout.addLayout(row_btns)

        self.notes_in = QLineEdit()
        self.notes_in.setPlaceholderText("Payment notes (e.g. Transfer BCA 1234567890 a/n Nama Anda)")
        items_card.main_layout.addWidget(self.notes_in)

        act_row = QHBoxLayout()
        act_row.setSpacing(8)
        self.btn_prev = QPushButton("Preview A4")
        self.btn_prev.setObjectName("AccentBtn")
        self.btn_prev.clicked.connect(self._preview_invoice)
        self.btn_save = QPushButton("Save PDF")
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.clicked.connect(self._save_pdf)
        self.btn_open = QPushButton("Open PDF")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(lambda: os.startfile(self._last_pdf) if self._last_pdf and os.name == "nt" else None)
        act_row.addWidget(self.btn_prev)
        act_row.addWidget(self.btn_save)
        act_row.addWidget(self.btn_open)
        act_row.addStretch(1)
        items_card.main_layout.addLayout(act_row)

        self.inv_status = QLabel("Fill details and click 'Preview A4' or 'Save PDF'.")
        self.inv_status.setObjectName("StatusText")
        items_card.main_layout.addWidget(self.inv_status)
        left.addWidget(items_card, 1)

        # Right column (Live A4 Preview)
        prev_card = NeonCard("A4 Document Preview")
        prev_card.main_layout.setContentsMargins(12, 10, 12, 10)
        self.prev_lbl = QLabel("Click 'Preview A4' to render your Invoice / Kwitansi.")
        self.prev_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.prev_lbl.setWordWrap(True)
        self.prev_lbl.setMinimumSize(210, 296)
        self.prev_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        prev_card.main_layout.addWidget(self.prev_lbl, 1)

        body.addLayout(left, 63)
        body.addWidget(prev_card, 37)
        lay.addLayout(body, 1)

    def _render_preview_pixmap(self):
        if self._last_preview_img is None:
            return
        avail_w = max(210, self.prev_lbl.width() - 8)
        avail_h = max(296, self.prev_lbl.height() - 8)
        raw_pix = pil_to_qpixmap(self._last_preview_img, max(avail_w, avail_h) * 2)
        scaled = raw_pix.scaled(
            avail_w,
            avail_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.prev_lbl.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._last_preview_img is not None:
            self._render_preview_pixmap()

    def _add_row(self):
        r = self.item_tbl.rowCount()
        self.item_tbl.insertRow(r)
        self.item_tbl.setItem(r, 0, QTableWidgetItem(""))
        self.item_tbl.setItem(r, 1, QTableWidgetItem("1"))
        self.item_tbl.setItem(r, 2, QTableWidgetItem("0"))

    def _remove_row(self):
        r = self.item_tbl.currentRow()
        if r >= 0 and self.item_tbl.rowCount() > 1:
            self.item_tbl.removeRow(r)

    def _collect_data(self):
        items = []
        for r in range(self.item_tbl.rowCount()):
            d_it = self.item_tbl.item(r, 0)
            q_it = self.item_tbl.item(r, 1)
            p_it = self.item_tbl.item(r, 2)
            desc = d_it.text().strip() if d_it else ""
            if not desc:
                continue
            try:
                qty = float((q_it.text() if q_it else "1").replace(",", "."))
            except ValueError:
                qty = 1.0
            try:
                raw_p = (p_it.text() if p_it else "0").replace(".", "").replace(",", "").strip()
                price = float(raw_p) if raw_p else 0.0
            except ValueError:
                price = 0.0
            items.append({"desc": desc, "qty": qty, "price": price})
        if not items:
            raise ValueError("Enter at least one line item with a description.")
        return {
            "doc_type": self.doc_type.currentText(),
            "doc_no": self.doc_no.text().strip(),
            "date": self.doc_date.text().strip(),
            "sender": self.sender_in.text().strip() or "Perusahaan / Nama Anda",
            "client": self.client_in.text().strip() or "Nama Klien",
            "currency": self.currency.currentText(),
            "logo_path": self.logo_pick.text(),
            "items": items,
            "discount_pct": self.disc_spin.value(),
            "tax_pct": self.tax_spin.value(),
            "notes": self.notes_in.text().strip(),
        }

    def _preview_invoice(self):
        try:
            data = self._collect_data()
            im, calc = invoice_gen.render_invoice_image(data)
            self._last_preview_img = im
            self._render_preview_pixmap()
            set_status_state(
                self.inv_status,
                "ok",
                f"Preview ready | Grand Total: {invoice_gen.format_money(calc['grand_total'], data['currency'])}",
            )
        except Exception as exc:
            set_status_state(self.inv_status, "error", str(exc))

    def _save_pdf(self):
        try:
            data = self._collect_data()
        except Exception as exc:
            set_status_state(self.inv_status, "error", str(exc))
            return

        safe_no = "".join(c if c.isalnum() or c in "-_" else "_" for c in (data["doc_no"] or "invoice"))
        default_p = os.path.join(get_downloads_dir(), f"{safe_no}.pdf")
        out_p, _ = QFileDialog.getSaveFileName(self, "Save Invoice PDF", default_p, "PDF Document (*.pdf)")
        if not out_p:
            return
        try:
            im, res = invoice_gen.generate_invoice_pdf(data, out_pdf_path=out_p)
            self._last_preview_img = im
            self._render_preview_pixmap()
            self._last_pdf = res["out_path"]
            self.btn_open.setEnabled(True)
            msg = f"Saved PDF ({format_bytes(res['size'])}) | Total: {invoice_gen.format_money(res['grand_total'], data['currency'])}"
            set_status_state(self.inv_status, "ok", msg)
            self.log_fn(f"[Invoice Gen] Saved {res['out_path']}")
        except Exception as exc:
            set_status_state(self.inv_status, "error", str(exc))


# ==============================================================================
# [25] OFFICE PRODUCTIVITY: POMODORO TIMER & QUICK REPLY SNIPPETS
# ==============================================================================
class OfficeFocusPanel(QWidget):
    PRESETS = [
        ("Classic Pomodoro (25m / 5m)", 25, 5),
        ("Deep Work (50m / 10m)", 50, 10),
        ("Quick Sprint (15m / 3m)", 15, 3),
        ("Custom...", None, None),
    ]

    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self._data = office_focus.load_productivity_data()
        self._running = False
        self._phase = "work"  # 'work' or 'break'
        self._remaining = 25 * 60
        self._total_sec = 25 * 60
        self._selected_snippet_idx = None

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        lay.addWidget(
            make_page_header(
                "[25] Office Productivity: Pomodoro & Quick Snippets",
                "Structured work/break focus timer with pause control and reusable office reply templates.",
            )
        )

        tabs = QTabWidget()
        tabs.addTab(self._build_pomo_tab(), "Pomodoro Focus Timer")
        tabs.addTab(self._build_snippets_tab(), "Quick Reply Snippets")
        lay.addWidget(tabs, 1)

    def _build_pomo_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(12)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_clock = KpiCard("REMAINING TIME", "25:00", tone="accent")
        self.kpi_phase = KpiCard("CURRENT PHASE", "WORK FOCUS", tone="data")
        self.kpi_done = KpiCard("SESSIONS TODAY", str(self._data["pomodoro_completed"]), tone="ok")
        self.kpi_done.set_value(str(self._data["pomodoro_completed"]), self._data["pomodoro_date"])
        for k in (self.kpi_clock, self.kpi_phase, self.kpi_done):
            kpi_row.addWidget(k, 1)
        v.addLayout(kpi_row)

        ctrl = NeonCard("Timer Controls")
        r1 = QHBoxLayout()
        r1.setSpacing(8)
        self.preset_cb = QComboBox()
        self.preset_cb.setMinimumWidth(210)
        for lbl, wm, bm in self.PRESETS:
            self.preset_cb.addItem(lbl, (wm, bm))
        self.preset_cb.currentIndexChanged.connect(self._on_preset)

        self.work_spin = QSpinBox()
        self.work_spin.setRange(1, 180)
        self.work_spin.setValue(25)
        self.work_spin.setSuffix("m work")
        self.work_spin.setVisible(False)

        self.break_spin = QSpinBox()
        self.break_spin.setRange(1, 60)
        self.break_spin.setValue(5)
        self.break_spin.setSuffix("m break")
        self.break_spin.setVisible(False)

        self.btn_start = QPushButton("Start Focus")
        self.btn_start.setObjectName("PrimaryBtn")
        self.btn_start.clicked.connect(self._toggle_start_pause)

        self.btn_reset = QPushButton("Reset")
        self.btn_reset.clicked.connect(self._reset_timer)

        self.btn_switch = QPushButton("Switch Work / Break")
        self.btn_switch.setObjectName("AccentBtn")
        self.btn_switch.clicked.connect(self._switch_phase)

        r1.addWidget(self.preset_cb)
        r1.addWidget(self.work_spin)
        r1.addWidget(self.break_spin)
        r1.addStretch(1)
        r1.addWidget(self.btn_switch)
        r1.addWidget(self.btn_reset)
        r1.addWidget(self.btn_start)
        ctrl.main_layout.addLayout(r1)

        self.pomo_bar = QProgressBar()
        self.pomo_bar.setRange(0, 100)
        self.pomo_bar.setValue(0)
        ctrl.main_layout.addWidget(self.pomo_bar)

        goal_row = QHBoxLayout()
        goal_row.setSpacing(8)
        self.goal_in = QLineEdit(self._data.get("daily_goal", ""))
        self.goal_in.setPlaceholderText("Current focus task (e.g. Finish monthly Q4 finance recap)...")
        goal_row.addWidget(QLabel("Focus Goal:"))
        goal_row.addWidget(self.goal_in, 1)
        ctrl.main_layout.addLayout(goal_row)

        v.addWidget(ctrl)
        v.addStretch(1)
        return w

    def _get_phase_minutes(self):
        wm, bm = self.preset_cb.currentData()
        if wm is None:
            return self.work_spin.value(), self.break_spin.value()
        return wm, bm

    def _on_preset(self, idx):
        wm, _ = self.preset_cb.itemData(idx)
        is_cust = wm is None
        self.work_spin.setVisible(is_cust)
        self.break_spin.setVisible(is_cust)
        if not self._running:
            self._reset_timer()

    def _render_clock(self):
        m, s = divmod(max(0, self._remaining), 60)
        self.kpi_clock.set_value(f"{m:02d}:{s:02d}", "Running" if self._running else "Paused / Ready")
        pct = int(((self._total_sec - self._remaining) / float(max(1, self._total_sec))) * 100)
        self.pomo_bar.setValue(max(0, min(100, pct)))

    def _toggle_start_pause(self):
        if self._running:
            self._running = False
            self._timer.stop()
            self.btn_start.setText("Resume")
            self._render_clock()
            return
        if self._remaining <= 0:
            self._reset_timer()
        self._running = True
        self.btn_start.setText("Pause")
        self._timer.start(1000)
        self._render_clock()

    def _reset_timer(self):
        self._running = False
        self._timer.stop()
        wm, bm = self._get_phase_minutes()
        mins = wm if self._phase == "work" else bm
        self._total_sec = mins * 60
        self._remaining = self._total_sec
        self.btn_start.setText("Start Focus" if self._phase == "work" else "Start Break")
        self.kpi_phase.set_value("WORK FOCUS" if self._phase == "work" else "SHORT BREAK", f"{mins} min session", tone="data" if self._phase == "work" else "ok")
        self._render_clock()

    def _switch_phase(self):
        self._phase = "break" if self._phase == "work" else "work"
        self._reset_timer()

    def _tick(self):
        self._remaining -= 1
        self._render_clock()
        if self._remaining <= 0:
            self._timer.stop()
            self._running = False
            if self._phase == "work":
                self._data = office_focus.increment_pomodoro_count(self.goal_in.text().strip())
                self.kpi_done.set_value(str(self._data["pomodoro_completed"]), self._data["pomodoro_date"])
                trigger_alert("JORDI Pomodoro", "Focus session complete! Time for a short break.")
                self.log_fn("[Pomodoro] Work session completed.")
                self._phase = "break"
            else:
                trigger_alert("JORDI Pomodoro", "Break finished! Ready for the next work block.")
                self.log_fn("[Pomodoro] Break finished.")
                self._phase = "work"
            self._reset_timer()

    def _build_snippets_tab(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setSpacing(12)

        # Left list + search
        left = QVBoxLayout()
        left.setSpacing(8)
        self.sn_search = QLineEdit()
        self.sn_search.setPlaceholderText("Filter snippets...")
        self.sn_search.setClearButtonEnabled(True)
        self.sn_search.textChanged.connect(self._refresh_snippet_list)

        self.sn_list = QListWidget()
        self.sn_list.currentRowChanged.connect(self._on_snippet_selected)

        b_new = QPushButton("+ New Snippet")
        b_new.setObjectName("AccentBtn")
        b_new.clicked.connect(self._new_snippet)

        left.addWidget(self.sn_search)
        left.addWidget(self.sn_list, 1)
        left.addWidget(b_new)

        # Right editor + actions
        right = QVBoxLayout()
        right.setSpacing(8)
        r_meta = QHBoxLayout()
        r_meta.setSpacing(8)
        self.sn_title = QLineEdit()
        self.sn_title.setPlaceholderText("Snippet title (e.g. Balasan Konfirmasi Email)")
        self.sn_cat = QLineEdit()
        self.sn_cat.setPlaceholderText("Category (Email / WA / Finance)")
        self.sn_cat.setMaximumWidth(170)
        r_meta.addWidget(self.sn_title, 1)
        r_meta.addWidget(self.sn_cat)
        right.addLayout(r_meta)

        self.sn_body = QTextEdit()
        self.sn_body.setPlaceholderText("Type reusable office message, bank info, or report template here...")
        right.addWidget(self.sn_body, 1)

        r_act = QHBoxLayout()
        r_act.setSpacing(8)
        self.btn_sn_copy = QPushButton("Copy to Clipboard")
        self.btn_sn_copy.setObjectName("PrimaryBtn")
        self.btn_sn_copy.clicked.connect(self._copy_snippet)

        self.btn_sn_save = QPushButton("Save Snippet")
        self.btn_sn_save.setObjectName("AccentBtn")
        self.btn_sn_save.clicked.connect(self._save_snippet)

        self.btn_sn_del = QPushButton("Delete")
        self.btn_sn_del.clicked.connect(self._delete_snippet)

        r_act.addWidget(self.btn_sn_copy)
        r_act.addWidget(self.btn_sn_save)
        r_act.addWidget(self.btn_sn_del)
        r_act.addStretch(1)
        right.addLayout(r_act)

        self.sn_status = QLabel("Select a template on the left to copy, edit, or create a new snippet.")
        self.sn_status.setObjectName("StatusText")
        right.addWidget(self.sn_status)

        h.addLayout(left, 4)
        h.addLayout(right, 7)

        self._filtered_indices = []
        self._refresh_snippet_list()
        return w

    def _refresh_snippet_list(self):
        q = self.sn_search.text().strip().lower()
        self._data = office_focus.load_productivity_data()
        self.sn_list.clear()
        self._filtered_indices = []
        for idx, sn in enumerate(self._data["snippets"]):
            blob = f"{sn['title']} {sn['category']} {sn['body']}".lower()
            if not q or q in blob:
                self._filtered_indices.append(idx)
                self.sn_list.addItem(f"[{sn['category']}]  {sn['title']}")
        if self._filtered_indices:
            self.sn_list.setCurrentRow(0)

    def _on_snippet_selected(self, row):
        if 0 <= row < len(self._filtered_indices):
            real_idx = self._filtered_indices[row]
            sn = self._data["snippets"][real_idx]
            self._selected_snippet_idx = real_idx
            self.sn_title.setText(sn["title"])
            self.sn_cat.setText(sn["category"])
            self.sn_body.setPlainText(sn["body"])

    def _new_snippet(self):
        self._selected_snippet_idx = None
        self.sn_list.clearSelection()
        self.sn_title.clear()
        self.sn_cat.setText("General")
        self.sn_body.clear()
        self.sn_title.setFocus()
        set_status_state(self.sn_status, "idle", "Creating new snippet. Fill fields and click 'Save Snippet'.")

    def _save_snippet(self):
        title = self.sn_title.text().strip()
        body = self.sn_body.toPlainText().strip()
        if not title or not body:
            set_status_state(self.sn_status, "warn", "Title and body text are required.")
            return
        self._data = office_focus.add_or_update_snippet(title, self.sn_cat.text(), body, index=self._selected_snippet_idx)
        self._refresh_snippet_list()
        set_status_state(self.sn_status, "ok", f"Saved snippet '{title}'.")
        self.log_fn(f"[Snippets] Saved '{title}'.")

    def _delete_snippet(self):
        if self._selected_snippet_idx is None:
            return
        title = self.sn_title.text().strip()
        if QMessageBox.question(self, "Delete Snippet", f"Delete snippet '{title}'?") != QMessageBox.StandardButton.Yes:
            return
        self._data = office_focus.delete_snippet(self._selected_snippet_idx)
        self._selected_snippet_idx = None
        self._refresh_snippet_list()
        set_status_state(self.sn_status, "ok", f"Deleted snippet '{title}'.")

    def _copy_snippet(self):
        body = self.sn_body.toPlainText()
        if not body.strip():
            set_status_state(self.sn_status, "warn", "Nothing to copy.")
            return
        copy_to_clipboard(body)
        set_status_state(self.sn_status, "ok", f"Copied '{self.sn_title.text().strip() or 'snippet'}' to clipboard.")
        self.log_fn("[Snippets] Copied template to clipboard.")
