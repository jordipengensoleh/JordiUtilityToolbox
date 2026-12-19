"""
PySide6 GUI Panels for Home Workbench, [R] Reports, [T] Appearance & Themes & [D] About
Creator: Jordi Si Kasep Soleh
"""

import os
import sys

from PIL import Image
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from gui.i18n import save_gui_settings, tr
from gui.theme import (
    THEMES,
    KpiCard,
    NeonCard,
    make_page_header,
    pil_to_qpixmap,
    resolve_theme_key,
    run_async,
)
from tools import dep_manager, network_recon, report_exporter, system_monitor
from tools.ui import OPERATOR_NAME, format_bytes, get_app_dir, is_admin


def get_panda_pixmap(size=128):
    """Load the bundled Cyber Panda icon as a QPixmap."""
    candidates = [
        os.path.join(get_app_dir(), "assets", "jordi_panda.ico"),
        os.path.join(getattr(sys, "_MEIPASS", ""), "assets", "jordi_panda.ico"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "jordi_panda.ico"),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            try:
                with Image.open(p) as im:
                    return pil_to_qpixmap(im, size)
            except Exception:
                pass
    return QPixmap()


# ==============================================================================
# HOME WORKBENCH (ASYMMETRIC 65/35 LAYOUT, RHYTHM 2)
# ==============================================================================
class HomeDashboardPanel(QWidget):
    def __init__(self, navigate_fn, lang="en", parent=None):
        super().__init__(parent)
        self.navigate_fn = navigate_fn
        self.lang = lang

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(16)

        # Compact Brand Identity Strip (Cyber Panda + Title + Creator; no pill eyebrow, no gradient)
        id_strip = QFrame()
        id_strip.setObjectName("IdentityStrip")
        id_h = QHBoxLayout(id_strip)
        id_h.setContentsMargins(18, 14, 18, 14)
        id_h.setSpacing(16)

        panda_lbl = QLabel()
        pix = get_panda_pixmap(64)
        if not pix.isNull():
            panda_lbl.setPixmap(pix)
        panda_lbl.setFixedSize(64, 64)
        id_h.addWidget(panda_lbl)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(4)
        self.title_lbl = QLabel(tr(lang, "hero_title"))
        self.title_lbl.setObjectName("PageTitle")
        self.desc_lbl = QLabel(tr(lang, "hero_desc"))
        self.desc_lbl.setObjectName("Muted")
        self.desc_lbl.setWordWrap(True)
        self.wm_lbl = QLabel(
            f"Creator: {OPERATOR_NAME}  |  {'Administrator' if is_admin() else 'Standard User'}"
        )
        self.wm_lbl.setObjectName("Watermark")
        txt_col.addWidget(self.title_lbl)
        txt_col.addWidget(self.desc_lbl)
        txt_col.addWidget(self.wm_lbl)
        id_h.addLayout(txt_col, 1)

        self.btn_guide_cta = QPushButton(tr(lang, "open_guide_btn"))
        self.btn_guide_cta.setObjectName("AccentBtn")
        self.btn_guide_cta.clicked.connect(lambda: self.navigate_fn("guide"))
        id_h.addWidget(self.btn_guide_cta, alignment=Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(id_strip)

        # Asymmetric 65 / 35 Workbench Split
        body_h = QHBoxLayout()
        body_h.setSpacing(16)

        # --- LEFT COLUMN (65%): Primary Task Focus ---
        left_col = QVBoxLayout()
        left_col.setSpacing(14)

        # Tier 1: Featured High-Value Workflows (2 prominent horizontal action rows)
        self.feat_card = NeonCard(tr(lang, "featured_heading"))
        self.feat_title_lbl = self.feat_card.main_layout.itemAt(0).widget()
        self.featured_defs = [
            (
                "7",
                "07",
                "Universal Target-Size Compressor",
                "Kompres Target Ukuran (200KB)",
                "Shrink PDF, JPG, PNG, Office, Video, or Audio to an exact size like 200KB.",
                "Kecilkan PDF, JPG, PNG, Office, Video, atau Audio ke target ukuran tepat (misal 200KB).",
            ),
            (
                "19",
                "19",
                "Auto Pasfoto & Background Remover",
                "Auto Pasfoto & Ganti Background",
                "Offline AI portrait cutout to Red, Blue, White, or Transparent with 3x4/4x6 crop.",
                "Ganti background foto (Merah/Biru/Putih/Transparan) dengan AI offline + crop 3x4/4x6.",
            ),
        ]
        self.feat_widgets = []
        for idx, (key, code, en_t, id_t, en_d, id_d) in enumerate(self.featured_defs):
            if idx > 0:
                div = QFrame()
                div.setObjectName("RowDivider")
                self.feat_card.main_layout.addWidget(div)
            row_h = QHBoxLayout()
            row_h.setSpacing(12)

            tag = QLabel(code)
            tag.setObjectName("IndexTag")
            tag.setFixedWidth(36)
            tag.setAlignment(Qt.AlignmentFlag.AlignCenter)

            info_v = QVBoxLayout()
            info_v.setSpacing(2)
            t_lbl = QLabel(id_t if lang == "id" else en_t)
            t_lbl.setObjectName("CardHeading")
            d_lbl = QLabel(id_d if lang == "id" else en_d)
            d_lbl.setObjectName("Muted")
            d_lbl.setWordWrap(True)
            info_v.addWidget(t_lbl)
            info_v.addWidget(d_lbl)

            btn_open = QPushButton(tr(lang, "open_tool"))
            btn_open.setObjectName("PrimaryBtn" if idx == 0 else "AccentBtn")
            btn_open.clicked.connect(lambda _, k=key: self.navigate_fn(k))

            row_h.addWidget(tag, alignment=Qt.AlignmentFlag.AlignTop)
            row_h.addLayout(info_v, 1)
            row_h.addWidget(btn_open, alignment=Qt.AlignmentFlag.AlignVCenter)
            self.feat_card.main_layout.addLayout(row_h)
            self.feat_widgets.append((t_lbl, d_lbl, btn_open, en_t, id_t, en_d, id_d))
        left_col.addWidget(self.feat_card)

        # Tier 2: Compact 2-Column Index Rows for Frequent Utilities
        self.util_card = NeonCard(tr(lang, "utilities_heading"))
        self.util_title_lbl = self.util_card.main_layout.itemAt(0).widget()
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self.util_defs = [
            ("16", "16", "Wi-Fi File Drop", "Send files between PC and phone via QR", "Kirim file PC dan HP lewat QR Wi-Fi"),
            ("12", "12", "Privacy && Security Vault", "EXIF strip, file locker, shredder, hash", "Hapus EXIF, enkripsi file, shredder, hash"),
            ("17", "17", "PDF Pro Suite", "Merge, split, lock, unlock, rotate PDF", "Gabung, potong, kunci, buka, putar PDF"),
            ("15", "15", "Password, QR && Hotspot", "Styled QR PNG and timed guest Wi-Fi", "QR .PNG kustom dan hotspot berdurasi"),
            ("3", "03", "Internet Speed Test", "Ping, jitter, download, upload Mbps", "Ukur Ping, jitter, download, upload"),
            ("10", "10", "Network Recon Hub", "LAN scan, port scanner, netstat, SSL", "Scan Wi-Fi, port, netstat, SSL/DNS"),
        ]
        self.util_buttons = []
        for idx, (key, code, title_txt, desc_en, desc_id) in enumerate(self.util_defs):
            d_txt = desc_id if lang == "id" else desc_en
            btn = QPushButton(f"[{code}]  {title_txt}\n{d_txt}")
            btn.setObjectName("QuickRow")
            btn.setMinimumHeight(56)
            btn.clicked.connect(lambda _, k=key: self.navigate_fn(k))
            grid.addWidget(btn, idx // 2, idx % 2)
            self.util_buttons.append((btn, code, title_txt, desc_en, desc_id))
        self.util_card.main_layout.addLayout(grid)
        left_col.addWidget(self.util_card)
        left_col.addStretch(1)

        # --- RIGHT COLUMN (35%): Live Machine Telemetry Rail ---
        right_col = QVBoxLayout()
        right_col.setSpacing(10)

        self.tele_hdr = QLabel(tr(lang, "telemetry_heading"))
        self.tele_hdr.setObjectName("CardHeading")
        right_col.addWidget(self.tele_hdr)

        self.kpi_cpu = KpiCard(tr(lang, "kpi_cpu"), "-", tone="data")
        self.kpi_ram = KpiCard(tr(lang, "kpi_ram"), "-", tone="accent")
        self.kpi_ip = KpiCard(tr(lang, "kpi_ip"), network_recon.get_local_ipv4(), tone="ok")
        self.kpi_ip.set_value(network_recon.get_local_ipv4(), "Active LAN interface")
        self.kpi_mod = KpiCard(tr(lang, "kpi_mod"), "28", tone="default")
        self.kpi_mod.set_value("28", tr(lang, "kpi_mod_sub"))

        for k in (self.kpi_cpu, self.kpi_ram, self.kpi_ip, self.kpi_mod):
            right_col.addWidget(k)

        self.btn_sysmon = QPushButton(tr(lang, "open_sysmon"))
        self.btn_sysmon.clicked.connect(lambda: self.navigate_fn("4"))
        self.btn_themes = QPushButton(tr(lang, "open_themes"))
        self.btn_themes.clicked.connect(lambda: self.navigate_fn("t"))
        right_col.addWidget(self.btn_sysmon)
        right_col.addWidget(self.btn_themes)
        right_col.addStretch(1)

        body_h.addLayout(left_col, 13)
        body_h.addLayout(right_col, 7)
        lay.addLayout(body_h, 1)

        QTimer.singleShot(300, self._load_kpis)

    def _load_kpis(self):
        def _collect():
            cpu, _ = system_monitor._get_cpu_percent(interval=0.1)
            ram_u, ram_t, ram_p = system_monitor._get_ram_stats()
            temp_t, _ = system_monitor._get_cpu_temperature()
            return cpu, ram_u, ram_t, ram_p, temp_t

        def _done(res):
            cpu, ram_u, ram_t, ram_p, temp_t = res
            self.kpi_cpu.set_value(f"{(cpu or 0):.1f}%", f"Temp: {temp_t}")
            self.kpi_ram.set_value(f"{ram_p:.1f}%", f"{format_bytes(ram_u)} / {format_bytes(ram_t)}")

        run_async(self, _collect, _done)

    def apply_language(self, lang):
        self.lang = lang
        self.title_lbl.setText(tr(lang, "hero_title"))
        self.desc_lbl.setText(tr(lang, "hero_desc"))
        self.btn_guide_cta.setText(tr(lang, "open_guide_btn"))
        self.feat_title_lbl.setText(tr(lang, "featured_heading"))
        self.util_title_lbl.setText(tr(lang, "utilities_heading"))
        self.tele_hdr.setText(tr(lang, "telemetry_heading"))
        self.kpi_cpu.lbl_title.setText(tr(lang, "kpi_cpu"))
        self.kpi_ram.lbl_title.setText(tr(lang, "kpi_ram"))
        self.kpi_ip.lbl_title.setText(tr(lang, "kpi_ip"))
        self.kpi_mod.lbl_title.setText(tr(lang, "kpi_mod"))
        self.kpi_mod.lbl_sub.setText(tr(lang, "kpi_mod_sub"))
        self.btn_sysmon.setText(tr(lang, "open_sysmon"))
        self.btn_themes.setText(tr(lang, "open_themes"))
        for t_lbl, d_lbl, btn_open, en_t, id_t, en_d, id_d in self.feat_widgets:
            t_lbl.setText(id_t if lang == "id" else en_t)
            d_lbl.setText(id_d if lang == "id" else en_d)
            btn_open.setText(tr(lang, "open_tool"))
        for btn, code, title_txt, desc_en, desc_id in self.util_buttons:
            d_txt = desc_id if lang == "id" else desc_en
            btn.setText(f"[{code}]  {title_txt}\n{d_txt}")


# ==============================================================================
# [R] DIAGNOSTIC REPORT EXPORTER
# ==============================================================================
class ReportsPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[R] Diagnostic Report Exporter", "Save recorded session diagnostics to HTML, TXT, or JSON files."))

        h = QHBoxLayout()
        h.setSpacing(8)
        b_ref = QPushButton("Refresh History")
        b_ref.setObjectName("AccentBtn")
        b_ref.clicked.connect(self._refresh)
        b_html = QPushButton("Export HTML")
        b_html.setObjectName("PrimaryBtn")
        b_html.clicked.connect(lambda: self._export("html"))
        b_txt = QPushButton("Export TXT")
        b_txt.clicked.connect(lambda: self._export("txt"))
        b_json = QPushButton("Export JSON")
        b_json.clicked.connect(lambda: self._export("json"))
        b_open = QPushButton("Open reports/ Folder")
        b_open.clicked.connect(self._open_folder)
        for w in (b_ref, b_html, b_txt, b_json, b_open):
            h.addWidget(w)
        h.addStretch(1)
        lay.addLayout(h)

        self.empty_lbl = QLabel("No diagnostic results recorded yet. Run Web Scanner, Stability Test, or Speed Test to log entries here.")
        self.empty_lbl.setObjectName("Muted")
        self.empty_lbl.setWordWrap(True)
        lay.addWidget(self.empty_lbl)

        self.tbl = QTableWidget(0, 4)
        self.tbl.setHorizontalHeaderLabels(["#", "Module", "Title", "Timestamp"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tbl, 1)
        self._refresh()

    def _refresh(self):
        reps = report_exporter.get_session_reports()
        self.empty_lbl.setVisible(len(reps) == 0)
        self.tbl.setRowCount(len(reps))
        for r, entry in enumerate(reps):
            self.tbl.setItem(r, 0, QTableWidgetItem(str(entry["id"])))
            self.tbl.setItem(r, 1, QTableWidgetItem(entry["module"]))
            self.tbl.setItem(r, 2, QTableWidgetItem(entry["title"]))
            self.tbl.setItem(r, 3, QTableWidgetItem(entry["timestamp"]))

    def _export(self, fmt):
        reps = report_exporter.get_session_reports()
        row = self.tbl.currentRow()
        if not reps:
            QMessageBox.information(self, "No Reports Yet", "Run a diagnostic tool (Web Scanner, Speed Test, etc.) first.")
            return
        entry = reps[row] if 0 <= row < len(reps) else reps[-1]
        out_p = report_exporter.export_entry(entry, fmt=fmt)
        self.log_fn(f"[Reports] Exported {fmt.upper()}: {out_p}")
        QMessageBox.information(self, "Exported", f"Report saved to:\n{out_p}")

    def _open_folder(self):
        os.makedirs(report_exporter.REPORTS_DIR, exist_ok=True)
        if os.name == "nt":
            os.startfile(report_exporter.REPORTS_DIR)


# ==============================================================================
# [T] APPEARANCE & THEMES
# ==============================================================================
class ThemePanel(QWidget):
    def __init__(self, apply_theme_fn, current_theme="cyberpunk", lang="en", parent=None):
        super().__init__(parent)
        self.apply_theme_fn = apply_theme_fn
        self.lang = lang
        self.current_theme = resolve_theme_key(current_theme)
        self._theme_rows = {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(14)

        self.hdr_box = make_page_header(tr(lang, "theme_title"), tr(lang, "theme_sub"))
        self.hdr_title = self.hdr_box.layout().itemAt(0).widget()
        self.hdr_sub = self.hdr_box.layout().itemAt(1).widget()
        lay.addWidget(self.hdr_box)

        self.card = NeonCard(tr(lang, "theme_select_hdr"))
        self.card_hdr_lbl = self.card.main_layout.itemAt(0).widget()

        for idx, (key, cfg) in enumerate(THEMES.items()):
            if idx > 0:
                div = QFrame()
                div.setObjectName("RowDivider")
                self.card.main_layout.addWidget(div)

            rh = QHBoxLayout()
            rh.setContentsMargins(4, 6, 4, 6)
            rh.setSpacing(12)

            # Visual color swatch preview (Canvas + Surface + Accent)
            swatch_h = QHBoxLayout()
            swatch_h.setSpacing(4)
            for col in (cfg["bg"], cfg["panel"], cfg["primary"]):
                sw = QLabel()
                sw.setFixedSize(20, 20)
                sw.setStyleSheet(f"background-color: {col}; border: 1px solid {cfg['ctrl_border']}; border-radius: 4px;")
                swatch_h.addWidget(sw)
            rh.addLayout(swatch_h)

            info_v = QVBoxLayout()
            info_v.setSpacing(2)
            nm = QLabel(cfg["name"])
            nm.setObjectName("CardHeading")
            ds = QLabel(cfg["desc"])
            ds.setObjectName("Muted")
            info_v.addWidget(nm)
            info_v.addWidget(ds)
            rh.addLayout(info_v, 1)

            status_tag = QLabel(tr(lang, "theme_active"))
            status_tag.setObjectName("IndexTag")
            status_tag.setVisible(key == self.current_theme)

            btn = QPushButton(tr(lang, "theme_apply"))
            btn.setObjectName("AccentBtn")
            btn.setVisible(key != self.current_theme)
            btn.clicked.connect(lambda _, k=key: self._select(k))

            rh.addWidget(status_tag)
            rh.addWidget(btn)
            self.card.main_layout.addLayout(rh)
            self._theme_rows[key] = (status_tag, btn)

        lay.addWidget(self.card)
        lay.addStretch(1)

    def _select(self, key):
        save_gui_settings(theme=key)
        self.apply_theme_fn(key)

    def set_active_theme(self, theme_key):
        self.current_theme = resolve_theme_key(theme_key)
        for key, (tag, btn) in self._theme_rows.items():
            is_cur = (key == self.current_theme)
            tag.setVisible(is_cur)
            btn.setVisible(not is_cur)

    def apply_language(self, lang):
        self.lang = lang
        self.hdr_title.setText(tr(lang, "theme_title"))
        self.hdr_sub.setText(tr(lang, "theme_sub"))
        self.card_hdr_lbl.setText(tr(lang, "theme_select_hdr"))
        for _, (tag, btn) in self._theme_rows.items():
            tag.setText(tr(lang, "theme_active"))
            btn.setText(tr(lang, "theme_apply"))


# ==============================================================================
# [D] BUNDLED ENGINES & ABOUT
# ==============================================================================
class DependenciesPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[D] Bundled Engines & About", f"Installed engines and credits | Creator: {OPERATOR_NAME}"))

        self.tbl = QTableWidget(0, 3)
        self.tbl.setHorizontalHeaderLabels(["Package / Engine", "Used By", "Status"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for pkg, mod, used_by in dep_manager.DEPENDENCIES:
            r = self.tbl.rowCount()
            self.tbl.insertRow(r)
            ok = dep_manager._is_installed(pkg, mod)
            self.tbl.setItem(r, 0, QTableWidgetItem(pkg))
            self.tbl.setItem(r, 1, QTableWidgetItem(used_by))
            self.tbl.setItem(r, 2, QTableWidgetItem("READY" if ok else "MISSING"))
        lay.addWidget(self.tbl, 1)

        about = NeonCard("Credits & Build Info")
        about.main_layout.addWidget(QLabel(f"Creator   : {OPERATOR_NAME}"))
        about.main_layout.addWidget(QLabel("Edition   : v3.0 Cyber Panda Desktop Suite (PySide6)"))
        about.main_layout.addWidget(QLabel("Languages : English (EN) and Bahasa Indonesia (ID)"))
        about.main_layout.addWidget(QLabel("Modules   : 28 Tools (incl. 5 Office Suite), Built-in User Guide, Offline AI Portrait"))
        lay.addWidget(about)
