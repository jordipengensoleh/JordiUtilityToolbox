"""
JORDI Toolbox Design System (Cyberpunk Hardware-Console + Lab Paper Light Mode),
Windows 11 Title Bar Helper, Accessible Widgets & QThreadPool Async Engine.
Created By: Jordi Si Kasep Soleh
"""

import ctypes
import os
import sys
import traceback

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import QFont, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from tools.ui import get_app_dir


def _asset_qss_url(filename):
    """Resolve an icon inside assets/ as a forward-slash path usable in Qt QSS."""
    candidates = [
        os.path.join(get_app_dir(), "assets", filename),
        os.path.join(getattr(sys, "_MEIPASS", ""), "assets", filename),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", filename),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p.replace("\\", "/")
    return ""


# Every text & control-border pairing below is verified WCAG AA via contrast-check.py
THEMES = {
    "cyberpunk": {
        "name": "Cyber Panda",
        "desc": "Matte carbon dark with Panda Crimson accent",
        "is_dark": True,
        "bg": "#090b10",
        "sidebar": "#0f1219",
        "panel": "#141923",
        "panel2": "#1c2333",
        "input": "#0a0d14",
        "text": "#f0f4f8",
        "muted": "#9aa8bf",
        "border": "#263044",
        "ctrl_border": "#607089",
        "accent": "#fb5c7c",
        "primary": "#c81e3d",
        "primary_hover": "#e12d4d",
        "ok": "#34d399",
        "warn": "#fbbf24",
        "err": "#fb7185",
        "data": "#38bdf8",
        "cap_bgr": 0x0019120F,
        "border_rgb": 0x00443026,
    },
    "icebreaker": {
        "name": "Ghost Ice",
        "desc": "Deep obsidian dark with cold Signal Cyan accent",
        "is_dark": True,
        "bg": "#080c12",
        "sidebar": "#0d131d",
        "panel": "#121a28",
        "panel2": "#1a2538",
        "input": "#090d14",
        "text": "#f0f6fc",
        "muted": "#9aaac2",
        "border": "#243248",
        "ctrl_border": "#5f718d",
        "accent": "#38bdf8",
        "primary": "#0369a1",
        "primary_hover": "#0284c7",
        "ok": "#34d399",
        "warn": "#fbbf24",
        "err": "#fb7185",
        "data": "#38bdf8",
        "cap_bgr": 0x001D130D,
        "border_rgb": 0x00483224,
    },
    "amberdeck": {
        "name": "Kyoto Amber",
        "desc": "Warm carbon cyberdeck with industrial Amber accent",
        "is_dark": True,
        "bg": "#0c0b09",
        "sidebar": "#13110e",
        "panel": "#1a1713",
        "panel2": "#25211b",
        "input": "#0e0c0a",
        "text": "#f5f2eb",
        "muted": "#afa596",
        "border": "#332d25",
        "ctrl_border": "#756a5b",
        "accent": "#f59e0b",
        "primary": "#b45309",
        "primary_hover": "#d97706",
        "ok": "#4ade80",
        "warn": "#fbbf24",
        "err": "#fb7185",
        "data": "#fbbf24",
        "cap_bgr": 0x000E1113,
        "border_rgb": 0x00252D33,
    },
    "daylight": {
        "name": "Lab Paper (Light)",
        "desc": "Crisp high-contrast light mode with Panda Crimson accent",
        "is_dark": False,
        "bg": "#f1f5f9",
        "sidebar": "#e6ecf2",
        "panel": "#ffffff",
        "panel2": "#f4f7fa",
        "input": "#ffffff",
        "text": "#0f172a",
        "muted": "#475569",
        "border": "#cbd5e1",
        "ctrl_border": "#64748b",
        "accent": "#be123c",
        "primary": "#be123c",
        "primary_hover": "#9f1239",
        "ok": "#15803d",
        "warn": "#b45309",
        "err": "#be123c",
        "data": "#0369a1",
        "cap_bgr": 0x00F2ECE6,
        "border_rgb": 0x00E1D5CB,
    },
}

_LEGACY_THEME_MAP = {
    "blood": "cyberpunk",
    "matrix": "icebreaker",
    "nightcity": "amberdeck",
    "light": "daylight",
}


def resolve_theme_key(theme_key):
    if theme_key in THEMES:
        return theme_key
    return _LEGACY_THEME_MAP.get(theme_key, "cyberpunk")


def get_theme(theme_key="cyberpunk"):
    return THEMES[resolve_theme_key(theme_key)]


def apply_windows_dark_titlebar(window, theme_key="cyberpunk"):
    """Match native Windows 11 Title Bar appearance to the active Dark or Light theme."""
    if os.name != "nt":
        return
    try:
        hwnd = int(window.winId())
        dwmapi = ctypes.windll.dwmapi
        t = get_theme(theme_key)
        dark_val = ctypes.c_int(1 if t["is_dark"] else 0)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val))
        cap_bgr = ctypes.c_int(t["cap_bgr"])
        dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap_bgr), ctypes.sizeof(cap_bgr))
        border_bgr = ctypes.c_int(t["border_rgb"])
        dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_bgr), ctypes.sizeof(border_bgr))
    except Exception:
        pass


def set_status_state(label, state, text=None):
    """Apply semantic theme-aware state styling ('idle', 'busy', 'ok', 'warn', 'error') to a QLabel."""
    if text is not None:
        label.setText(str(text))
    label.setObjectName("StatusText")
    label.setProperty("state", state)
    label.style().unpolish(label)
    label.style().polish(label)


def apply_pointer_cursors(root_widget):
    """Ensure every interactive control displays a pointer hand cursor (R-39)."""
    for cls in (QPushButton, QCheckBox, QComboBox, QTabBar):
        for widget in root_widget.findChildren(cls):
            widget.setCursor(Qt.CursorShape.PointingHandCursor)


def build_qss(theme_key="cyberpunk"):
    t = get_theme(theme_key)
    is_dark = t["is_dark"]
    dn_icon = _asset_qss_url("arrow_down_dark.png" if is_dark else "arrow_down_light.png")
    up_icon = _asset_qss_url("arrow_up_dark.png" if is_dark else "arrow_up_light.png")
    chk_icon = _asset_qss_url("check_mark_white.png")
    dn_rule = f'image: url("{dn_icon}"); width: 11px; height: 11px;' if dn_icon else ""
    up_rule = f'image: url("{up_icon}"); width: 10px; height: 10px;' if up_icon else ""
    chk_rule = f'image: url("{chk_icon}");' if chk_icon else ""

    hover_bg = "#232c40" if is_dark else "#e9eff5"
    press_bg = "#141923" if is_dark else "#dce4ed"
    alt_row = "#10151f" if is_dark else "#f8fafc"
    disabled_bg = "#11151e" if is_dark else "#e2e8f0"
    active_nav_bg = t["panel2"] if is_dark else "#ffffff"

    return f"""
    QMainWindow {{
        background-color: {t['bg']};
    }}
    QWidget {{
        color: {t['text']};
        font-family: "Segoe UI", sans-serif;
        font-size: 13px;
    }}
    QWidget#RootWidget, QWidget#PageContainer, QStackedWidget {{
        background-color: {t['bg']};
    }}
    QLabel {{
        background-color: transparent;
        border: none;
        color: {t['text']};
    }}
    QFrame#Sidebar {{
        background-color: {t['sidebar']};
        border-right: 1px solid {t['border']};
    }}
    QFrame#TopBar {{
        background-color: {t['sidebar']};
        border-bottom: 1px solid {t['border']};
    }}
    QFrame#Card {{
        background-color: {t['panel']};
        border: 1px solid {t['border']};
        border-radius: 8px;
    }}
    QFrame#IdentityStrip {{
        background-color: {t['panel']};
        border: 1px solid {t['border']};
        border-radius: 8px;
    }}
    QFrame#KpiCard {{
        background-color: {t['panel']};
        border: 1px solid {t['border']};
        border-radius: 8px;
    }}
    QFrame#LogDrawer {{
        background-color: {t['sidebar']};
        border-top: 1px solid {t['border']};
    }}
    QFrame#RowDivider {{
        background-color: {t['border']};
        border: none;
        max-height: 1px;
        min-height: 1px;
    }}
    QLabel#PageTitle {{
        font-size: 20px;
        font-weight: 700;
        color: {t['text']};
    }}
    QLabel#BrandTitle {{
        font-size: 15px;
        font-weight: 800;
        color: {t['text']};
        letter-spacing: 0.4px;
    }}
    QLabel#BrandSub {{
        font-size: 11px;
        font-weight: 600;
        color: {t['muted']};
    }}
    QLabel#TopBreadcrumb {{
        font-size: 13.5px;
        font-weight: 700;
        color: {t['text']};
    }}
    QLabel#CardHeading {{
        font-size: 13px;
        font-weight: 700;
        color: {t['text']};
    }}
    QLabel#SectionLabel {{
        font-size: 11px;
        font-weight: 700;
        color: {t['muted']};
        padding: 12px 8px 3px 8px;
    }}
    QLabel#Muted {{
        color: {t['muted']};
        font-size: 12.5px;
    }}
    QLabel#IndexTag {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 11px;
        font-weight: 700;
        color: {t['accent']};
        background-color: {t['panel2']};
        border: 1px solid {t['border']};
        border-radius: 4px;
        padding: 2px 6px;
    }}
    QLabel#CompatTag {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 11px;
        font-weight: 600;
        color: {t['muted']};
        background-color: {t['panel2']};
        border: 1px solid {t['border']};
        border-radius: 4px;
        padding: 2px 8px;
    }}
    QLabel#PrivBadge {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 11px;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 4px;
        border: 1px solid {t['ok']};
        color: {t['ok']};
        background-color: transparent;
    }}
    QLabel#PrivBadge[priv="std"] {{
        border: 1px solid {t['warn']};
        color: {t['warn']};
    }}
    QLabel#Watermark {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        color: {t['muted']};
        font-size: 11px;
        font-weight: 600;
    }}
    QLabel#LogTitle {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 11px;
        font-weight: 700;
        color: {t['muted']};
    }}
    QLabel#KpiLabel {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 10.5px;
        font-weight: 700;
        color: {t['muted']};
        letter-spacing: 0.5px;
    }}
    QLabel#KpiValue {{
        font-size: 21px;
        font-weight: 800;
        color: {t['text']};
    }}
    QLabel#KpiValue[tone="accent"] {{ color: {t['accent']}; }}
    QLabel#KpiValue[tone="data"] {{ color: {t['data']}; }}
    QLabel#KpiValue[tone="ok"] {{ color: {t['ok']}; }}
    QLabel#KpiValue[tone="warn"] {{ color: {t['warn']}; }}
    QLabel#KpiValue[tone="err"] {{ color: {t['err']}; }}
    QLabel#StatusText {{
        font-size: 12.5px;
        font-weight: 600;
        color: {t['muted']};
    }}
    QLabel#StatusText[state="busy"] {{ color: {t['data']}; }}
    QLabel#StatusText[state="ok"] {{ color: {t['ok']}; }}
    QLabel#StatusText[state="warn"] {{ color: {t['warn']}; }}
    QLabel#StatusText[state="error"] {{ color: {t['err']}; }}
    QPushButton {{
        background-color: {t['panel2']};
        color: {t['text']};
        border: 1px solid {t['ctrl_border']};
        border-radius: 6px;
        padding: 7px 13px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {hover_bg};
        border-color: {t['accent']};
    }}
    QPushButton:pressed {{
        background-color: {press_bg};
    }}
    QPushButton:focus {{
        border: 2px solid {t['accent']};
    }}
    QPushButton:disabled {{
        color: {t['muted']};
        background-color: {disabled_bg};
        border-color: {t['border']};
    }}
    QPushButton#PrimaryBtn {{
        background-color: {t['primary']};
        border: 1px solid {t['primary']};
        color: #ffffff;
        font-weight: 700;
        padding: 8px 16px;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {t['primary_hover']};
        border-color: {t['primary_hover']};
    }}
    QPushButton#PrimaryBtn:focus {{
        border: 2px solid {t['text']};
    }}
    QPushButton#AccentBtn {{
        background-color: transparent;
        border: 1px solid {t['accent']};
        color: {t['accent']};
        font-weight: 600;
    }}
    QPushButton#AccentBtn:hover {{
        background-color: {hover_bg};
    }}
    QPushButton#CollapseBtn {{
        font-family: "Cascadia Mono", "Consolas", monospace;
        background-color: transparent;
        border: 1px solid {t['border']};
        border-radius: 6px;
        color: {t['muted']};
        padding: 4px 8px;
        font-weight: 700;
    }}
    QPushButton#CollapseBtn:hover {{
        border-color: {t['accent']};
        color: {t['text']};
        background-color: {hover_bg};
    }}
    QPushButton#QuickRow {{
        background-color: {t['panel2']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        text-align: left;
        padding: 10px 13px;
        color: {t['text']};
        font-weight: 500;
    }}
    QPushButton#QuickRow:hover {{
        border-color: {t['accent']};
        background-color: {hover_bg};
    }}
    QPushButton#NavBtn {{
        text-align: left;
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 6px;
        padding: 7px 10px;
        color: {t['muted']};
        font-weight: 500;
        font-size: 12.5px;
    }}
    QPushButton#NavBtn:hover {{
        background-color: {hover_bg};
        color: {t['text']};
    }}
    QPushButton#NavBtn:focus {{
        border: 1.5px solid {t['accent']};
    }}
    QPushButton#NavBtn[active="true"] {{
        background-color: {active_nav_bg};
        border: 1px solid {t['border']};
        border-left: 3px solid {t['primary']};
        color: {t['text']};
        font-weight: 700;
    }}
    QPushButton#TopUtilBtn {{
        background-color: transparent;
        border: 1px solid {t['ctrl_border']};
        color: {t['text']};
        font-weight: 600;
        padding: 5px 11px;
        border-radius: 6px;
    }}
    QPushButton#TopUtilBtn:hover {{
        border-color: {t['accent']};
        color: {t['accent']};
        background-color: {hover_bg};
    }}
    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
        background-color: {t['input']};
        color: {t['text']};
        border: 1px solid {t['ctrl_border']};
        border-radius: 6px;
        padding: 7px 10px;
        selection-background-color: {t['primary']};
        selection-color: #ffffff;
    }}
    QPlainTextEdit {{
        font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
        font-size: 12px;
    }}
    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        border: 2px solid {t['accent']};
    }}
    QComboBox {{
        padding: 7px 34px 7px 10px;
        min-height: 20px;
    }}
    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 28px;
        border-left: 1px solid {t['ctrl_border']};
        border-top-right-radius: 5px;
        border-bottom-right-radius: 5px;
        background-color: {t['panel2']};
    }}
    QComboBox::drop-down:hover {{
        background-color: {hover_bg};
    }}
    QComboBox::down-arrow {{
        {dn_rule}
    }}
    QComboBox QAbstractItemView {{
        background-color: {t['panel']};
        color: {t['text']};
        border: 1px solid {t['ctrl_border']};
        padding: 4px;
        outline: none;
        selection-background-color: {t['primary']};
        selection-color: #ffffff;
    }}
    QSpinBox, QDoubleSpinBox {{
        padding: 7px 30px 7px 10px;
        min-height: 20px;
    }}
    QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        width: 24px;
        background-color: {t['panel2']};
        border-left: 1px solid {t['ctrl_border']};
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-position: top right;
        border-top-right-radius: 5px;
        border-bottom: 1px solid {t['border']};
    }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-position: bottom right;
        border-bottom-right-radius: 5px;
    }}
    QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{
        background-color: {hover_bg};
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        {up_rule}
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        {dn_rule}
    }}
    QListWidget {{
        background-color: {t['input']};
        color: {t['text']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        padding: 4px;
        outline: none;
    }}
    QListWidget:focus {{
        border: 2px solid {t['accent']};
    }}
    QListWidget::item {{
        padding: 7px 9px;
        border-radius: 4px;
    }}
    QListWidget::item:hover {{
        background-color: {hover_bg};
    }}
    QListWidget::item:selected {{
        background-color: {t['primary']};
        color: #ffffff;
        font-weight: 600;
    }}
    QTabWidget::pane {{
        border: 1px solid {t['border']};
        border-radius: 8px;
        background-color: {t['panel']};
        padding: 12px;
    }}
    QTabBar::tab {{
        background-color: {t['panel2']};
        color: {t['muted']};
        padding: 8px 14px;
        margin-right: 4px;
        border: 1px solid {t['border']};
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        font-weight: 600;
    }}
    QTabBar::tab:hover {{
        color: {t['text']};
        background-color: {hover_bg};
    }}
    QTabBar::tab:selected {{
        background-color: {t['panel']};
        color: {t['text']};
        border-top: 2px solid {t['primary']};
    }}
    QTableWidget {{
        background-color: {t['input']};
        alternate-background-color: {alt_row};
        gridline-color: {t['border']};
        border: 1px solid {t['border']};
        border-radius: 6px;
        color: {t['text']};
    }}
    QTableWidget:focus {{
        border: 2px solid {t['accent']};
    }}
    QHeaderView::section {{
        background-color: {t['panel2']};
        color: {t['text']};
        padding: 8px 10px;
        border: none;
        border-bottom: 1px solid {t['ctrl_border']};
        font-weight: 700;
    }}
    QProgressBar {{
        background-color: {t['input']};
        border: 1px solid {t['ctrl_border']};
        border-radius: 6px;
        text-align: center;
        color: {t['text']};
        font-weight: 700;
        min-height: 18px;
    }}
    QProgressBar::chunk {{
        background-color: {t['primary']};
        border-radius: 5px;
    }}
    QCheckBox {{
        background-color: transparent;
        spacing: 9px;
        color: {t['text']};
        padding: 3px 4px;
    }}
    QCheckBox:focus {{
        color: {t['accent']};
    }}
    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 4px;
        border: 1.5px solid {t['ctrl_border']};
        background-color: {t['input']};
    }}
    QCheckBox::indicator:hover {{
        border-color: {t['accent']};
    }}
    QCheckBox::indicator:checked {{
        background-color: {t['primary']};
        border-color: {t['primary']};
        {chk_rule}
    }}
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px 0;
    }}
    QScrollBar::handle:vertical {{
        background: {t['ctrl_border']};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {t['accent']};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    """


class NeonCard(QFrame):
    """Single-layer structured panel container with optional heading."""

    def __init__(self, title=None, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(16, 14, 16, 14)
        self.main_layout.setSpacing(10)
        if title:
            lbl = QLabel(title)
            lbl.setObjectName("CardHeading")
            self.main_layout.addWidget(lbl)


class KpiCard(QFrame):
    """Compact metric readout tile (label, primary value, secondary note)."""

    def __init__(self, label_text, initial_val="-", accent_color=None, tone="default", parent=None):
        super().__init__(parent)
        self.setObjectName("KpiCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 11, 14, 11)
        lay.setSpacing(3)
        self.lbl_title = QLabel(label_text)
        self.lbl_title.setObjectName("KpiLabel")
        self.lbl_val = QLabel(initial_val)
        self.lbl_val.setObjectName("KpiValue")
        self.set_tone(tone)
        self.lbl_sub = QLabel("")
        self.lbl_sub.setObjectName("Muted")
        lay.addWidget(self.lbl_title)
        lay.addWidget(self.lbl_val)
        lay.addWidget(self.lbl_sub)

    def set_tone(self, tone):
        self.lbl_val.setProperty("tone", tone)
        self.lbl_val.style().unpolish(self.lbl_val)
        self.lbl_val.style().polish(self.lbl_val)

    def set_value(self, value_text, sub_text="", tone=None):
        self.lbl_val.setText(str(value_text))
        self.lbl_sub.setText(str(sub_text))
        if tone is not None:
            self.set_tone(tone)


class FileDropLineEdit(QLineEdit):
    """QLineEdit supporting drag-and-drop of files or folders."""

    def __init__(self, placeholder="", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path:
                self.setText(os.path.normpath(path))
                event.acceptProposedAction()
                return
        super().dropEvent(event)


class PathPickerRow(QWidget):
    """Drag-and-drop path input paired with File and/or Folder browse buttons."""

    def __init__(self, placeholder="Drop a file or folder here, or click Browse...", mode="both", file_filter="All Files (*.*)", parent=None):
        super().__init__(parent)
        self.mode = mode
        self.file_filter = file_filter
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        self.edit = FileDropLineEdit(placeholder)
        lay.addWidget(self.edit, 1)

        if mode in ("file", "both"):
            btn_f = QPushButton("Browse File")
            btn_f.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_f.clicked.connect(self._pick_file)
            lay.addWidget(btn_f)
        if mode in ("dir", "both"):
            btn_d = QPushButton("Browse Folder")
            btn_d.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_d.clicked.connect(self._pick_dir)
            lay.addWidget(btn_d)

    def _pick_file(self):
        p, _ = QFileDialog.getOpenFileName(self, "Select File", "", self.file_filter)
        if p:
            self.edit.setText(os.path.normpath(p))

    def _pick_dir(self):
        p = QFileDialog.getExistingDirectory(self, "Select Folder", "")
        if p:
            self.edit.setText(os.path.normpath(p))

    def text(self):
        return self.edit.text().strip().strip('"').strip("'")

    def setText(self, val):
        self.edit.setText(val)


class OutputBox(QPlainTextEdit):
    """Monospace read-only diagnostic output box."""

    def __init__(self, min_height=140, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMinimumHeight(min_height)
        font = QFont("Consolas", 10)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)

    def append_line(self, text):
        self.appendPlainText(str(text))


# ==============================================================================
# CRASH-SAFE QTHREADPOOL ASYNC ENGINE
# ==============================================================================
class _TaskSignals(QObject):
    finished = Signal(object)
    error = Signal(str)
    progress = Signal(object)
    done = Signal()


class _PoolTask(QRunnable):
    def __init__(self, fn, pass_progress=False, *args, **kwargs):
        super().__init__()
        self.setAutoDelete(True)
        self.fn = fn
        self.pass_progress = pass_progress
        self.args = args
        self.kwargs = kwargs
        self.signals = _TaskSignals()

    def _safe_emit(self, sig, *args):
        try:
            sig.emit(*args)
        except RuntimeError:
            pass

    def run(self):
        try:
            if self.pass_progress:
                res = self.fn(lambda payload: self._safe_emit(self.signals.progress, payload), *self.args, **self.kwargs)
            else:
                res = self.fn(*self.args, **self.kwargs)
            self._safe_emit(self.signals.finished, res)
        except Exception as exc:
            self._safe_emit(self.signals.error, f"{exc}\n{traceback.format_exc(limit=3)}")
        finally:
            self._safe_emit(self.signals.done)


_ACTIVE_SIGNALS = set()


def run_async(parent_widget, fn, on_ok=None, on_err=None, *args, on_progress=None, **kwargs):
    """Run fn safely inside Qt's global QThreadPool."""
    task = _PoolTask(fn, pass_progress=(on_progress is not None), *args, **kwargs)
    sig = task.signals
    _ACTIVE_SIGNALS.add(sig)

    if on_ok:
        sig.finished.connect(on_ok, Qt.ConnectionType.QueuedConnection)
    if on_err:
        sig.error.connect(on_err, Qt.ConnectionType.QueuedConnection)
    if on_progress:
        sig.progress.connect(on_progress, Qt.ConnectionType.QueuedConnection)

    def _release():
        _ACTIVE_SIGNALS.discard(sig)

    sig.done.connect(_release, Qt.ConnectionType.QueuedConnection)
    QThreadPool.globalInstance().start(task)
    return task


def pil_to_qpixmap(pil_img, max_size=None):
    """Convert a Pillow Image into a QPixmap."""
    rgba = pil_img.convert("RGBA")
    if max_size:
        rgba = rgba.copy()
        rgba.thumbnail((max_size, max_size))
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())


def make_page_header(title_text, subtitle_text):
    """Create consistent page title and subtitle header widget."""
    box = QWidget()
    box.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(3)
    t = QLabel(title_text)
    t.setObjectName("PageTitle")
    s = QLabel(subtitle_text)
    s.setObjectName("Muted")
    s.setWordWrap(True)
    lay.addWidget(t)
    lay.addWidget(s)
    return box
