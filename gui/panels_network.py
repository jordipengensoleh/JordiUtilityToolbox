"""
PySide6 GUI Panels for Network & System Diagnostics:
[1] Web Scanner, [2] Multi-Ping Stability, [3] Speed Test,
[4] System Monitor, [10] Network Recon, [11] System Cleaner / Startup / Focus Mode
Created By: Jordi Si Kasep Soleh
"""

import contextlib
import io
import os
import re
import socket
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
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

from gui.i18n import tr
from gui.theme import KpiCard, NeonCard, OutputBox, make_page_header, run_async, set_status_state
from tools import network_recon, speed_test, stability_tester, system_cleaner, system_monitor, web_scanner
from tools.ui import OPERATOR_NAME, format_bytes

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text):
    return ANSI_RE.sub("", text).replace("\r", "\n")


def _capture_call(fn, *args, **kwargs):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = fn(*args, **kwargs)
    return res, _strip_ansi(buf.getvalue())


# ==============================================================================
# [1] WEBSITE STATUS & ERROR DIAGNOSTIC
# ==============================================================================
class WebScannerPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[1] Website Status & Error Diagnostic", "Check DNS resolution, HTTP status code, server latency, and SSL health."))

        card = NeonCard("Target Website")
        row = QHBoxLayout()
        self.url_in = QLineEdit()
        self.url_in.setPlaceholderText("e.g. google.com or https://github.com")
        self.btn_scan = QPushButton("Scan Website")
        self.btn_scan.setObjectName("PrimaryBtn")
        self.btn_scan.clicked.connect(self._run_scan)
        self.url_in.returnPressed.connect(self._run_scan)
        row.addWidget(self.url_in, 1)
        row.addWidget(self.btn_scan)
        card.main_layout.addLayout(row)

        self.busy_bar = QProgressBar()
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setMaximumHeight(10)
        self.busy_bar.setTextVisible(False)
        self.busy_bar.setVisible(False)
        card.main_layout.addWidget(self.busy_bar)
        lay.addWidget(card)

        # 4 KPI Cards for clean scan summary
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_status = KpiCard("HTTP STATUS", "-", tone="ok")
        self.kpi_ip = KpiCard("SERVER IP", "-", tone="data")
        self.kpi_lat = KpiCard("LATENCY", "- ms", tone="warn")
        self.kpi_srv = KpiCard("WEB SERVER", "-", tone="default")
        for k in (self.kpi_status, self.kpi_ip, self.kpi_lat, self.kpi_srv):
            kpi_row.addWidget(k, 1)
        lay.addLayout(kpi_row)

        self.out = OutputBox(220)
        lay.addWidget(self.out, 1)

    def _run_scan(self):
        target = self.url_in.text().strip()
        if not target:
            return
        self.btn_scan.setEnabled(False)
        self.busy_bar.setVisible(True)
        self.kpi_status.set_value("SCANNING...", "Probing target", tone="data")
        self.out.setPlainText(f"[*] Resolving DNS & probing {target}...\n")
        self.log_fn(f"[Web Scanner] Probing {target}...")

        def _done(res):
            self.busy_bar.setVisible(False)
            self.btn_scan.setEnabled(True)
            self.kpi_status.set_value(
                res["status_short"],
                "Target reachable" if res["ok"] else "Issue detected",
                tone="ok" if res["ok"] else "err",
            )
            self.kpi_ip.set_value(res["ip"], res["hostname"])
            lat_main = f"{res['latency_ms']:.1f} ms" if res["latency_ms"] is not None else res["latency_str"]
            self.kpi_lat.set_value(lat_main, res["latency_str"] if res["latency_ms"] is not None else "No reply")
            self.kpi_srv.set_value((res["server"] or "-")[:18], "HTTP Server header")

            lines = [
                f"{'=' * 66}",
                f"  SCAN RESULT :: {'TARGET ONLINE / UP' if res['ok'] else res['status_short']}",
                f"{'=' * 66}",
                f"  Target URL  : {res['url']}",
            ]
            if res["final_url"] and res["final_url"] != "-" and res["final_url"].rstrip("/") != res["url"].rstrip("/"):
                lines.append(f"  Final URL   : {res['final_url']}")
            lines.extend([
                f"  Status      : {res['status_full']}",
                f"  Server IP   : {res['ip']}",
                f"  Latency     : {res['latency_str']}",
                f"  Web Server  : {res['server']}",
                f"  Description : {res['description']}",
            ])
            if res.get("detail"):
                lines.append(f"  Detail      : {res['detail']}")
            lines.extend([
                f"  Checked At  : {res['checked_at']}",
                f"{'-' * 66}",
                f"  Scanned by {OPERATOR_NAME}",
                f"{'=' * 66}",
            ])
            self.out.setPlainText("\n".join(lines))
            self.log_fn(f"[Web Scanner] Finished {target} -> {res['status_short']}.")

        def _err(err):
            self.busy_bar.setVisible(False)
            self.btn_scan.setEnabled(True)
            self.kpi_status.set_value("ERROR", "Probe failed")
            self.out.setPlainText(f"Error: {err}")

        run_async(self, lambda: web_scanner.scan_website_structured(target), _done, _err)


# ==============================================================================
# [2] WEBSITE STABILITY & MULTI-PING ANALYZER
# ==============================================================================
class StabilityPanel(QWidget):
    PROBE_PRESETS = [
        ("5 probes (Quick)", 5),
        ("8 probes (Standard)", 8),
        ("12 probes (Detailed)", 12),
        ("20 probes (Deep)", 20),
        ("Custom...", None),
    ]

    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[2] Website Stability & Multi-Ping Analyzer", "Multi-layer DNS + ICMP + TCP + HTTP TTFB probe with jitter & 0-100 stability score."))

        card = NeonCard("Target & Probe Count")
        row = QHBoxLayout()
        row.setSpacing(8)
        self.target_in = QLineEdit()
        self.target_in.setPlaceholderText("e.g. cloudflare.com or https://google.com")
        self.target_in.returnPressed.connect(self._start)

        self.preset_cb = QComboBox()
        self.preset_cb.setMinimumWidth(175)
        for label, val in self.PROBE_PRESETS:
            self.preset_cb.addItem(label, val)
        self.preset_cb.setCurrentIndex(1)  # Default: 8 probes (Standard)
        self.preset_cb.currentIndexChanged.connect(self._on_preset_changed)

        self.custom_spin = QSpinBox()
        self.custom_spin.setRange(3, 50)
        self.custom_spin.setValue(10)
        self.custom_spin.setSuffix(" probes")
        self.custom_spin.setMinimumWidth(120)
        self.custom_spin.setVisible(False)

        self.btn_run = QPushButton("Run Stability Test")
        self.btn_run.setObjectName("PrimaryBtn")
        self.btn_run.clicked.connect(self._start)

        row.addWidget(self.target_in, 1)
        row.addWidget(self.preset_cb)
        row.addWidget(self.custom_spin)
        row.addWidget(self.btn_run)
        card.main_layout.addLayout(row)

        self.busy_bar = QProgressBar()
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setMaximumHeight(10)
        self.busy_bar.setTextVisible(False)
        self.busy_bar.setVisible(False)
        card.main_layout.addWidget(self.busy_bar)
        lay.addWidget(card)

        # 4 KPI Cards for Stability Summary
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_score = KpiCard("STABILITY SCORE", "- /100", tone="ok")
        self.kpi_avail = KpiCard("AVAILABILITY", "- %", tone="data")
        self.kpi_avg = KpiCard("AVG HTTP", "- ms", tone="warn")
        self.kpi_jit = KpiCard("JITTER", "- ms", tone="default")
        for k in (self.kpi_score, self.kpi_avail, self.kpi_avg, self.kpi_jit):
            kpi_row.addWidget(k, 1)
        lay.addLayout(kpi_row)

        self.out = OutputBox(240)
        lay.addWidget(self.out, 1)

    def _on_preset_changed(self, idx):
        is_custom = self.preset_cb.itemData(idx) is None
        self.custom_spin.setVisible(is_custom)
        if is_custom:
            self.custom_spin.setFocus()

    def _selected_probe_count(self):
        val = self.preset_cb.currentData()
        return int(val) if val is not None else int(self.custom_spin.value())

    def _start(self):
        target = self.target_in.text().strip()
        if not target:
            return
        cnt = self._selected_probe_count()
        self.btn_run.setEnabled(False)
        self.busy_bar.setVisible(True)
        self.kpi_score.set_value("TESTING...", f"{cnt} samples", tone="data")
        self.out.setPlainText(f"[*] Running {cnt} multi-layer probes (DNS + ICMP + TCP + HTTP) on {target}...\n")
        self.log_fn(f"[Stability] Probing {target} ({cnt} samples)...")

        def _done(res):
            data, text = res
            self.busy_bar.setVisible(False)
            self.btn_run.setEnabled(True)
            if isinstance(data, dict) and data.get("ok") and data.get("stats"):
                st = data["stats"]
                sc = st["score"]
                tone = "ok" if sc >= 85 else ("warn" if sc >= 60 else "err")
                self.kpi_score.set_value(f"{sc}/100", f"Grade {st['grade']} | {st['verdict']}", tone=tone)
                self.kpi_avail.set_value(f"{st['uptime_pct']:.1f}%", f"{st['ok_count']}/{st['total']} OK | Loss {st['loss_pct']:.1f}%")
                avg_s = f"{st['avg_ms']:.0f} ms" if st["ok_count"] > 0 else "FAIL"
                p95_s = f"P95: {st['p95_ms']:.0f} ms" if st["ok_count"] > 0 else "No HTTP reply"
                self.kpi_avg.set_value(avg_s, p95_s)
                self.kpi_jit.set_value(f"{st['jitter_ms']:.1f} ms", f"Spikes: {st['spikes']}")
            else:
                self.kpi_score.set_value("FAILED", (data or {}).get("error", "Target unreachable")[:28], tone="err")
            self.out.setPlainText(text.strip())
            self.log_fn(f"[Stability] Completed {target}.")

        def _err(err):
            self.busy_bar.setVisible(False)
            self.btn_run.setEnabled(True)
            self.kpi_score.set_value("ERROR", "Test aborted", tone="err")
            self.out.setPlainText(f"Error: {err}")

        run_async(self, lambda: _capture_call(stability_tester.run_stability_test, target, cnt, 0.35), _done, _err)


# ==============================================================================
# [3] INTERNET SPEED TEST
# ==============================================================================
class SpeedTestPanel(QWidget):
    def __init__(self, log_fn, lang="en", parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self.lang = lang
        self._running = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(14)

        self.hdr_box = make_page_header(tr(lang, "sp_title"), tr(lang, "sp_sub"))
        self.hdr_title = self.hdr_box.layout().itemAt(0).widget()
        self.hdr_sub = self.hdr_box.layout().itemAt(1).widget()
        lay.addWidget(self.hdr_box)

        top = NeonCard()
        h = QHBoxLayout()
        self.btn_start = QPushButton(tr(lang, "sp_start"))
        self.btn_start.setObjectName("PrimaryBtn")
        self.btn_start.clicked.connect(self._start)
        self.status_lbl = QLabel(tr(lang, "sp_ready"))
        self.status_lbl.setObjectName("Muted")
        self.status_lbl.setWordWrap(True)
        h.addWidget(self.btn_start)
        h.addWidget(self.status_lbl, 1)
        top.main_layout.addLayout(h)

        self.prog = QProgressBar()
        self.prog.setRange(0, 100)
        self.prog.setValue(0)
        top.main_layout.addWidget(self.prog)
        lay.addWidget(top)

        # 4 Speed Test KPI Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_ping = KpiCard(tr(lang, "sp_ping"), "- ms", tone="data")
        self.kpi_jitter = KpiCard(tr(lang, "sp_jitter"), "- ms", tone="default")
        self.kpi_down = KpiCard(tr(lang, "sp_down"), "- Mbps", tone="ok")
        self.kpi_up = KpiCard(tr(lang, "sp_up"), "- Mbps", tone="accent")
        for k in (self.kpi_ping, self.kpi_jitter, self.kpi_down, self.kpi_up):
            kpi_row.addWidget(k, 1)
        lay.addLayout(kpi_row)

        self.meta_card = NeonCard(tr(lang, "sp_net_card"))
        self.meta_title_lbl = self.meta_card.main_layout.itemAt(0).widget()
        self.out = OutputBox(170)
        self.meta_card.main_layout.addWidget(self.out, 1)
        lay.addWidget(self.meta_card, 1)

    def apply_language(self, lang):
        self.lang = lang
        self.hdr_title.setText(tr(lang, "sp_title"))
        self.hdr_sub.setText(tr(lang, "sp_sub"))
        self.btn_start.setText(tr(lang, "sp_running") if self._running else tr(lang, "sp_start"))
        if not self._running and self.prog.value() == 0:
            self.status_lbl.setText(tr(lang, "sp_ready"))
        self.kpi_ping.lbl_title.setText(tr(lang, "sp_ping"))
        self.kpi_jitter.lbl_title.setText(tr(lang, "sp_jitter"))
        self.kpi_down.lbl_title.setText(tr(lang, "sp_down"))
        self.kpi_up.lbl_title.setText(tr(lang, "sp_up"))
        self.meta_title_lbl.setText(tr(lang, "sp_net_card"))

    def _on_progress(self, payload):
        _, pct, msg = payload
        self.prog.setValue(pct)
        self.status_lbl.setText(msg)

    def _start(self):
        if self._running:
            return
        self._running = True
        self.btn_start.setEnabled(False)
        self.btn_start.setText(tr(self.lang, "sp_running"))
        self.prog.setValue(5)
        self.status_lbl.setText("Initializing Cloudflare Edge node...")
        self.out.setPlainText("Running crash-safe native speed diagnostic...\n")
        self.log_fn("[Speed Test] Started...")

        def _work(emit_progress):
            return speed_test.measure_speed_structured(progress_cb=emit_progress)

        def _done(res):
            self._running = False
            self.btn_start.setEnabled(True)
            self.btn_start.setText(tr(self.lang, "sp_start"))
            self.prog.setValue(100)
            self.status_lbl.setText(tr(self.lang, "sp_done"))
            self.kpi_ping.set_value(f"{res['avg_ping']:.1f} ms", f"Min: {res['min_ping']:.1f} ms")
            self.kpi_jitter.set_value(f"{res['jitter']:.2f} ms", "Latency variance")
            self.kpi_down.set_value(f"{res['dl_mbps']:.2f} Mbps", "Cloudflare Edge")
            ul_v = f"{res['ul_mbps']:.2f} Mbps" if res["ul_mbps"] is not None else "N/A"
            self.kpi_up.set_value(ul_v, res["ul_display"])

            self.out.setPlainText(
                f"Public IP   : {res['ip']}\n"
                f"ISP / Org   : {res['isp']}\n"
                f"Location    : {res['location']}\n"
                f"Test Server : {res['server']}\n"
                f"Rating      : {res['grade']}\n"
                f"Tested At   : {res['timestamp']}"
            )
            self.log_fn(
                f"[Speed Test] Done: Ping {res['avg_ping']:.1f}ms | "
                f"DL {res['dl_mbps']:.2f} Mbps | UL {res['ul_display']}"
            )

        def _err(err):
            self._running = False
            self.btn_start.setEnabled(True)
            self.btn_start.setText(tr(self.lang, "sp_start"))
            self.prog.setValue(0)
            self.status_lbl.setText("Speed test failed. Check your internet connection and try again.")
            self.out.setPlainText(f"Error:\n{err}")
            self.log_fn("[Speed Test] Failed.")

        run_async(self, _work, _done, _err, on_progress=self._on_progress)


# ==============================================================================
# [4] LIVE SYSTEM MONITOR
# ==============================================================================
class SystemMonitorPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self._in_flight = False
        self._cached_temp = "Checking..."
        self._temp_last_ts = 0.0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(make_page_header("[4] System Monitor (CPU / RAM / Disk / Temperature)", "Live hardware telemetry dashboard with silent background auto-refresh."))

        ctrl = NeonCard()
        ch = QHBoxLayout()
        ch.setSpacing(14)
        self.chk_live = QCheckBox("Live Auto-Refresh (2s)")
        self.chk_live.setChecked(True)
        self.chk_live.toggled.connect(self._toggle_timer)
        btn_snap = QPushButton("Refresh Snapshot")
        btn_snap.setObjectName("AccentBtn")
        btn_snap.clicked.connect(lambda: self._refresh(force_temp=True))
        self.update_lbl = QLabel("Telemetry active")
        self.update_lbl.setObjectName("Muted")
        ch.addWidget(self.chk_live)
        ch.addWidget(btn_snap)
        ch.addStretch(1)
        ch.addWidget(self.update_lbl)
        ctrl.main_layout.addLayout(ch)
        lay.addWidget(ctrl)

        # 3 Side-by-Side Live Telemetry KPI Cards (CPU, RAM, Temperature)
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_cpu = KpiCard("CPU USAGE", "- %", tone="data")
        self.kpi_ram = KpiCard("RAM USAGE", "- %", tone="accent")
        self.kpi_temp = KpiCard("CPU TEMPERATURE", "- °C", tone="ok")
        for k in (self.kpi_cpu, self.kpi_ram, self.kpi_temp):
            kpi_row.addWidget(k, 1)
        lay.addLayout(kpi_row)

        gauges = NeonCard("Hardware Utilization & Thermal Gauge")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.cpu_bar = QProgressBar()
        self.cpu_detail = QLabel("Monitoring...")
        self.cpu_detail.setObjectName("Muted")

        self.ram_bar = QProgressBar()
        self.ram_detail = QLabel("-")
        self.ram_detail.setObjectName("Muted")

        self.temp_bar = QProgressBar()
        self.temp_bar.setRange(0, 100)
        self.temp_bar.setFormat("Checking...")
        self.temp_detail = QLabel("Thermal sensor")
        self.temp_detail.setObjectName("Muted")

        grid.addWidget(QLabel("CPU Usage :"), 0, 0)
        grid.addWidget(self.cpu_bar, 0, 1)
        grid.addWidget(self.cpu_detail, 0, 2)

        grid.addWidget(QLabel("RAM Usage :"), 1, 0)
        grid.addWidget(self.ram_bar, 1, 1)
        grid.addWidget(self.ram_detail, 1, 2)

        grid.addWidget(QLabel("CPU Temp  :"), 2, 0)
        grid.addWidget(self.temp_bar, 2, 1)
        grid.addWidget(self.temp_detail, 2, 2)
        grid.setColumnStretch(1, 1)
        gauges.main_layout.addLayout(grid)
        lay.addWidget(gauges)

        self.disk_table = QTableWidget(0, 4)
        self.disk_table.setHorizontalHeaderLabels(["Drive / Mount", "Used", "Total", "Usage %"])
        self.disk_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.disk_table, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh)
        self.timer.start(2200)
        QTimer.singleShot(250, lambda: self._refresh(force_temp=True))

    def _toggle_timer(self, checked):
        if checked:
            self.timer.start(2200)
        else:
            self.timer.stop()

    def _refresh(self, force_temp=False):
        if not self.isVisible() or self._in_flight:
            return
        self._in_flight = True
        need_temp = force_temp or (time.monotonic() - self._temp_last_ts >= 10.0)
        prev_temp = self._cached_temp

        def _collect():
            cpu, _ = system_monitor._get_cpu_percent(interval=0.15)
            ram_u, ram_t, ram_p = system_monitor._get_ram_stats()
            disks = system_monitor._get_disk_stats()
            if need_temp:
                temp_t, _ = system_monitor._get_cpu_temperature()
            else:
                temp_t = prev_temp
            return cpu, ram_u, ram_t, ram_p, disks, temp_t, need_temp

        def _done(data):
            self._in_flight = False
            cpu, ram_u, ram_t, ram_p, disks, temp_t, updated_temp = data
            if updated_temp:
                self._cached_temp = temp_t
                self._temp_last_ts = time.monotonic()

            cpu_v = float(cpu or 0.0)
            ram_v = float(ram_p or 0.0)
            self.cpu_bar.setValue(int(cpu_v))
            self.cpu_detail.setText(f"{cpu_v:.1f}% ({os.cpu_count() or 1} threads)")
            self.kpi_cpu.set_value(f"{cpu_v:.1f}%", f"{os.cpu_count() or 1} logical cores")

            self.ram_bar.setValue(int(ram_v))
            ram_str = f"{format_bytes(ram_u)} / {format_bytes(ram_t)}"
            self.ram_detail.setText(ram_str)
            self.kpi_ram.set_value(f"{ram_v:.1f}%", ram_str)

            # Parse numeric Celsius for the aligned CPU Temp gauge + theme-aware KPI card
            m = re.search(r"(\d+(?:\.\d+)?)\s*C", str(temp_t))
            if m:
                c_val = float(m.group(1))
                clamped = max(0, min(100, int(round(c_val))))
                if c_val < 65.0:
                    tone, t_tag, bar_hex = "ok", "NORMAL", "#15803d"
                elif c_val < 82.0:
                    tone, t_tag, bar_hex = "warn", "WARM", "#b45309"
                else:
                    tone, t_tag, bar_hex = "err", "HOT", "#c81e3d"

                self.kpi_temp.set_value(f"{c_val:.1f} °C", f"Thermal status: {t_tag}", tone=tone)
                self.temp_bar.setValue(clamped)
                self.temp_bar.setFormat(f"{c_val:.1f} °C  [{t_tag}]")
                self.temp_bar.setStyleSheet(
                    f"QProgressBar::chunk {{ background-color: {bar_hex}; border-radius: 5px; }}"
                )
                set_status_state(self.temp_detail, "ok" if tone == "ok" else ("warn" if tone == "warn" else "error"), f"{t_tag} (0-100 °C scale)")
            else:
                self.kpi_temp.set_value("N/A", str(temp_t)[:32], tone="warn")
                self.temp_bar.setValue(0)
                self.temp_bar.setFormat(str(temp_t))
                set_status_state(self.temp_detail, "idle", "Sensor unavailable")

            self.update_lbl.setText(f"Updated: {time.strftime('%H:%M:%S')}")
            self.disk_table.setRowCount(len(disks))
            for r, (mnt, used, tot, pct) in enumerate(disks):
                self.disk_table.setItem(r, 0, QTableWidgetItem(str(mnt)))
                self.disk_table.setItem(r, 1, QTableWidgetItem(format_bytes(used)))
                self.disk_table.setItem(r, 2, QTableWidgetItem(format_bytes(tot)))
                self.disk_table.setItem(r, 3, QTableWidgetItem(f"{pct:.1f}%"))

        run_async(self, _collect, _done, lambda _: setattr(self, "_in_flight", False))


# ==============================================================================
# [10] NETWORK RECON HUB
# ==============================================================================
class NetworkReconPanel(QWidget):
    PORT_PRESETS = [
        ("Top 15 Common", "21,22,23,25,53,80,110,139,143,443,445,3000,3306,3389,8080"),
        ("Web & Dev Servers", "80,443,3000,5000,5173,8000,8080,8443"),
        ("Router & DNS", "53,80,443,8080,8443,22,23"),
        ("Database & Remote", "22,1433,3306,3389,5432,5900,6379,27017"),
        ("Custom...", None),
    ]

    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self._netstat_loaded = False
        self._local_ip = network_recon.get_local_ipv4()
        self._gateway_ip = ".".join(self._local_ip.split(".")[:3]) + ".1" if "." in self._local_ip else "192.168.1.1"

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[10] Network Recon Hub", "LAN Device Scanner, TCP Port Scanner, Active Connections (Netstat), and SSL/DNS/WHOIS Inspector."))

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_lan_tab(), "LAN / Wi-Fi Devices")
        self.tabs.addTab(self._build_port_tab(), "Port Scanner")
        self.tabs.addTab(self._build_netstat_tab(), "Active Connections")
        self.tabs.addTab(self._build_ssl_tab(), "SSL / DNS / WHOIS")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        lay.addWidget(self.tabs, 1)

    def _on_tab_changed(self, idx):
        # Auto-load live active sockets the first time user opens Active Connections tab
        if idx == 2 and not self._netstat_loaded:
            self._netstat_loaded = True
            self._load_netstat()

    def _make_busy_bar(self):
        bar = QProgressBar()
        bar.setRange(0, 0)
        bar.setMaximumHeight(8)
        bar.setTextVisible(False)
        bar.setVisible(False)
        return bar

    def _build_lan_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(8)
        hint = QLabel("Discover devices (phones, PCs, routers, TVs) currently online on your Wi-Fi or LAN. Runs silently in the background.")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        v.addWidget(hint)

        h = QHBoxLayout()
        default_cidr = ".".join(self._local_ip.split(".")[:3]) + ".0/24"
        self.cidr_in = QLineEdit(default_cidr)
        self.cidr_in.returnPressed.connect(self._scan_lan)
        self.btn_lan = QPushButton("Scan LAN Devices")
        self.btn_lan.setObjectName("PrimaryBtn")
        self.btn_lan.clicked.connect(self._scan_lan)
        h.addWidget(QLabel("Subnet CIDR:"))
        h.addWidget(self.cidr_in, 1)
        h.addWidget(self.btn_lan)
        v.addLayout(h)

        self.lan_status = QLabel("Ready. Click 'Scan LAN Devices' to map your Wi-Fi network.")
        self.lan_status.setObjectName("StatusText")
        self.lan_busy = self._make_busy_bar()
        v.addWidget(self.lan_status)
        v.addWidget(self.lan_busy)

        self.lan_tbl = QTableWidget(0, 4)
        self.lan_tbl.setHorizontalHeaderLabels(["IP Address", "MAC Address", "Vendor", "Hostname"])
        self.lan_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.lan_tbl, 1)
        return w

    def _scan_lan(self):
        import ipaddress
        from concurrent.futures import ThreadPoolExecutor

        cidr = self.cidr_in.text().strip()
        self.btn_lan.setEnabled(False)
        self.lan_busy.setVisible(True)
        set_status_state(self.lan_status, "busy", f"Scanning subnet {cidr} silently in background (about 5-10s)...")
        self.log_fn(f"[Network Recon] Scanning LAN {cidr}...")

        def _work():
            net = ipaddress.ip_network(cidr, strict=False)
            hosts = [str(ip) for ip in net.hosts()][:256]
            local_ip = network_recon.get_local_ipv4()
            alive = {local_ip} if local_ip in hosts else set()
            with ThreadPoolExecutor(max_workers=64) as pool:
                for ip, ok in zip(hosts, pool.map(network_recon._probe_host, hosts)):
                    if ok:
                        alive.add(ip)
            arp = network_recon._read_arp_table()
            for ip in arp:
                try:
                    if ipaddress.ip_address(ip) in net:
                        alive.add(ip)
                except ValueError:
                    pass
            sorted_ips = sorted(alive, key=lambda x: ipaddress.ip_address(x))
            rows = []
            for ip in sorted_ips:
                mac = arp.get(ip, "THIS DEVICE" if ip == local_ip else "-")
                vendor = "Local Host" if ip == local_ip else network_recon._lookup_oui_vendor(mac)
                hname = network_recon._reverse_dns(ip)
                rows.append((ip, mac, vendor, hname))
            return rows

        def _done(rows):
            self.lan_busy.setVisible(False)
            self.btn_lan.setEnabled(True)
            self.lan_tbl.setRowCount(len(rows))
            for r, row in enumerate(rows):
                for c, val in enumerate(row):
                    self.lan_tbl.setItem(r, c, QTableWidgetItem(val))
            set_status_state(self.lan_status, "ok", f"Scan complete: found {len(rows)} online device(s) in {cidr}.")
            self.log_fn(f"[Network Recon] Found {len(rows)} online LAN device(s).")

        def _err(e):
            self.lan_busy.setVisible(False)
            self.btn_lan.setEnabled(True)
            set_status_state(self.lan_status, "error", f"LAN scan error: {e}")
            QMessageBox.warning(self, "LAN Scan Error", str(e))

        run_async(self, _work, _done, _err)

    def _build_port_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(8)
        hint = QLabel("Checks which TCP service ports (HTTP, HTTPS, SSH, Database, Router Admin) are open on a target IP or domain.")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        v.addWidget(hint)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        self.port_host = QLineEdit(self._gateway_ip)
        self.port_host.setPlaceholderText("Target IP or domain (e.g. 192.168.1.1, google.com, 127.0.0.1)")
        self.port_host.returnPressed.connect(self._scan_ports)

        b_gw = QPushButton(f"Router ({self._gateway_ip})")
        b_gw.clicked.connect(lambda: self.port_host.setText(self._gateway_ip))
        b_loc = QPushButton("This PC")
        b_loc.clicked.connect(lambda: self.port_host.setText("127.0.0.1"))
        b_web = QPushButton("google.com")
        b_web.clicked.connect(lambda: self.port_host.setText("google.com"))

        r1.addWidget(QLabel("Target:"))
        r1.addWidget(self.port_host, 1)
        r1.addWidget(b_gw)
        r1.addWidget(b_loc)
        r1.addWidget(b_web)
        v.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        self.port_preset = QComboBox()
        self.port_preset.setMinimumWidth(185)
        for lbl, spec in self.PORT_PRESETS:
            self.port_preset.addItem(lbl, spec)
        self.port_preset.currentIndexChanged.connect(self._on_port_preset)

        self.port_spec = QLineEdit(self.PORT_PRESETS[0][1])
        self.port_spec.setPlaceholderText("Ports e.g. 80,443,8080 or 1-1024")
        self.port_spec.returnPressed.connect(self._scan_ports)

        self.btn_port = QPushButton("Scan Ports")
        self.btn_port.setObjectName("PrimaryBtn")
        self.btn_port.clicked.connect(self._scan_ports)

        r2.addWidget(QLabel("Preset:"))
        r2.addWidget(self.port_preset)
        r2.addWidget(QLabel("Ports:"))
        r2.addWidget(self.port_spec, 1)
        r2.addWidget(self.btn_port)
        v.addLayout(r2)

        self.port_status = QLabel("Tip: Your Router IP or google.com usually has open ports (53, 80, 443). Localhost (127.0.0.1) often has 0 open ports unless you run a local server.")
        self.port_status.setObjectName("Muted")
        self.port_status.setWordWrap(True)
        self.port_busy = self._make_busy_bar()
        v.addWidget(self.port_status)
        v.addWidget(self.port_busy)

        self.port_tbl = QTableWidget(0, 4)
        self.port_tbl.setHorizontalHeaderLabels(["Port", "State", "Service", "Banner / Info"])
        self.port_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.port_tbl, 1)
        return w

    def _on_port_preset(self, idx):
        spec = self.port_preset.itemData(idx)
        if spec:
            self.port_spec.setText(spec)
        else:
            self.port_spec.setFocus()
            self.port_spec.selectAll()

    def _scan_ports(self):
        from concurrent.futures import ThreadPoolExecutor

        host = network_recon._normalize_host(self.port_host.text())
        spec = self.port_spec.text().strip()
        if not host or not spec:
            return
        self.btn_port.setEnabled(False)
        self.port_busy.setVisible(True)
        set_status_state(self.port_status, "busy", f"Scanning ports ({spec}) on {host}...")
        self.log_fn(f"[Port Scanner] Scanning {host} ({spec})...")

        def _work():
            ip = socket.gethostbyname(host)
            ports = network_recon.parse_port_spec(spec)
            open_p = []
            with ThreadPoolExecutor(max_workers=min(80, max(5, len(ports)))) as pool:
                for res in pool.map(lambda p: network_recon.scan_single_port(ip, p, 0.55, True), ports):
                    if res:
                        open_p.append(res)
            open_p.sort(key=lambda x: x[0])
            return ip, len(ports), open_p

        def _done(res):
            ip, total_scanned, open_p = res
            self.port_busy.setVisible(False)
            self.btn_port.setEnabled(True)
            if open_p:
                self.port_tbl.setRowCount(len(open_p))
                for r, (p, svc, bnr) in enumerate(open_p):
                    self.port_tbl.setItem(r, 0, QTableWidgetItem(f"{p}/TCP"))
                    self.port_tbl.setItem(r, 1, QTableWidgetItem("OPEN"))
                    self.port_tbl.setItem(r, 2, QTableWidgetItem(svc))
                    self.port_tbl.setItem(r, 3, QTableWidgetItem(bnr or "-"))
                set_status_state(self.port_status, "ok", f"Scan complete ({host} / {ip}): {len(open_p)} OPEN port(s) found out of {total_scanned} tested.")
            else:
                self.port_tbl.setRowCount(1)
                self.port_tbl.setItem(0, 0, QTableWidgetItem("-"))
                self.port_tbl.setItem(0, 1, QTableWidgetItem("ALL CLOSED"))
                self.port_tbl.setItem(0, 2, QTableWidgetItem(f"{total_scanned} ports tested"))
                self.port_tbl.setItem(0, 3, QTableWidgetItem(f"No open ports on {host} ({ip}). Try scanning Router or google.com."))
                set_status_state(self.port_status, "warn", f"Scan complete ({host} / {ip}): 0 open ports out of {total_scanned} tested (all closed/filtered).")
            self.log_fn(f"[Port Scanner] {len(open_p)} open port(s) on {host}.")

        def _err(e):
            self.port_busy.setVisible(False)
            self.btn_port.setEnabled(True)
            set_status_state(self.port_status, "error", f"Port scan failed: {e}")
            QMessageBox.warning(self, "Port Scan Error", str(e))

        run_async(self, _work, _done, _err)

    def _build_netstat_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(8)
        hint = QLabel("Live monitor of apps & background processes currently connected to the internet (ESTABLISHED) or waiting for connections (LISTEN).")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        v.addWidget(hint)

        h = QHBoxLayout()
        h.setSpacing(8)
        self.ns_filter = QComboBox()
        self.ns_filter.setMinimumWidth(145)
        self.ns_filter.addItems(["ESTABLISHED", "LISTEN", "ALL"])
        self.ns_filter.currentIndexChanged.connect(lambda _: self._load_netstat())
        self.ns_search = QLineEdit()
        self.ns_search.setPlaceholderText("Filter process/IP/port (press Enter)...")
        self.ns_search.returnPressed.connect(self._load_netstat)
        self.btn_ns_ref = QPushButton("Refresh Sockets")
        self.btn_ns_ref.setObjectName("AccentBtn")
        self.btn_ns_ref.clicked.connect(self._load_netstat)
        h.addWidget(self.ns_filter)
        h.addWidget(self.ns_search, 1)
        h.addWidget(self.btn_ns_ref)
        v.addLayout(h)

        self.ns_status = QLabel("Click 'Refresh Sockets' or switch filter to inspect live connections.")
        self.ns_status.setObjectName("Muted")
        self.ns_busy = self._make_busy_bar()
        v.addWidget(self.ns_status)
        v.addWidget(self.ns_busy)

        self.ns_tbl = QTableWidget(0, 5)
        self.ns_tbl.setHorizontalHeaderLabels(["Process", "PID", "Local", "Remote", "Status"])
        self.ns_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.ns_tbl, 1)
        return w

    def _load_netstat(self):
        mode = self.ns_filter.currentText()
        q = self.ns_search.text().strip().lower()
        self.btn_ns_ref.setEnabled(False)
        self.ns_busy.setVisible(True)
        set_status_state(self.ns_status, "busy", f"Loading active {mode} sockets...")

        def _work():
            conns = network_recon.collect_active_connections()
            if mode == "ESTABLISHED":
                conns = [c for c in conns if c["status"].upper() == "ESTABLISHED"]
            elif mode == "LISTEN":
                conns = [c for c in conns if c["status"].upper() in ("LISTEN", "LISTENING")]
            if q:
                conns = [c for c in conns if q in c["process"].lower() or q in c["local"].lower() or q in c["remote"].lower()]
            return conns[:120]

        def _done(rows):
            self.ns_busy.setVisible(False)
            self.btn_ns_ref.setEnabled(True)
            if rows:
                self.ns_tbl.setRowCount(len(rows))
                for r, c in enumerate(rows):
                    self.ns_tbl.setItem(r, 0, QTableWidgetItem(c["process"]))
                    self.ns_tbl.setItem(r, 1, QTableWidgetItem(c["pid"]))
                    self.ns_tbl.setItem(r, 2, QTableWidgetItem(c["local"]))
                    self.ns_tbl.setItem(r, 3, QTableWidgetItem(c["remote"]))
                    self.ns_tbl.setItem(r, 4, QTableWidgetItem(c["status"]))
                set_status_state(self.ns_status, "ok", f"Showing {len(rows)} active {mode} socket(s).")
            else:
                self.ns_tbl.setRowCount(1)
                self.ns_tbl.setItem(0, 0, QTableWidgetItem("No matching sockets"))
                self.ns_tbl.setItem(0, 1, QTableWidgetItem("-"))
                self.ns_tbl.setItem(0, 2, QTableWidgetItem("-"))
                self.ns_tbl.setItem(0, 3, QTableWidgetItem("Try switching filter to ALL or LISTEN"))
                self.ns_tbl.setItem(0, 4, QTableWidgetItem(mode))
                set_status_state(self.ns_status, "warn", f"0 {mode} connections matched your filter.")

        def _err(e):
            self.ns_busy.setVisible(False)
            self.btn_ns_ref.setEnabled(True)
            set_status_state(self.ns_status, "error", f"Failed to read sockets: {e}")

        run_async(self, _work, _done, _err)

    def _build_ssl_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(8)
        hint = QLabel("Inspect any website's SSL/TLS security certificate expiry, DNS records (A/AAAA/MX/NS/TXT), and domain WHOIS registration info.")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        v.addWidget(hint)

        h = QHBoxLayout()
        h.setSpacing(8)
        self.ssl_host = QLineEdit()
        self.ssl_host.setPlaceholderText("Type domain e.g. github.com, google.com, nexusrme.web.id...")
        self.ssl_host.returnPressed.connect(self._inspect_domain)
        btn_ex = QPushButton("Try github.com")
        btn_ex.clicked.connect(lambda: (self.ssl_host.setText("github.com"), self._inspect_domain()))
        self.btn_ssl = QPushButton("Inspect SSL / DNS / WHOIS")
        self.btn_ssl.setObjectName("PrimaryBtn")
        self.btn_ssl.clicked.connect(self._inspect_domain)
        h.addWidget(self.ssl_host, 1)
        h.addWidget(btn_ex)
        h.addWidget(self.btn_ssl)
        v.addLayout(h)

        self.ssl_status = QLabel("Enter a domain name and click 'Inspect SSL / DNS / WHOIS' (or click 'Try github.com').")
        self.ssl_status.setObjectName("Muted")
        self.ssl_busy = self._make_busy_bar()
        v.addWidget(self.ssl_status)
        v.addWidget(self.ssl_busy)

        self.ssl_out = OutputBox(250)
        v.addWidget(self.ssl_out, 1)
        return w

    def _inspect_domain(self):
        host = network_recon._normalize_host(self.ssl_host.text())
        if not host:
            set_status_state(self.ssl_status, "warn", "Please enter a domain name first (e.g. github.com).")
            return
        self.btn_ssl.setEnabled(False)
        self.ssl_busy.setVisible(True)
        set_status_state(self.ssl_status, "busy", f"Inspecting SSL certificate, DNS records & WHOIS for {host}...")
        self.ssl_out.setPlainText(f"[*] Querying SSL / DNS / WHOIS for {host}...\n")
        self.log_fn(f"[Domain Intel] Inspecting {host}...")

        def _work():
            s = network_recon.inspect_ssl_cert(host)
            d = network_recon.query_dns_records(host)
            w = network_recon.query_whois(host)
            return s, d, w

        def _done(res):
            s, d, w = res
            self.ssl_busy.setVisible(False)
            self.btn_ssl.setEnabled(True)
            lines = [f"{'=' * 62}", f"  DOMAIN INTELLIGENCE :: {host}", f"{'=' * 62}\n"]
            lines.append("[SSL/TLS CERTIFICATE]")
            if s.get("ok"):
                lines.append(f"  Common Name : {s['cn']}")
                lines.append(f"  Issuer      : {s['issuer']}")
                lines.append(f"  Protocol    : {s['protocol']} ({s['cipher']})")
                lines.append(f"  Valid Until : {s['not_after']} ({s['days_left']} days left)")
            else:
                lines.append(f"  Error       : {s.get('error')}")
            lines.append("\n[DNS RECORDS]")
            any_dns = False
            for rt, vals in d.items():
                for val in vals[:5]:
                    lines.append(f"  {rt:<5} : {val}")
                    any_dns = True
            if not any_dns:
                lines.append("  No DNS records returned.")
            lines.append("\n[WHOIS]")
            if w.get("ok"):
                lines.append(f"  Registrar   : {w['registrar']}")
                lines.append(f"  Created     : {w['created']}")
                lines.append(f"  Expires     : {w['expires']}")
                lines.append(f"  NameServers : {w['nameservers']}")
            else:
                lines.append(f"  Unavailable : {w.get('error')}")
            self.ssl_out.setPlainText("\n".join(lines))
            set_status_state(self.ssl_status, "ok", f"Inspection complete for {host}.")
            self.log_fn(f"[Domain Intel] Finished {host}.")

        def _err(e):
            self.ssl_busy.setVisible(False)
            self.btn_ssl.setEnabled(True)
            set_status_state(self.ssl_status, "error", f"Inspection error: {e}")
            self.ssl_out.setPlainText(str(e))

        run_async(self, _work, _done, _err)


# ==============================================================================
# [11] SYSTEM CLEANER, STARTUP & FOCUS MODE
# ==============================================================================
class SystemCleanerPanel(QWidget):
    def __init__(self, log_fn, parent=None):
        super().__init__(parent)
        self.log_fn = log_fn
        self.targets = []
        self.startup_entries = []
        self.procs = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(make_page_header("[11] System Cleaner, Startup & Focus Mode", "Preview & clean safe temp/cache files, manage Windows Startup apps, and boost RAM for focus/gaming."))

        tabs = QTabWidget()
        tabs.addTab(self._build_cleaner_tab(), "Deep Junk Cleaner")
        tabs.addTab(self._build_startup_tab(), "Startup Apps")
        tabs.addTab(self._build_focus_tab(), "Focus / Game Mode")
        lay.addWidget(tabs, 1)

    def _build_cleaner_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        h = QHBoxLayout()
        btn_scan = QPushButton("Scan Junk && Cache")
        btn_scan.setObjectName("AccentBtn")
        btn_scan.clicked.connect(self._scan_junk)
        self.btn_clean = QPushButton("Clean All Safe Caches")
        self.btn_clean.setObjectName("PrimaryBtn")
        self.btn_clean.clicked.connect(self._clean_junk)
        self.junk_lbl = QLabel("Click 'Scan Junk & Cache' to preview reclaimable space.")
        self.junk_lbl.setObjectName("Muted")
        h.addWidget(btn_scan)
        h.addWidget(self.btn_clean)
        h.addWidget(self.junk_lbl, 1)
        v.addLayout(h)

        self.junk_tbl = QTableWidget(0, 3)
        self.junk_tbl.setHorizontalHeaderLabels(["Category", "Items", "Size"])
        self.junk_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.junk_tbl, 1)
        return w

    def _scan_junk(self):
        self.junk_lbl.setText("Scanning...")

        def _done(targets):
            self.targets = targets
            self.junk_tbl.setRowCount(len(targets))
            tot = 0
            for r, t in enumerate(targets):
                tot += t["size"]
                self.junk_tbl.setItem(r, 0, QTableWidgetItem(t["name"]))
                self.junk_tbl.setItem(r, 1, QTableWidgetItem(str(t["count"])))
                self.junk_tbl.setItem(r, 2, QTableWidgetItem(format_bytes(t["size"])))
            self.junk_lbl.setText(f"Total potential savings: {format_bytes(tot)}")

        run_async(self, system_cleaner.discover_junk_targets, _done)

    def _clean_junk(self):
        if not self.targets:
            self._scan_junk()
            return
        if QMessageBox.question(self, "Confirm Clean", "Clean all scanned temp & cache files?") != QMessageBox.StandardButton.Yes:
            return
        self.btn_clean.setEnabled(False)

        def _work():
            freed, deleted = 0, 0
            for t in self.targets:
                if t["kind"] == "recycle_bin":
                    if system_cleaner._empty_windows_recycle_bin():
                        freed += t["size"]
                        deleted += t["count"]
                else:
                    fb, dc, _ = system_cleaner._delete_paths_contents(t["paths"])
                    freed += fb
                    deleted += dc
            return freed, deleted

        def _done(res):
            freed, deleted = res
            self.btn_clean.setEnabled(True)
            self.log_fn(f"[Cleaner] Reclaimed {format_bytes(freed)} ({deleted} items).")
            QMessageBox.information(self, "Cleanup Complete", f"Space Reclaimed: {format_bytes(freed)}\nItems Removed: {deleted}")
            self._scan_junk()

        run_async(self, _work, _done)

    def _build_startup_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        h = QHBoxLayout()
        btn_load = QPushButton("Load Startup Apps")
        btn_load.setObjectName("AccentBtn")
        btn_load.clicked.connect(self._load_startup)
        btn_dis = QPushButton("Disable Selected (Auto-Backup)")
        btn_dis.setObjectName("PrimaryBtn")
        btn_dis.clicked.connect(self._disable_startup)
        h.addWidget(btn_load)
        h.addWidget(btn_dis)
        h.addStretch(1)
        v.addLayout(h)

        self.start_tbl = QTableWidget(0, 3)
        self.start_tbl.setHorizontalHeaderLabels(["Scope", "App Name", "Command / Path"])
        self.start_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.start_tbl, 1)
        return w

    def _load_startup(self):
        def _done(entries):
            self.startup_entries = entries
            self.start_tbl.setRowCount(len(entries))
            for r, e in enumerate(entries):
                self.start_tbl.setItem(r, 0, QTableWidgetItem(e["scope"]))
                self.start_tbl.setItem(r, 1, QTableWidgetItem(e["name"]))
                self.start_tbl.setItem(r, 2, QTableWidgetItem(e["command"]))

        run_async(self, system_cleaner.list_startup_entries, _done)

    def _disable_startup(self):
        row = self.start_tbl.currentRow()
        if row < 0 or row >= len(self.startup_entries):
            return
        e = self.startup_entries[row]
        if e["kind"] != "registry":
            QMessageBox.information(self, "Info", "Only Registry Run entries can be disabled automatically.")
            return
        if QMessageBox.question(self, "Disable Startup", f"Disable '{e['name']}' ({e['scope']})?") == QMessageBox.StandardButton.Yes:
            ok, msg = system_cleaner._disable_windows_registry_entry(e)
            QMessageBox.information(self, "Result", msg)
            if ok:
                self._load_startup()

    def _build_focus_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        h = QHBoxLayout()
        btn_ref = QPushButton("Scan Heavy Processes")
        btn_ref.setObjectName("AccentBtn")
        btn_ref.clicked.connect(self._load_procs)
        btn_kill = QPushButton("Terminate Selected")
        btn_kill.setObjectName("PrimaryBtn")
        btn_kill.clicked.connect(self._kill_selected)
        h.addWidget(btn_ref)
        h.addWidget(btn_kill)
        h.addStretch(1)
        v.addLayout(h)

        self.proc_tbl = QTableWidget(0, 5)
        self.proc_tbl.setHorizontalHeaderLabels(["Process", "PID", "RAM", "CPU %", "Tag"])
        self.proc_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        v.addWidget(self.proc_tbl, 1)
        return w

    def _load_procs(self):
        def _done(procs):
            self.procs = procs
            self.proc_tbl.setRowCount(len(procs))
            for r, p in enumerate(procs):
                self.proc_tbl.setItem(r, 0, QTableWidgetItem(p["name"]))
                self.proc_tbl.setItem(r, 1, QTableWidgetItem(str(p["pid"])))
                self.proc_tbl.setItem(r, 2, QTableWidgetItem(format_bytes(p["ram"])))
                self.proc_tbl.setItem(r, 3, QTableWidgetItem(f"{p['cpu']:.1f}%"))
                self.proc_tbl.setItem(r, 4, QTableWidgetItem("BOOST" if p["boostable"] else "USER"))

        run_async(self, lambda: system_cleaner.list_heavy_processes("ram", 20), _done)

    def _kill_selected(self):
        row = self.proc_tbl.currentRow()
        if row < 0 or row >= len(self.procs):
            return
        p = self.procs[row]
        if QMessageBox.question(self, "Terminate Process", f"Terminate {p['name']} (PID {p['pid']})?") == QMessageBox.StandardButton.Yes:
            ok, msg = system_cleaner._terminate_pid(p["pid"])
            QMessageBox.information(self, "Focus Mode", msg)
            self._load_procs()
