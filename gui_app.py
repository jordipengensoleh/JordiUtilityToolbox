#!/usr/bin/env python3
"""
JORDI All-in-One Diagnostic & Utility Toolbox (Desktop GUI v3.0)
Creator: Jordi Si Kasep Soleh

Native Windows 11 PySide6 desktop suite housing all 23 tools,
collapsible navigation rail, WCAG AA dark/light themes, bilingual EN/ID switcher,
built-in User Guide, and crash-safe QThreadPool async engine.
"""

import ctypes
import os
import subprocess
import sys

# Ensure project root stays on sys.path (source & PyInstaller frozen modes)
if getattr(sys, "frozen", False):
    PROJECT_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)


class _SafeStream:
    """Fallback stream when sys.stdout/sys.stderr is None in --windowed .exe mode."""

    def write(self, _text):
        return 0

    def flush(self):
        return None

    def isatty(self):
        return False


if sys.stdout is None:
    sys.stdout = _SafeStream()
if sys.stderr is None:
    sys.stderr = _SafeStream()

# Prevent ANY background subprocess (ping, arp, powershell, netstat, ffmpeg, yt-dlp)
# from flashing visible CMD / PowerShell console windows over the GUI on Windows.
if os.name == "nt":
    _CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    _CREATE_NEW_CONSOLE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)
    _ORIG_POPEN_INIT = subprocess.Popen.__init__

    def _silent_popen_init(self, *args, **kwargs):
        flags = kwargs.get("creationflags", 0)
        if not (flags & _CREATE_NEW_CONSOLE):
            kwargs["creationflags"] = flags | _CREATE_NO_WINDOW
        return _ORIG_POPEN_INIT(self, *args, **kwargs)

    subprocess.Popen.__init__ = _silent_popen_init

# Set explicit Windows AppUserModelID so Taskbar / Start Menu / Search displays Cyber Panda icon
if os.name == "nt":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("JordiSiKasepSoleh.JordiToolbox.3.0")
    except Exception:
        pass

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from gui.i18n import load_gui_settings, save_gui_settings, tr
from gui.panel_guide import UserGuidePanel
from gui.panels_core import (
    DependenciesPanel,
    HomeDashboardPanel,
    ReportsPanel,
    ThemePanel,
    get_panda_pixmap,
)
from gui.panels_files import (
    BulkRenamerPanel,
    CyberSecretsPanel,
    FolderOrganizerPanel,
    PrivacyVaultPanel,
    StorageHunterPanel,
    WifiDropPanel,
)
from gui.panels_media import (
    CompressorPanel,
    CreatorExtrasPanel,
    DevToolboxPanel,
    DownloaderPanel,
    MediaStudioPanel,
    PdfProPanel,
    PriceTrackerPanel,
    QuickUtilsPanel,
)
from gui.panels_network import (
    NetworkReconPanel,
    SpeedTestPanel,
    StabilityPanel,
    SystemCleanerPanel,
    SystemMonitorPanel,
    WebScannerPanel,
)
from gui.panels_office import (
    DocPolisherPanel,
    InvoiceGenPanel,
    OfficeDataPanel,
    OfficeFocusPanel,
    PdfStampPanel,
)
from gui.theme import (
    OutputBox,
    apply_pointer_cursors,
    apply_windows_dark_titlebar,
    build_qss,
    get_theme,
    resolve_theme_key,
)
from tools.ui import OPERATOR_NAME, get_wib_timestamp, is_admin, is_frozen

_SHORT_CODES = {
    "home": "HM",
    "guide": "?",
    "1": "01",
    "2": "02",
    "3": "03",
    "4": "04",
    "5": "05",
    "6": "06",
    "7": "07",
    "8": "08",
    "9": "09",
    "10": "10",
    "11": "11",
    "12": "12",
    "13": "13",
    "14": "14",
    "15": "15",
    "16": "16",
    "17": "17",
    "18": "18",
    "19": "19",
    "20": "20",
    "21": "21",
    "22": "22",
    "23": "23",
    "24": "24",
    "25": "25",
    "r": "R",
    "t": "T",
    "d": "D",
}


class JordiMainWindow(QMainWindow):
    def __init__(self, initial_lang="en", initial_theme="cyberpunk"):
        super().__init__()
        self.lang = initial_lang
        self.current_theme = resolve_theme_key(initial_theme)
        self._last_dark_theme = self.current_theme if get_theme(self.current_theme)["is_dark"] else "cyberpunk"
        self.active_key = "home"
        self._sidebar_collapsed = False

        self.setWindowTitle(tr(self.lang, "app_title"))
        self.resize(1260, 800)
        self.setMinimumSize(940, 620)

        panda_pix = get_panda_pixmap(128)
        if not panda_pix.isNull():
            self.setWindowIcon(QIcon(panda_pix))

        self.nav_buttons = {}
        self.nav_entries = []      # (key, i18n_key, button, keywords)
        self.section_labels = []   # (label_widget, i18n_key)
        self.page_map = {}

        root = QWidget()
        root.setObjectName("RootWidget")
        self.setCentralWidget(root)
        main_h = QHBoxLayout(root)
        main_h.setContentsMargins(0, 0, 0, 0)
        main_h.setSpacing(0)

        # ======================================================================
        # LEFT NAVIGATION RAIL (Collapsible Cyber Panda Shell)
        # ======================================================================
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(264)
        sb_v = QVBoxLayout(self.sidebar)
        sb_v.setContentsMargins(10, 12, 10, 12)
        sb_v.setSpacing(8)

        # Brand Header + Collapse Toggle
        brand_h = QHBoxLayout()
        brand_h.setSpacing(8)
        self.brand_icon = QLabel()
        small_pix = get_panda_pixmap(40)
        if not small_pix.isNull():
            self.brand_icon.setPixmap(small_pix)
        self.brand_icon.setFixedSize(40, 40)

        self.brand_text_wrap = QWidget()
        self.brand_text_wrap.setStyleSheet("background: transparent;")
        brand_txt = QVBoxLayout(self.brand_text_wrap)
        brand_txt.setContentsMargins(0, 0, 0, 0)
        brand_txt.setSpacing(1)
        lbl_j = QLabel("JORDI TOOLBOX")
        lbl_j.setObjectName("BrandTitle")
        self.lbl_brand_sub = QLabel(tr(self.lang, "brand_sub"))
        self.lbl_brand_sub.setObjectName("BrandSub")
        brand_txt.addWidget(lbl_j)
        brand_txt.addWidget(self.lbl_brand_sub)

        self.btn_collapse = QPushButton("<<")
        self.btn_collapse.setObjectName("CollapseBtn")
        self.btn_collapse.setFixedSize(32, 30)
        self.btn_collapse.setAccessibleName("Collapse or expand navigation sidebar")
        self.btn_collapse.setToolTip("Collapse / Expand Sidebar")
        self.btn_collapse.clicked.connect(self._toggle_sidebar)

        brand_h.addWidget(self.brand_icon)
        brand_h.addWidget(self.brand_text_wrap, 1)
        brand_h.addWidget(self.btn_collapse)
        sb_v.addLayout(brand_h)

        # Sidebar Search Filter
        self.sb_search = QLineEdit()
        self.sb_search.setPlaceholderText(tr(self.lang, "search_placeholder"))
        self.sb_search.setAccessibleName("Filter tools")
        self.sb_search.setClearButtonEnabled(True)
        self.sb_search.textChanged.connect(self._filter_sidebar)
        sb_v.addWidget(self.sb_search)

        # Scrollable Nav Items
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        nav_container = QWidget()
        nav_container.setStyleSheet("background: transparent;")
        self.nav_lay = QVBoxLayout(nav_container)
        self.nav_lay.setContentsMargins(0, 2, 2, 8)
        self.nav_lay.setSpacing(2)

        self._add_nav_item("home", "nav_home", "home dashboard beranda")
        self._add_nav_item("guide", "nav_guide", "guide manual help panduan tutorial")

        self._add_section("sec_net")
        self._add_nav_item("1", "nav_1", "web status http url")
        self._add_nav_item("2", "nav_2", "ping stability jitter")
        self._add_nav_item("3", "nav_3", "speed speedtest mbps")
        self._add_nav_item("4", "nav_4", "monitor cpu ram disk temp suhu")
        self._add_nav_item("10", "nav_10", "lan wifi port netstat ssl dns whois")
        self._add_nav_item("11", "nav_11", "clean junk cache startup focus game")

        self._add_section("sec_files")
        self._add_nav_item("5", "nav_5", "organize folder sort rapikan")
        self._add_nav_item("6", "nav_6", "large duplicate sha256 besar")
        self._add_nav_item("12", "nav_12", "exif gps encrypt shred hash privasi")
        self._add_nav_item("13", "nav_13", "rename bulk regex undo")
        self._add_nav_item("16", "nav_16", "drop transfer share phone qr wifi")
        self._add_nav_item("18", "nav_18", "stego wifi password breach leak")

        self._add_section("sec_media")
        self._add_nav_item("7", "nav_7", "compress 200kb pdf jpg png office kompres")
        self._add_nav_item("8", "nav_8", "download youtube tiktok mp3")
        self._add_nav_item("9", "nav_9", "price tracker discount harga")
        self._add_nav_item("14", "nav_14", "convert webp pdf watermark trim gif")
        self._add_nav_item("15", "nav_15", "password qr png hotspot guest")
        self._add_nav_item("17", "nav_17", "pdf merge split lock unlock rotate")
        self._add_nav_item("19", "nav_19", "pasfoto bg background subtitle")
        self._add_nav_item("20", "nav_20", "dev base64 jwt json api webhook backup")

        self._add_section("sec_office")
        self._add_nav_item("21", "nav_21", "excel xlsx csv merge dedup clean semicolon kantor")
        self._add_nav_item("22", "nav_22", "pdf sign esign stamp stempel lunas approved tanda tangan")
        self._add_nav_item("23", "nav_23", "diff compare banding dokumen polish text word counter")
        self._add_nav_item("24", "nav_24", "invoice kwitansi tagihan receipt pdf terbilang ppn")
        self._add_nav_item("25", "nav_25", "pomodoro timer focus snippet template wa email kantor")

        self._add_section("sec_mgmt")
        self._add_nav_item("r", "nav_r", "report export html json txt laporan")
        self._add_nav_item("t", "nav_t", "theme color dark light tema tampilan")
        self._add_nav_item("d", "nav_d", "dep engines about info")

        self.nav_lay.addStretch(1)
        scroll.setWidget(nav_container)
        sb_v.addWidget(scroll, 1)

        self.footer_wm = QLabel(f"Creator: {OPERATOR_NAME}")
        self.footer_wm.setObjectName("Watermark")
        self.footer_wm.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer_wm.setWordWrap(True)
        sb_v.addWidget(self.footer_wm)

        main_h.addWidget(self.sidebar)

        # ======================================================================
        # RIGHT WORKSPACE: TOP BAR + STACKED PAGES + COLLAPSIBLE ACTIVITY LOG
        # ======================================================================
        right_v = QVBoxLayout()
        right_v.setContentsMargins(0, 0, 0, 0)
        right_v.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(52)
        tb_h = QHBoxLayout(topbar)
        tb_h.setContentsMargins(18, 6, 16, 6)
        tb_h.setSpacing(8)

        self.top_breadcrumb = QLabel(tr(self.lang, "nav_home"))
        self.top_breadcrumb.setObjectName("TopBreadcrumb")

        self.priv_badge = QLabel(tr(self.lang, "admin_badge" if is_admin() else "std_badge"))
        self.priv_badge.setObjectName("PrivBadge")
        self.priv_badge.setProperty("priv", "admin" if is_admin() else "std")

        self.btn_admin = QPushButton(tr(self.lang, "btn_admin"))
        self.btn_admin.setObjectName("TopUtilBtn")
        self.btn_admin.setVisible(os.name == "nt" and not is_admin())
        self.btn_admin.clicked.connect(self._relaunch_as_admin)

        self.btn_mode = QPushButton()
        self.btn_mode.setObjectName("TopUtilBtn")
        self.btn_mode.setToolTip("Toggle Dark / Light appearance")
        self.btn_mode.clicked.connect(self.toggle_dark_light)

        self.btn_guide = QPushButton(tr(self.lang, "btn_guide"))
        self.btn_guide.setObjectName("TopUtilBtn")
        self.btn_guide.clicked.connect(lambda: self.navigate("guide"))

        self.btn_lang = QPushButton("EN / ID" if self.lang == "en" else "ID / EN")
        self.btn_lang.setObjectName("TopUtilBtn")
        self.btn_lang.setToolTip("Switch Language: English / Bahasa Indonesia")
        self.btn_lang.clicked.connect(self.toggle_language)

        self.btn_log_toggle = QPushButton(tr(self.lang, "btn_log"))
        self.btn_log_toggle.setObjectName("AccentBtn")
        self.btn_log_toggle.clicked.connect(self._toggle_log_drawer)

        tb_h.addWidget(self.top_breadcrumb, 1)
        tb_h.addWidget(self.priv_badge)
        tb_h.addWidget(self.btn_admin)
        tb_h.addWidget(self.btn_mode)
        tb_h.addWidget(self.btn_guide)
        tb_h.addWidget(self.btn_lang)
        tb_h.addWidget(self.btn_log_toggle)
        right_v.addWidget(topbar)

        # Stacked Widget
        self.stack = QStackedWidget()
        self._init_pages()
        right_v.addWidget(self.stack, 1)

        # Collapsible Activity Log Drawer (closed by default to maximize workspace; toggle via Activity Log button)
        self.log_drawer = QFrame()
        self.log_drawer.setObjectName("LogDrawer")
        self.log_drawer.setFixedHeight(124)
        self.log_drawer.setVisible(False)
        ld_v = QVBoxLayout(self.log_drawer)
        ld_v.setContentsMargins(16, 6, 16, 8)
        ld_v.setSpacing(4)
        self.log_hdr = QLabel(tr(self.lang, "log_title"))
        self.log_hdr.setObjectName("LogTitle")
        self.log_box = OutputBox(70)
        ld_v.addWidget(self.log_hdr)
        ld_v.addWidget(self.log_box, 1)
        right_v.addWidget(self.log_drawer)

        main_h.addLayout(right_v, 1)

        # Keyboard shortcuts (R-32)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self._focus_search)
        QShortcut(QKeySequence("Escape"), self, activated=self._handle_escape)

        self._update_mode_button()
        apply_pointer_cursors(self)
        self.navigate("home")
        self.log(f"JORDI Toolbox v3.0 ready ({get_wib_timestamp()}) | Creator: {OPERATOR_NAME}")

        # Apply native Windows 11 title bar matching active theme once HWND exists
        QTimer.singleShot(40, lambda: apply_windows_dark_titlebar(self, self.current_theme))

    def _focus_search(self):
        if self._sidebar_collapsed:
            self._toggle_sidebar()
        self.sb_search.setFocus()
        self.sb_search.selectAll()

    def _handle_escape(self):
        if self.sb_search.hasFocus() and self.sb_search.text():
            self.sb_search.clear()
        elif self.log_drawer.isVisible():
            self.log_drawer.setVisible(False)

    def _toggle_sidebar(self):
        self._sidebar_collapsed = not self._sidebar_collapsed
        self.sidebar.setFixedWidth(68 if self._sidebar_collapsed else 264)
        self.brand_icon.setVisible(not self._sidebar_collapsed)
        self.brand_text_wrap.setVisible(not self._sidebar_collapsed)
        self.sb_search.setVisible(not self._sidebar_collapsed)
        self.footer_wm.setVisible(not self._sidebar_collapsed)
        self.btn_collapse.setText(">>" if self._sidebar_collapsed else "<<")
        for lbl, _ in self.section_labels:
            lbl.setVisible(not self._sidebar_collapsed)
        for key, i18n_key, btn, _ in self.nav_entries:
            full_label = tr(self.lang, i18n_key)
            if self._sidebar_collapsed:
                btn.setText(_SHORT_CODES.get(key, key.upper()))
                btn.setToolTip(full_label.replace("&&", "&"))
            else:
                btn.setText(full_label)
                btn.setToolTip("")

    def _add_section(self, i18n_key):
        lbl = QLabel(tr(self.lang, i18n_key))
        lbl.setObjectName("SectionLabel")
        self.nav_lay.addWidget(lbl)
        self.section_labels.append((lbl, i18n_key))

    def _add_nav_item(self, key, i18n_key, keywords):
        btn = QPushButton(tr(self.lang, i18n_key))
        btn.setObjectName("NavBtn")
        btn.setProperty("active", "false")
        btn.setAccessibleName(tr(self.lang, i18n_key).replace("&&", "&"))
        btn.clicked.connect(lambda _, k=key: self.navigate(k))
        self.nav_lay.addWidget(btn)
        self.nav_buttons[key] = btn
        self.nav_entries.append((key, i18n_key, btn, keywords.lower()))

    def _filter_sidebar(self, text):
        q = text.strip().lower()
        for key, i18n_key, btn, kws in self.nav_entries:
            full_txt = tr(self.lang, i18n_key).lower()
            show = (not q) or (q in full_txt) or (q in kws)
            btn.setVisible(show)

    def _init_pages(self):
        self.home_panel = HomeDashboardPanel(self.navigate, lang=self.lang)
        self.guide_panel = UserGuidePanel(self.navigate, lang=self.lang)
        self.speed_panel = SpeedTestPanel(self.log, lang=self.lang)
        self.theme_panel = ThemePanel(self.apply_theme, current_theme=self.current_theme, lang=self.lang)

        pages = {
            "home": self.home_panel,
            "guide": self.guide_panel,
            "1": WebScannerPanel(self.log),
            "2": StabilityPanel(self.log),
            "3": self.speed_panel,
            "4": SystemMonitorPanel(self.log),
            "10": NetworkReconPanel(self.log),
            "11": SystemCleanerPanel(self.log),
            "5": FolderOrganizerPanel(self.log),
            "6": StorageHunterPanel(self.log),
            "12": PrivacyVaultPanel(self.log),
            "13": BulkRenamerPanel(self.log),
            "16": WifiDropPanel(self.log),
            "18": CyberSecretsPanel(self.log),
            "7": CompressorPanel(self.log),
            "8": DownloaderPanel(self.log),
            "9": PriceTrackerPanel(self.log),
            "14": MediaStudioPanel(self.log),
            "15": QuickUtilsPanel(self.log),
            "17": PdfProPanel(self.log),
            "19": CreatorExtrasPanel(self.log),
            "20": DevToolboxPanel(self.log),
            "21": OfficeDataPanel(self.log),
            "22": PdfStampPanel(self.log),
            "23": DocPolisherPanel(self.log),
            "24": InvoiceGenPanel(self.log),
            "25": OfficeFocusPanel(self.log),
            "r": ReportsPanel(self.log),
            "t": self.theme_panel,
            "d": DependenciesPanel(),
        }
        for key, widget in pages.items():
            sa = QScrollArea()
            sa.setWidgetResizable(True)
            sa.setFrameShape(QFrame.Shape.NoFrame)
            widget.setObjectName("PageContainer")
            sa.setWidget(widget)
            self.page_map[key] = sa
            self.stack.addWidget(sa)

    def navigate(self, key):
        widget = self.page_map.get(key)
        if not widget:
            return
        self.active_key = key
        self.stack.setCurrentWidget(widget)
        for k, i18n_key, btn, _ in self.nav_entries:
            is_act = (k == key)
            btn.setProperty("active", "true" if is_act else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            if is_act:
                self.top_breadcrumb.setText(tr(self.lang, i18n_key).replace("&&", "&"))

    def _update_mode_button(self):
        is_dark = get_theme(self.current_theme)["is_dark"]
        self.btn_mode.setText(tr(self.lang, "btn_light" if is_dark else "btn_dark"))

    def toggle_dark_light(self):
        if get_theme(self.current_theme)["is_dark"]:
            self._last_dark_theme = self.current_theme
            new_theme = "daylight"
        else:
            new_theme = self._last_dark_theme or "cyberpunk"
        save_gui_settings(theme=new_theme)
        self.apply_theme(new_theme)

    def toggle_language(self):
        new_lang = "id" if self.lang == "en" else "en"
        save_gui_settings(lang=new_lang)
        self.apply_language(new_lang)

    def apply_language(self, lang):
        self.lang = lang
        self.setWindowTitle(tr(lang, "app_title"))
        self.lbl_brand_sub.setText(tr(lang, "brand_sub"))
        self.sb_search.setPlaceholderText(tr(lang, "search_placeholder"))
        self.priv_badge.setText(tr(lang, "admin_badge" if is_admin() else "std_badge"))
        self.btn_admin.setText(tr(lang, "btn_admin"))
        self.btn_guide.setText(tr(lang, "btn_guide"))
        self.btn_log_toggle.setText(tr(lang, "btn_log"))
        self.log_hdr.setText(tr(lang, "log_title"))
        self.btn_lang.setText("EN / ID" if lang == "en" else "ID / EN")
        self._update_mode_button()

        for lbl, key in self.section_labels:
            lbl.setText(tr(lang, key))
        for key, i18n_key, btn, _ in self.nav_entries:
            full_label = tr(lang, i18n_key)
            btn.setText(_SHORT_CODES.get(key, key.upper()) if self._sidebar_collapsed else full_label)
            if self._sidebar_collapsed:
                btn.setToolTip(full_label.replace("&&", "&"))
            if key == self.active_key:
                self.top_breadcrumb.setText(full_label.replace("&&", "&"))

        self.home_panel.apply_language(lang)
        self.guide_panel.apply_language(lang)
        self.speed_panel.apply_language(lang)
        self.theme_panel.apply_language(lang)
        self.log(f"[Language] Switched interface to {'Bahasa Indonesia' if lang == 'id' else 'English'}.")

    def log(self, msg):
        self.log_box.append_line(msg)

    def _toggle_log_drawer(self):
        self.log_drawer.setVisible(not self.log_drawer.isVisible())

    def apply_theme(self, theme_key):
        resolved = resolve_theme_key(theme_key)
        self.current_theme = resolved
        if get_theme(resolved)["is_dark"]:
            self._last_dark_theme = resolved
        QApplication.instance().setStyleSheet(build_qss(resolved))
        apply_windows_dark_titlebar(self, resolved)
        self._update_mode_button()
        self.theme_panel.set_active_theme(resolved)
        self.log(f"[Theme] Applied '{get_theme(resolved)['name']}'.")

    def _relaunch_as_admin(self):
        if os.name != "nt":
            return
        if is_frozen():
            params = ""
            exe = sys.executable
            wd = os.path.dirname(exe)
        else:
            exe = sys.executable
            script = os.path.abspath(__file__)
            wd = os.path.dirname(script)
            params = subprocess.list2cmdline([script])
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, wd, 1)
        if ret > 32:
            QApplication.quit()


def main():
    settings = load_gui_settings()
    theme_key = resolve_theme_key(settings["theme"])
    app = QApplication(sys.argv)
    app.setApplicationName("JORDI All-in-One Toolbox")
    app.setOrganizationName(OPERATOR_NAME)
    app.setStyleSheet(build_qss(theme_key))

    win = JordiMainWindow(initial_lang=settings["lang"], initial_theme=theme_key)
    win.show()

    if "--smoke-test" in sys.argv:
        def _exercise_and_quit():
            win.navigate("3")
            win.navigate("4")
            win.navigate("t")
            win.toggle_dark_light()
            win.toggle_dark_light()
            win.navigate("guide")
            win.toggle_language()
            win.toggle_language()
            win._toggle_sidebar()
            win._toggle_sidebar()
            win.navigate("home")
            QTimer.singleShot(250, app.quit)

        QTimer.singleShot(350, _exercise_and_quit)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
