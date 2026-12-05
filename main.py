"""
TaxClicker - Macro & Auto Clicker
Tam Özellikler:
- Frameless özel TitleBar (transparan)
- Tema (QSS + dinamik SVG recolor)
- Dil (i18n)
- Primary AutoClicker (toggle / hold)
- Çoklu Macro (her biri ayrı CPS / mod / kısayol)
- Kayıt (Recorder) + Oynat (Replayer) + Overlay
- Kayıt Profilleri (Save / Load / Export / Import)
- Gelişmiş kısayol yakalama (çoklu modifier)
- Animasyonlu butonlar
- Otomatik Güncelleme Kontrol + İndirme (GitHub Releases)
"""

import os
import sys
import uuid
import re
import webbrowser
import threading
import tempfile
import ctypes
import shutil
import zipfile
from typing import List, Dict, Optional

from PySide6 import QtCore, QtGui, QtWidgets

# --------------------------------------------------
# PyInstaller için kaynak dosya yolu çözümleyici
# --------------------------------------------------
def resource_path(relative_path):
    """PyInstaller ile paketlendiğinde doğru yolu döndürür"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath(os.path.dirname(__file__)), relative_path)


def load_app_icon() -> QtGui.QIcon:
    icon_path = app_icon_path()
    if os.path.exists(icon_path):
        return QtGui.QIcon(icon_path)
    return QtGui.QIcon()


def app_icon_path() -> str:
    return resource_path("imagelogo.ico")


def set_windows_app_user_model_id(app_id: str):
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def apply_windows_window_icon(window: QtWidgets.QWidget, icon_path: str):
    if sys.platform != "win32" or not icon_path or not os.path.exists(icon_path):
        return
    try:
        hwnd = int(window.winId())
        user32 = ctypes.windll.user32
        load_image = user32.LoadImageW
        load_image.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        load_image.restype = ctypes.c_void_p
        send_message = user32.SendMessageW
        send_message.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
        send_message.restype = ctypes.c_void_p
        LR_LOADFROMFILE = 0x00000010
        IMAGE_ICON = 1
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        small_icon = load_image(None, icon_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        big_icon = load_image(None, icon_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
        if small_icon:
            send_message(ctypes.c_void_p(hwnd), WM_SETICON, ICON_SMALL, ctypes.c_void_p(small_icon))
        if big_icon:
            send_message(ctypes.c_void_p(hwnd), WM_SETICON, ICON_BIG, ctypes.c_void_p(big_icon))
    except Exception:
        pass

# --------------------------------------------------
# Çekirdek Modüller
# --------------------------------------------------
from core.app_meta import (
    APP_DEVELOPER_NAME,
    APP_DESIGNER_NAME,
    APP_NAME,
    APP_PATREON_URL,
    APP_USER_MODEL_ID,
    APP_VERSION,
    APP_WEBSITE_URL,
    GITHUB_LATEST_RELEASE_URL,
    GITHUB_OWNER,
    GITHUB_PORTABLE_ZIP_NAME,
    GITHUB_REPO,
    GITHUB_REPO_URL,
)
from core.settings import SettingsManager
from core.input_manager import InputManager, Binding
from core.autoclicker import AutoClicker
from core.recorder import Recorder
from core.replayer import Replayer
from core.macro_manager import MacroManager
from core.profile_manager import ProfileManager
from core import macro_io
from core.point_clicker import PointClicker
from ui.point_overlay import PointOverlayManager
from core.text_macro import TextMacroManager

# UI Yardımcıları
from ui.overlay import RecordingOverlay
from ui.tr import I18N
from ui.theme import ThemeManager
from ui.macro_dialog import MacroDialog
from ui.text_macro_dialog import TextMacroDialog
from ui.titlebar import TitleBar, DialogTitleBar         # Güncel (transparan + renkli daire butonlar)
from ui.icon_helper import recolor_svg_icon  # Dinamik ikon recolor (SVG)


# ==============================================================
# AutoUpdater (GitHub Release kontrol + indirme)
# ==============================================================
class AutoUpdater(QtCore.QObject):
    updateCheckFinished = QtCore.Signal(dict)   # {"ok":bool, "has_update":bool, "latest":"v1.2.3", "assets":[...], "error":str}
    downloadProgress = QtCore.Signal(int)       # yüzde
    downloadFinished = QtCore.Signal(dict)      # {"ok":bool, "file":path, "error":str}

    def __init__(self, owner: str, repo: str, current_version: str, parent=None):
        super().__init__(parent)
        self.owner = owner
        self.repo = repo
        self.current = current_version

    # ---------- Versiyon Karşılaştırma ----------
    def _parse_version(self, v: str):
        parts = [int(p) for p in re.findall(r"\d+", (v or "").strip().lower())]
        return parts or [0]

    def _is_newer(self, latest: str) -> bool:
        return self._parse_version(latest) > self._parse_version(self.current)

    def _asset_kind(self, name: str) -> str:
        lower = (name or "").lower()
        if lower.endswith(".zip"):
            return "zip"
        if lower.endswith(".exe"):
            return "exe"
        if lower.endswith(".msi"):
            return "msi"
        return "file"

    def _asset_score(self, name: str) -> int:
        lower = (name or "").lower()
        score = 0
        kind = self._asset_kind(lower)

        if lower == GITHUB_PORTABLE_ZIP_NAME.lower():
            score += 120
        if kind == "zip":
            score += 100
        elif kind == "exe":
            score += 70
        elif kind == "msi":
            score += 60

        if "win" in lower or "windows" in lower:
            score += 20
        if APP_NAME.lower() in lower:
            score += 10
        return score

    # ---------- Update Check ----------
    def check_async(self):
        t = threading.Thread(target=self._check_worker, daemon=True)
        t.start()

    def _check_worker(self):
        try:
            try:
                import requests
            except ImportError:
                self.updateCheckFinished.emit({"ok": False, "error": "requests modülü yok", "has_update": False})
                return

            url = f"https://api.github.com/repos/{self.owner}/{self.repo}/releases/latest"
            headers = {
                "Accept": "application/vnd.github+json",
                "User-Agent": f"{APP_NAME}/{APP_VERSION}",
            }
            r = requests.get(url, headers=headers, timeout=8)
            if r.status_code != 200:
                if r.status_code == 404:
                    err = "GitHub release bulunamadı. Repo veya release henüz hazır değil."
                elif r.status_code == 403 and r.headers.get("X-RateLimit-Remaining") == "0":
                    err = "GitHub API rate limit aşıldı. Birkaç dakika sonra tekrar deneyin."
                else:
                    err = f"HTTP {r.status_code}"
                self.updateCheckFinished.emit({"ok": False, "error": err, "has_update": False})
                return

            data = r.json()
            tag = data.get("tag_name") or ""
            assets = data.get("assets") or []
            has_update = self._is_newer(tag)

            asset_candidates = []
            for a in assets:
                name = a.get("name", "")
                asset_candidates.append({
                    "name": name,
                    "url": a.get("browser_download_url", ""),
                    "size": a.get("size", 0),
                    "kind": self._asset_kind(name),
                    "score": self._asset_score(name),
                })

            asset_candidates.sort(key=lambda item: item.get("score", 0), reverse=True)
            self.updateCheckFinished.emit({
                "ok": True,
                "error": "",
                "has_update": has_update,
                "latest": tag,
                "changelog": data.get("body", ""),
                "assets": asset_candidates,
                "release_url": data.get("html_url") or GITHUB_LATEST_RELEASE_URL,
            })
        except Exception as e:
            self.updateCheckFinished.emit({"ok": False, "error": str(e), "has_update": False})

    # ---------- Download ----------
    def download_async(self, asset_url: str, outfile: str):
        t = threading.Thread(target=self._download_worker, args=(asset_url, outfile), daemon=True)
        t.start()

    def _download_worker(self, asset_url: str, outfile: str):
        try:
            import requests
            with requests.get(asset_url, stream=True, timeout=30) as r:
                if r.status_code != 200:
                    self.downloadFinished.emit({"ok": False, "error": f"HTTP {r.status_code}", "file": ""})
                    return
                total = int(r.headers.get("Content-Length") or 0)
                done = 0
                chunk = 8192
                with open(outfile, "wb") as f:
                    for part in r.iter_content(chunk_size=chunk):
                        if not part:
                            continue
                        f.write(part)
                        done += len(part)
                        if total > 0:
                            pct = int(done * 100 / total)
                            self.downloadProgress.emit(pct)
                self.downloadProgress.emit(100)
                self.downloadFinished.emit({"ok": True, "error": "", "file": outfile})
        except Exception as e:
            self.downloadFinished.emit({"ok": False, "error": str(e), "file": ""})


# ==============================================================
# Animasyonlu Button
# ==============================================================
class AnimatedButton(QtWidgets.QPushButton):
    ANIM_DURATION = 150
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._hover = 0.0
        self._press = 0.0
        self._anim_h = QtCore.QPropertyAnimation(self, b"hoverProgress", self)
        self._anim_h.setDuration(self.ANIM_DURATION)
        self._anim_h.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self._anim_p = QtCore.QPropertyAnimation(self, b"pressProgress", self)
        self._anim_p.setDuration(90)
        self._anim_p.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self.setAutoDefault(False)
        self.setDefault(False)
        self.setMinimumHeight(30)
        self.setProperty("animatedBtn", True)

        self._c_base = QtGui.QColor("#2d3033")
        self._c_hover = QtGui.QColor("#35393d")
        self._c_press = QtGui.QColor("#25282b")
        self._c_border = QtGui.QColor("#3c4044")
        self._c_text = QtGui.QColor("#d9dde2")
        self._update_style()

    def set_theme_colors(self, base, hover, press, border, text):
        self._c_base = QtGui.QColor(base)
        self._c_hover = QtGui.QColor(hover)
        self._c_press = QtGui.QColor(press)
        self._c_border = QtGui.QColor(border)
        self._c_text = QtGui.QColor(text)
        self._update_style()

    def getHoverProgress(self): return self._hover
    def setHoverProgress(self, v):
        self._hover = v; self._update_style()
    hoverProgress = QtCore.Property(float, getHoverProgress, setHoverProgress)

    def getPressProgress(self): return self._press
    def setPressProgress(self, v):
        self._press = v; self._update_style()
    pressProgress = QtCore.Property(float, getPressProgress, setPressProgress)

    def enterEvent(self, e):
        self._anim_h.stop()
        self._anim_h.setStartValue(self._hover)
        self._anim_h.setEndValue(1.0)
        self._anim_h.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._anim_h.stop()
        self._anim_h.setStartValue(self._hover)
        self._anim_h.setEndValue(0.0)
        self._anim_h.start()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.MouseButton.LeftButton:
            self._anim_p.stop()
            self._anim_p.setStartValue(self._press)
            self._anim_p.setEndValue(1.0)
            self._anim_p.start()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._anim_p.stop()
        self._anim_p.setStartValue(self._press)
        self._anim_p.setEndValue(0.0)
        self._anim_p.start()
        super().mouseReleaseEvent(e)

    def _blend(self, c1: QtGui.QColor, c2: QtGui.QColor, t: float):
        return QtGui.QColor(
            int(c1.red() + (c2.red() - c1.red()) * t),
            int(c1.green() + (c2.green() - c1.green()) * t),
            int(c1.blue() + (c2.blue() - c1.blue()) * t),
            int(c1.alpha() + (c2.alpha() - c1.alpha()) * t),
        )

    def _update_style(self):
        hover_mix = self._blend(self._c_base, self._c_hover, self._hover)
        final_col = self._blend(hover_mix, self._c_press, self._press)
        self.setStyleSheet(
            "QPushButton[animatedBtn='true'] {"
            f"background:{final_col.name()};"
            f"border:1px solid {self._c_border.name()};"
            "border-radius:8px;"
            "padding:6px 16px; font-weight:500;"
            f"color:{self._c_text.name()};"
            "}"
            "QPushButton[animatedBtn='true']:disabled {opacity:0.45;}"
        )


# ==============================================================
# Event Table
# ==============================================================
class EventTable(QtWidgets.QTableWidget):
    """Shows recorded events. The delay column (ms) is editable by double-click."""
    eventsEdited = QtCore.Signal()

    def __init__(self, i18n: I18N):
        super().__init__()
        self.i18n = i18n
        self._events: list = []
        self._loading = False
        self.setColumnCount(5)
        self.setHorizontalHeaderLabels(self._headers())
        self.horizontalHeader().setStretchLastSection(True)
        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.DoubleClicked |
            QtWidgets.QAbstractItemView.EditTrigger.EditKeyPressed
        )
        self.itemChanged.connect(self._on_item_changed)

    def _headers(self):
        return [
            self.i18n.t("table.delay_ms"),
            self.i18n.t("table.type"),
            self.i18n.t("table.action"),
            self.i18n.t("table.position"),
            self.i18n.t("table.details"),
        ]

    def retranslate(self):
        self.setHorizontalHeaderLabels(self._headers())

    def load_events(self, events: list):
        """Binds the table to the given list (edits write back into it)."""
        self._events = events
        self._loading = True
        self.setUpdatesEnabled(False)
        try:
            self.setRowCount(0)
            self.setRowCount(len(events))
            ro = QtCore.Qt.ItemFlag.ItemIsSelectable | QtCore.Qt.ItemFlag.ItemIsEnabled
            for r, ev in enumerate(events):
                delay = QtWidgets.QTableWidgetItem(str(int(round(float(ev.get("t", 0) or 0) * 1000))))
                delay.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
                self.setItem(r, 0, delay)
                code = ev.get("code", "")
                detail = ev.get("detail", "") or ("" if ev.get("action") == "move" else str(code))
                pos = ev.get("pos")
                cells = [str(ev.get("type", "")), str(ev.get("action", "")),
                         "" if not pos else f"{pos[0]},{pos[1]}", detail]
                for c, val in enumerate(cells, start=1):
                    it = QtWidgets.QTableWidgetItem(val)
                    it.setFlags(ro)
                    self.setItem(r, c, it)
        finally:
            self.setUpdatesEnabled(True)
            self._loading = False

    def _on_item_changed(self, item: QtWidgets.QTableWidgetItem):
        if self._loading or item.column() != 0:
            return
        r = item.row()
        if not (0 <= r < len(self._events)):
            return
        txt = item.text().strip().lower().replace("ms", "").replace(",", ".").strip()
        try:
            ms_val = max(0, int(round(float(txt))))
        except ValueError:
            ms_val = int(round(float(self._events[r].get("t", 0) or 0) * 1000))
        self._events[r]["t"] = ms_val / 1000.0
        self._loading = True
        item.setText(str(ms_val))
        self._loading = False
        self.eventsEdited.emit()

    def selected_rows(self) -> List[int]:
        return sorted({i.row() for i in self.selectionModel().selectedRows()})


# ==============================================================
# Macro Table
# ==============================================================
class MacroTable(QtWidgets.QTableWidget):
    COLS = ["name", "button", "mode", "cps", "unlimited", "binding"]
    def __init__(self, i18n: I18N):
        super().__init__()
        self.i18n = i18n
        self.setColumnCount(len(self.COLS))
        # TEK SEÇİM (İstek gereği)
        self.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.horizontalHeader().setStretchLastSection(True)
        self.retranslate()

    def retranslate(self):
        mp = {
            "name": self.i18n.t("macro.column.name"),
            "button": self.i18n.t("settings.mouse_button"),
            "mode": self.i18n.t("settings.mode"),
            "cps": self.i18n.t("settings.cps"),
            "unlimited": self.i18n.t("settings.unlimited_cps"),
            "binding": self.i18n.t("settings.activation_binding"),
        }
        self.setHorizontalHeaderLabels([mp[c] for c in self.COLS])

    def load_macros(self, macros: List[dict]):
        button_map = {
            "left": self.i18n.t("mouse.left"),
            "right": self.i18n.t("mouse.right"),
            "middle": self.i18n.t("mouse.middle"),
        }
        mode_map = {
            "toggle": self.i18n.t("mode.toggle"),
            "hold": self.i18n.t("mode.hold"),
        }
        self.setRowCount(0)
        for m in macros:
            r = self.rowCount()
            self.insertRow(r)
            row_data = [
                m.get("name", ""),
                button_map.get(m.get("button", ""), m.get("button", "")),
                mode_map.get(m.get("mode", ""), m.get("mode", "")),
                str(m.get("cps", "")),
                self.i18n.t("common.yes") if m.get("unlimited") else self.i18n.t("common.no"),
                m.get("activation_binding", {}).get("label", "")
            ]
            for c, val in enumerate(row_data):
                self.setItem(r, c, QtWidgets.QTableWidgetItem(val))

    def selected_macro_ids(self, macros: List[dict]) -> List[str]:
        rows = [i.row() for i in self.selectionModel().selectedRows()]
        ids = []
        for r in rows:
            if 0 <= r < len(macros):
                ids.append(macros[r].get("id"))
        return ids


# ==============================================================
# Settings Dialog
# ==============================================================
class SettingsDialog(QtWidgets.QDialog):
    def __init__(self, settings: SettingsManager, i18n: I18N, theme: ThemeManager, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.i18n = i18n
        self.theme = theme
        # Sistem başlık çubuğu yerine uygulamanın kendi başlık çubuğu (özel X)
        self.setWindowFlags(QtCore.Qt.WindowType.Dialog | QtCore.Qt.WindowType.FramelessWindowHint)
        self.setObjectName("settingsDialog")
        self.setWindowTitle(self.i18n.t("settings.title"))
        self.resize(720, 560)
        self.title_bar = DialogTitleBar(self, self.i18n.t("settings.title"), self.i18n.t("common.close"))

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self._tab_appearance(), self.i18n.t("settings.tab_appearance"))
        self.tabs.addTab(self._tab_recorder(), self.i18n.t("settings.tab_recorder"))
        self.tabs.addTab(self._tab_about(), self.i18n.t("tab.about"))
        self.tabs.setStyleSheet("QTabWidget::pane{border:0;}")

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save |
            QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Save).setText(self.i18n.t("common.save"))
        buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(self.i18n.t("common.cancel"))
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        layout.addWidget(self.title_bar)
        body = QtWidgets.QVBoxLayout()
        body.setContentsMargins(10, 6, 10, 10)
        body.addWidget(self.tabs)
        body.addWidget(buttons)
        layout.addLayout(body)
        border = MainWindow.THEME_BUTTON_COLORS.get(
            self.settings.data.get("theme", "dark"), MainWindow.THEME_BUTTON_COLORS["default"]
        )["border"]
        self.setStyleSheet(f"QDialog#settingsDialog{{border:1px solid {border};}}")
        for button in self.findChildren(QtWidgets.QAbstractButton):
            button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
            if isinstance(button, QtWidgets.QPushButton):
                button.setAutoDefault(False)
                button.setDefault(False)

    # ---- Helpers
    def _hbox(self, *ws):
        h = QtWidgets.QHBoxLayout()
        for w in ws: h.addWidget(w)
        h.addStretch()
        wrap = QtWidgets.QWidget(); wrap.setLayout(h)
        return wrap

    def _set_bind_label(self, lbl: QtWidgets.QLabel, data):
        if data and data.get("label"):
            lbl.setText(data["label"])
        else:
            lbl.setText(self.i18n.t("settings.bind_not_set"))

    # ---- Tabs
    def _tab_recorder(self):
        s = self.settings.data.get("recorder", {})
        w = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(w)

        self.rep_spin = QtWidgets.QSpinBox()
        self.rep_spin.setRange(1, 1_000_000)
        self.rep_spin.setValue(int(s.get("repeat_count", 1)))

        self.overlay_chk = QtWidgets.QCheckBox(self.i18n.t("settings.overlay_show"))
        self.overlay_chk.setChecked(bool(s.get("show_overlay", True)))

        self.ignore_mouse_chk = QtWidgets.QCheckBox(self.i18n.t("settings.ignore_mouse_recording"))
        self.ignore_mouse_chk.setChecked(not bool(s.get("record_mouse", True)))

        # Tuş Atama referanslarını sakla
        self._rec_bind_refs = {}
        
        def add_hk(key, title_key):
            lbl = QtWidgets.QLabel()
            self._set_bind_label(lbl, s.get(key))
            self._rec_bind_refs[key] = lbl
            btn = AnimatedButton(self.i18n.t("settings.set_bind"))
            btn.clicked.connect(lambda k=key, ref=lbl: self._capture_rec(k, ref))
            f.addRow(self.i18n.t(title_key), self._hbox(lbl, btn))

        f.addRow(self.i18n.t("settings.repeat_count"), self.rep_spin)
        f.addRow("", QtWidgets.QLabel(f"<b>{self.i18n.t('settings.recorder_hotkeys')}</b>"))
        add_hk("hk_start", "settings.hk_start")
        add_hk("hk_pause", "settings.hk_pause")
        add_hk("hk_stop", "settings.hk_stop")
        add_hk("hk_play", "settings.hk_play")
        add_hk("hk_panic", "settings.hk_panic")
        f.addRow(self.i18n.t("settings.overlay_show"), self.overlay_chk)
        f.addRow("", self.ignore_mouse_chk)
        return w

    def _tab_appearance(self):
        w = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(w)
        updates_cfg = self.settings.data.get("updates", {})

        self.lang_combo = QtWidgets.QComboBox()
        for code, name in [
            ("en", "English"), ("tr", "Türkçe"), ("es", "Español"),
            ("de", "Deutsch"), ("fr", "Français"), ("ru", "Русский"),
            ("zh", "中文"), ("ar", "العربية")
        ]:
            self.lang_combo.addItem(name, userData=code)
        cur_lang = self.settings.data.get("language", "tr")
        idx = self.lang_combo.findData(cur_lang)
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)

        self.theme_combo = QtWidgets.QComboBox()
        from ui.theme import THEMES
        for k, n in THEMES.items():
            self.theme_combo.addItem(n, userData=k)
        cur_th = self.settings.data.get("theme", "dark")
        idx = self.theme_combo.findData(cur_th)
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)

        self.update_startup_chk = QtWidgets.QCheckBox(self.i18n.t("settings.check_updates_on_startup"))
        self.update_startup_chk.setChecked(bool(updates_cfg.get("check_on_startup", True)))

        f.addRow(self.i18n.t("settings.language"), self.lang_combo)
        f.addRow(self.i18n.t("settings.theme"), self.theme_combo)
        f.addRow("", self.update_startup_chk)

        tray = self.settings.data.get("tray", {}) or {}
        self.min_to_tray_chk = QtWidgets.QCheckBox(self.i18n.t("tray.minimize_to_tray"))
        self.min_to_tray_chk.setChecked(bool(tray.get("minimize_to_tray", False)))
        self.close_to_tray_chk = QtWidgets.QCheckBox(self.i18n.t("tray.close_to_tray"))
        self.close_to_tray_chk.setChecked(bool(tray.get("close_to_tray", False)))
        f.addRow(self.i18n.t("tray.section"), self.min_to_tray_chk)
        f.addRow("", self.close_to_tray_chk)

        btn_backup = AnimatedButton(self.i18n.t("backup.export"))
        btn_restore = AnimatedButton(self.i18n.t("backup.import"))
        btn_backup.clicked.connect(self._backup_export)
        btn_restore.clicked.connect(self._backup_import)
        f.addRow(self.i18n.t("backup.section"), self._hbox(btn_backup, btn_restore))
        hint = QtWidgets.QLabel(self.i18n.t("backup.hint"))
        hint.setWordWrap(True)
        f.addRow("", hint)
        return w

    def _backup_export(self):
        from datetime import datetime
        fn, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, self.i18n.t("backup.export"),
            f"TaxClicker-backup-{datetime.now():%Y%m%d-%H%M}.zip", "TaxClicker Backup (*.zip)",
        )
        if not fn:
            return
        self._collect_into_settings()
        self.settings.save()
        try:
            from pathlib import Path
            self.settings.export_backup(Path(fn))
            QtWidgets.QMessageBox.information(self, APP_NAME, self.i18n.t("backup.export_ok"))
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, self.i18n.t("common.error"), f"{self.i18n.t('backup.failed')}\n{e}")

    def _backup_import(self):
        fn, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, self.i18n.t("backup.import"), "", "TaxClicker Backup (*.zip);;JSON (*.json)"
        )
        if not fn:
            return
        ans = QtWidgets.QMessageBox.question(self, APP_NAME, self.i18n.t("backup.confirm"))
        if ans != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        try:
            from pathlib import Path
            self.settings.import_backup(Path(fn))
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, self.i18n.t("common.error"), f"{self.i18n.t('backup.failed')}\n{e}")
            return
        self.reject()
        parent = self.parent()
        if parent is not None and hasattr(parent, "_after_settings_restore"):
            parent._after_settings_restore()

    def _tab_about(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        title = QtWidgets.QLabel(f"<h2>{APP_NAME} v{APP_VERSION}</h2>")
        desc = QtWidgets.QLabel(self.i18n.t("about.description"))
        desc.setWordWrap(True)

        def mk(txt, url):
            b = AnimatedButton(txt)
            b.clicked.connect(lambda: webbrowser.open(url))
            return b

        row = QtWidgets.QHBoxLayout()
        row.addWidget(mk(self.i18n.t("about.website"), APP_WEBSITE_URL))
        row.addWidget(mk("GitHub", GITHUB_REPO_URL))
        row.addWidget(mk("Patreon", APP_PATREON_URL))
        btn_update = AnimatedButton(self.i18n.t("about.check_updates"))
        btn_update.clicked.connect(lambda: getattr(self.parent(), "_manual_check_updates", lambda: None)())
        row.addWidget(btn_update)
        row.addStretch()

        credits = QtWidgets.QLabel(
            f"{self.i18n.t('about.developer')}: <b>{APP_DEVELOPER_NAME}</b><br>"
            f"{self.i18n.t('about.designer')}: <b>{APP_DESIGNER_NAME}</b>"
        )
        credits.setTextFormat(QtCore.Qt.TextFormat.RichText)

        v.addWidget(title)
        v.addWidget(desc)
        v.addLayout(row)
        v.addSpacing(12)
        v.addWidget(credits)
        v.addStretch()
        return w

    # Capture Helpers
    def _capture_rec(self, key: str, lbl: QtWidgets.QLabel):
        lbl.setText(self.i18n.t("settings.listening"))
        InputManager.instance().capture_next(lambda b: self._on_rec_captured(key, lbl, b))

    def _on_rec_captured(self, key: str, lbl: QtWidgets.QLabel, binding: Binding):
        lbl.setText(binding.label)
        r = self.settings.data.get("recorder", {})
        r[key] = binding.to_dict()
        self.settings.data["recorder"] = r

    def _collect_into_settings(self):
        rc = self.settings.data.get("recorder", {})
        rc["repeat_count"] = int(self.rep_spin.value())
        rc["show_overlay"] = bool(self.overlay_chk.isChecked())
        rc["record_mouse"] = not bool(self.ignore_mouse_chk.isChecked())
        self.settings.data["recorder"] = rc
        self.settings.data["language"] = self.lang_combo.currentData()
        self.settings.data["theme"] = self.theme_combo.currentData()
        self.settings.data["updates"] = {
            **(self.settings.data.get("updates") or {}),
            "check_on_startup": bool(self.update_startup_chk.isChecked()),
        }
        self.settings.data["tray"] = {
            "minimize_to_tray": bool(self.min_to_tray_chk.isChecked()),
            "close_to_tray": bool(self.close_to_tray_chk.isChecked()),
        }

    def _on_save(self):
        self._collect_into_settings()
        self.settings.save()
        self.accept()


# ==============================================================
# Main Window
# ==============================================================
class MainWindow(QtWidgets.QMainWindow):
    # pynput iş parçacığından GUI iş parçacığına güvenli geçiş
    _uiCall = QtCore.Signal(object)
    THEME_BUTTON_COLORS: Dict[str, Dict[str, str]] = {
        "dark":   dict(base="#2d3033", hover="#35393d", press="#25282b", border="#454a50", text="#e5e7eb"),
        "light":  dict(base="#ffffff", hover="#eef2f6", press="#e3e7ec", border="#d2d7dc", text="#1f2328"),
        "nord":   dict(base="#3B4252", hover="#434C5E", press="#353C4A", border="#4C566A", text="#E5E9F0"),
        "purple": dict(base="#2c1a3d", hover="#37224c", press="#241632", border="#3b2750", text="#e3d7f2"),
        "default":dict(base="#404244", hover="#4a4d50", press="#343637", border="#55585c", text="#ffffff"),
    }

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            QtCore.Qt.WindowType.Window |
            QtCore.Qt.WindowType.FramelessWindowHint |
            QtCore.Qt.WindowType.WindowSystemMenuHint |
            QtCore.Qt.WindowType.WindowMinimizeButtonHint |
            QtCore.Qt.WindowType.WindowMaximizeButtonHint
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")

        self._app_icon = load_app_icon()
        if not self._app_icon.isNull():
            self.setWindowIcon(self._app_icon)
            QtWidgets.QApplication.instance().setWindowIcon(self._app_icon)
        QtCore.QTimer.singleShot(0, self._apply_windows_taskbar_icon)
        
        self.resize(1220, 780)

        # Çekirdek
        self.settings = SettingsManager()
        self.i18n = I18N(self.settings.data.get("language", "tr"))
        self.theme = ThemeManager()
        self.input_mgr = InputManager.instance()
        self.autoclicker = AutoClicker(self.input_mgr)
        self.overlay = RecordingOverlay(self.i18n)
        self.recorder = Recorder(self.input_mgr, self.overlay)
        self.replayer = Replayer()
        self.macro_manager = MacroManager(self.settings, self.input_mgr)
        self.macro_manager.reload_from_settings()
        self.text_macro_manager = TextMacroManager(self.settings, self.input_mgr)
        self.text_macro_manager.load_from_settings()
        self.profile_manager = ProfileManager()
        self.overlay.set_actions(self._on_rec_pause, self._on_rec_stop)
        self._uiCall.connect(lambda fn: fn())
        self.point_clicker = PointClicker()
        self.point_clicker.on_finished = lambda: self._uiCall.emit(self._on_point_clicker_finished)
        self.point_overlays = PointOverlayManager(self)
        self.point_overlays.pointMoved.connect(self._on_point_marker_moved)
        self.point_overlays.pointDeleteRequested.connect(self._point_delete_index)
        self._really_quit = False
        self._tray_hint_shown = False

        self._anim_buttons: List[AnimatedButton] = []
        self._manual_update_check = False

        self._build_ui()
        self._normalize_button_focus()
        self._apply_theme()
        self._register_bindings()
        self._load_from_settings()

        # Auto Update
        self._setup_updater()

        # Sistem tepsisi
        self._setup_tray()

        # Update kontrol kısayolu
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+U"), self, activated=self._manual_check_updates)

    # ---------- Updater ----------
    def _setup_updater(self):
        self.updater = AutoUpdater(GITHUB_OWNER, GITHUB_REPO, APP_VERSION, self)
        self.updater.updateCheckFinished.connect(self._on_update_check_finished)
        self.updater.downloadProgress.connect(self._on_download_progress)
        self.updater.downloadFinished.connect(self._on_download_finished)
        if self.settings.data.get("updates", {}).get("check_on_startup", True):
            self.updater.check_async()

    def _manual_check_updates(self):
        self._manual_update_check = True
        self.statusBar().showMessage("Güncelleme kontrol ediliyor...", 3000)
        self.updater.check_async()

    def _on_update_check_finished(self, info: dict):
        manual = self._manual_update_check
        self._manual_update_check = False

        if not info.get("ok"):
            error = info.get("error", "Bilinmeyen hata")
            if manual:
                QtWidgets.QMessageBox.warning(self, "Güncelleme Hatası", error)
            else:
                self.statusBar().showMessage(f"Güncelleme hatası: {error}", 5000)
            return
        if not info.get("has_update"):
            if manual:
                QtWidgets.QMessageBox.information(self, "Güncelleme", "Yeni bir güncelleme bulunamadı.")
            return

        latest = info.get("latest", "")
        changelog = info.get("changelog", "")
        assets = info.get("assets", [])
        release_url = info.get("release_url") or GITHUB_LATEST_RELEASE_URL

        msg = f"Yeni sürüm bulundu: {latest}\n\nDeğişiklikler:\n{changelog[:900]}{'...' if len(changelog) > 900 else ''}"
        mb = QtWidgets.QMessageBox(self)
        mb.setWindowTitle("Güncelleme Bulundu")
        mb.setIcon(QtWidgets.QMessageBox.Icon.Information)
        mb.setText(msg)
        btn_download = mb.addButton("İndir ve Kur", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        mb.addButton("Daha Sonra", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        mb.exec()

        if mb.clickedButton() is btn_download:
            if not assets:
                webbrowser.open(release_url)
                return
            asset = assets[0]
            url = asset.get("url")
            if not url:
                webbrowser.open(release_url)
                return
            # İndirme başlat
            tmp_dir = tempfile.mkdtemp(prefix="taxclicker_update_")
            filename = os.path.join(tmp_dir, asset.get("name") or "update.bin")
            self._prepare_download_dialog()
            self.updater.download_async(url, filename)

    def _prepare_download_dialog(self):
        self._dl_dialog = QtWidgets.QProgressDialog("Güncelleme indiriliyor...", None, 0, 100, self)
        self._dl_dialog.setWindowTitle("İndiriliyor")
        self._dl_dialog.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
        self._dl_dialog.setAutoClose(False)
        self._dl_dialog.setAutoReset(False)
        self._dl_dialog.setCancelButton(None)
        self._dl_dialog.show()

    def _cancel_download_placeholder(self):
        QtWidgets.QMessageBox.information(self, "İptal", "Bu örnek sürümde indirme iptali uygulanmadı.")

    def _on_download_progress(self, pct: int):
        if hasattr(self, "_dl_dialog"):
            self._dl_dialog.setValue(pct)

    def _on_download_finished(self, info: dict):
        if hasattr(self, "_dl_dialog"):
            self._dl_dialog.close()
        if not info.get("ok"):
            QtWidgets.QMessageBox.warning(self, "İndirme Hatası", info.get("error", "Bilinmeyen"))
            return

        downloaded_file = info.get("file")
        if not downloaded_file or not os.path.exists(downloaded_file):
            QtWidgets.QMessageBox.warning(self, "Hata", "İndirme dosyası bulunamadı.")
            return

        if getattr(sys, "frozen", False):
            self._apply_downloaded_update(downloaded_file)
        else:
            # Kaynak modunda sadece dosyayı göster
            QtWidgets.QMessageBox.information(
                self, "İndirildi",
                f"Güncelleme dosyası indirildi:\n{downloaded_file}\n\nKaynak modunda otomatik değişim yapılmaz."
            )

    def _apply_downloaded_update(self, downloaded_file: str):
        lower = downloaded_file.lower()
        if lower.endswith(".zip"):
            self._apply_zip_update(downloaded_file)
            return
        if lower.endswith(".exe"):
            self._apply_exe_update(downloaded_file)
            return

        QtWidgets.QMessageBox.information(
            self,
            "İndirildi",
            f"Güncelleme dosyası indirildi ancak otomatik kurulum desteklenmiyor:\n{downloaded_file}"
        )

    def _write_update_script(self, lines: List[str]) -> Optional[str]:
        script_path = os.path.join(tempfile.gettempdir(), f"taxclicker_update_{uuid.uuid4().hex}.cmd")
        try:
            with open(script_path, "w", encoding="utf-8", newline="\r\n") as f:
                f.write("\r\n".join(lines) + "\r\n")
            return script_path
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Güncelleme Hatası", f"Güncelleme script'i yazılamadı:\n{e}")
            return None

    def _run_update_script(self, lines: List[str], message: str):
        script_path = self._write_update_script(lines)
        if not script_path:
            return
        QtWidgets.QMessageBox.information(self, "Güncelleme", message)
        os.startfile(script_path)
        QtCore.QTimer.singleShot(300, self.close)

    def _find_release_payload_dir(self, extracted_root: str, exe_name: str) -> Optional[str]:
        direct_exe = os.path.join(extracted_root, exe_name)
        if os.path.exists(direct_exe):
            return extracted_root

        direct_internal = os.path.join(extracted_root, "_internal")
        if os.path.isdir(direct_internal):
            return extracted_root

        single_dirs = [
            os.path.join(extracted_root, name)
            for name in os.listdir(extracted_root)
            if os.path.isdir(os.path.join(extracted_root, name))
        ]
        if len(single_dirs) == 1:
            nested = self._find_release_payload_dir(single_dirs[0], exe_name)
            if nested:
                return nested

        exe_lower = exe_name.lower()
        for root, _dirs, files in os.walk(extracted_root):
            if any(f.lower() == exe_lower for f in files):
                return root
        return None

    def _apply_zip_update(self, zip_path: str):
        current_exe = sys.executable
        app_dir = os.path.dirname(current_exe)
        download_dir = os.path.dirname(zip_path)
        extract_dir = tempfile.mkdtemp(prefix="taxclicker_release_")

        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(extract_dir)
        except Exception as e:
            shutil.rmtree(extract_dir, ignore_errors=True)
            QtWidgets.QMessageBox.warning(self, "Güncelleme Hatası", f"Release paketi açılamadı:\n{e}")
            return

        payload_dir = self._find_release_payload_dir(extract_dir, os.path.basename(current_exe))
        if not payload_dir:
            shutil.rmtree(extract_dir, ignore_errors=True)
            QtWidgets.QMessageBox.warning(
                self,
                "Güncelleme Hatası",
                "İndirilen release paketinde uygulama dosyaları bulunamadı."
            )
            return

        lines = [
            "@echo off",
            "setlocal",
            "echo TaxClicker guncelleniyor...",
            "ping 127.0.0.1 -n 4 >nul",
            f'robocopy "{payload_dir}" "{app_dir}" /MIR /R:2 /W:1 /NFL /NDL /NJH /NJS /NP >nul',
            "set RC=%ERRORLEVEL%",
            "if %RC% GEQ 8 exit /b %RC%",
            f'start "" "{current_exe}"',
            f'rmdir /S /Q "{extract_dir}" >nul 2>&1',
            f'rmdir /S /Q "{download_dir}" >nul 2>&1',
            'del "%~f0"',
        ]
        self._run_update_script(
            lines,
            "Uygulama kapanacak, yeni sürüm kurulacak ve ardından yeniden başlatılacak."
        )

    def _apply_exe_update(self, new_exe_path: str):
        current_exe = sys.executable
        download_dir = os.path.dirname(new_exe_path)
        lines = [
            "@echo off",
            "setlocal",
            "echo TaxClicker guncelleniyor...",
            "ping 127.0.0.1 -n 4 >nul",
            f'copy /Y "{new_exe_path}" "{current_exe}" >nul',
            f'start "" "{current_exe}"',
            f'rmdir /S /Q "{download_dir}" >nul 2>&1',
            'del "%~f0"',
        ]
        self._run_update_script(
            lines,
            "Uygulama kapanacak, yeni sürüm uygulanacak ve yeniden başlatılacak."
        )

    # ---------- UI Build ----------
    def _build_ui(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        outer = QtWidgets.QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.title_bar = TitleBar(self, self._open_settings, self._panic_stop)
        outer.addWidget(self.title_bar)

        content_wrap = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(content_wrap)
        content_layout.setContentsMargins(8, 8, 8, 8)
        content_layout.setSpacing(6)
        outer.addWidget(content_wrap)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("mainTabs")
        content_layout.addWidget(self.tabs)

        self.tab_ac = self._tab_autoclicker()
        self.tabs.addTab(self.tab_ac, self.i18n.t("tab.autoclicker"))

        self.tab_points = self._tab_point_clicker()
        self.tabs.addTab(self.tab_points, self.i18n.t("tab.point_clicker"))

        self.tab_rec = self._tab_recorder()
        self.tabs.addTab(self.tab_rec, self.i18n.t("tab.recorder"))

        self.tab_macros = self._tab_macros()
        self.tabs.addTab(self.tab_macros, self.i18n.t("tab.macros"))

        self.tab_text_macros = self._tab_text_macros()
        self.tabs.addTab(self.tab_text_macros, self.i18n.t("tab.text_macros"))
        self.tabs.currentChanged.connect(self._clear_transient_focus)

        grip_row = QtWidgets.QHBoxLayout()
        grip_row.addStretch()
        self.size_grip = QtWidgets.QSizeGrip(self)
        grip_row.addWidget(self.size_grip)
        content_layout.addLayout(grip_row)

        self.statusBar().showMessage(self.i18n.t("status.ready"))

    def _reg_btn(self, b: AnimatedButton):
        self._anim_buttons.append(b)
        return b

    def _btn(self, text: str) -> AnimatedButton:
        return self._reg_btn(AnimatedButton(text))

    def _normalize_button_focus(self, root=None):
        root = root or self
        for button in root.findChildren(QtWidgets.QAbstractButton):
            button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
            if isinstance(button, QtWidgets.QPushButton):
                button.setAutoDefault(False)
                button.setDefault(False)
        if hasattr(self, "tabs"):
            self.tabs.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)

    def _clear_transient_focus(self, *_args):
        focused = QtWidgets.QApplication.focusWidget()
        if isinstance(focused, QtWidgets.QAbstractButton):
            focused.clearFocus()

    def _apply_windows_taskbar_icon(self):
        apply_windows_window_icon(self, app_icon_path())

    def _hbox(self, *ws):
        h = QtWidgets.QHBoxLayout()
        for w in ws: h.addWidget(w)
        h.addStretch()
        wrap = QtWidgets.QWidget(); wrap.setLayout(h)
        return wrap

    # ---------- Tabs ----------
    def _tab_autoclicker(self):
        s = self.settings.data.get("autoclicker", {})
        w = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(w)

        self.ac_status = QtWidgets.QLabel(self.i18n.t("ac.status_idle"))
        self.ac_unl = QtWidgets.QCheckBox(self.i18n.t("settings.unlimited_cps"))
        self.ac_unl.setChecked(bool(s.get("unlimited", False)))
        self.ac_unl.toggled.connect(lambda on: self.ac_cps.setEnabled(not on))

        self.ac_cps = QtWidgets.QDoubleSpinBox()
        self.ac_cps.setRange(0.1, 1000)
        self.ac_cps.setDecimals(1)
        self.ac_cps.setValue(float(s.get("cps", 10)))
        self.ac_cps.setEnabled(not bool(s.get("unlimited", False)))
        self.ac_cps.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.UpDownArrows)

        self.ac_button = QtWidgets.QComboBox()
        self.ac_button.addItem(self.i18n.t("mouse.left"), "left")
        self.ac_button.addItem(self.i18n.t("mouse.right"), "right")
        self.ac_button.addItem(self.i18n.t("mouse.middle"), "middle")
        button_idx = self.ac_button.findData(s.get("button", "left"))
        if button_idx >= 0:
            self.ac_button.setCurrentIndex(button_idx)

        self.ac_mode = QtWidgets.QComboBox()
        self.ac_mode.addItem(self.i18n.t("mode.toggle"), "toggle")
        self.ac_mode.addItem(self.i18n.t("mode.hold"), "hold")
        mode_idx = self.ac_mode.findData(s.get("mode", "toggle"))
        if mode_idx >= 0:
            self.ac_mode.setCurrentIndex(mode_idx)

        self.ac_click_behavior = QtWidgets.QComboBox()
        self.ac_click_behavior.addItem(self.i18n.t("click_behavior.repeat"), "repeat")
        self.ac_click_behavior.addItem(self.i18n.t("click_behavior.hold"), "hold")
        behavior_idx = self.ac_click_behavior.findData(s.get("click_behavior", "repeat"))
        if behavior_idx >= 0:
            self.ac_click_behavior.setCurrentIndex(behavior_idx)

        ac_bind = s.get("activation_binding") or {}
        self.ac_bind_lbl = QtWidgets.QLabel(ac_bind.get("label", self.i18n.t("settings.bind_not_set")))
        self.ac_bind_btn = self._btn(self.i18n.t("settings.set_activation_bind"))
        self.ac_bind_btn.clicked.connect(self._capture_ac_bind)

        self.ac_start_btn = self._btn(self.i18n.t("ac.start"))
        self.ac_stop_btn = self._btn(self.i18n.t("ac.stop"))
        self.ac_select_window_btn = self._btn(self.i18n.t("settings.select_window"))
        self.ac_start_btn.clicked.connect(self._manual_ac_start)
        self.ac_stop_btn.clicked.connect(self._manual_ac_stop)
        self.ac_select_window_btn.clicked.connect(self._select_target_window)

        self.ac_target_window_label = QtWidgets.QLabel(s.get("target_window", "") or self.i18n.t("settings.all_windows"))

        self.ac_unl.toggled.connect(lambda _v: self._persist_autoclicker_settings())
        self.ac_cps.valueChanged.connect(lambda _v: self._persist_autoclicker_settings())
        self.ac_button.currentIndexChanged.connect(lambda _v: self._persist_autoclicker_settings())
        self.ac_click_behavior.currentIndexChanged.connect(lambda _v: self._persist_autoclicker_settings())
        self.ac_mode.currentIndexChanged.connect(self._on_ac_mode_changed)

        f.addRow(self.i18n.t("ac.status"), self.ac_status)
        f.addRow(self.i18n.t("settings.unlimited_cps"), self.ac_unl)
        f.addRow(self.i18n.t("settings.cps"), self.ac_cps)
        f.addRow(self.i18n.t("settings.mouse_button"), self.ac_button)
        f.addRow(self.i18n.t("settings.click_behavior"), self.ac_click_behavior)
        f.addRow(self.i18n.t("settings.mode"), self.ac_mode)
        self.ac_jitter = QtWidgets.QSpinBox()
        self.ac_jitter.setRange(0, 10_000)
        self.ac_jitter.setSuffix(" ms")
        self.ac_jitter.setValue(int(s.get("jitter_ms", 0)))
        self.ac_jitter.setToolTip(self.i18n.t("common.random_tooltip"))
        self.ac_jitter.valueChanged.connect(lambda _v: self._persist_autoclicker_settings())
        f.addRow(self.i18n.t("common.random_delay"), self.ac_jitter)
        f.addRow(self.i18n.t("settings.target_window"), self._hbox(self.ac_target_window_label, self.ac_select_window_btn))
        f.addRow(self.i18n.t("settings.activation_binding"), self._hbox(self.ac_bind_lbl, self.ac_bind_btn))
        f.addRow("", self._hbox(self.ac_start_btn, self.ac_stop_btn))
        return w

    def _tab_recorder(self):
        s = self.settings.data.get("recorder", {})
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)

        ctrl = QtWidgets.QHBoxLayout()
        self.rec_start_btn = self._btn(self.i18n.t("rec.start"))
        self.rec_pause_btn = self._btn(self.i18n.t("rec.pause"))
        self.rec_stop_btn = self._btn(self.i18n.t("rec.stop"))
        self.play_btn = self._btn(self.i18n.t("rec.play"))
        self.repeats = QtWidgets.QSpinBox()
        self.repeats.setRange(1, 1_000_000)
        self.repeats.setValue(int(s.get("repeat_count", 1)))
        self.rec_ignore_mouse_chk = QtWidgets.QCheckBox(self.i18n.t("settings.ignore_mouse_recording"))
        self.rec_ignore_mouse_chk.setChecked(not bool(s.get("record_mouse", True)))
        self.rec_status = QtWidgets.QLabel(self.i18n.t("rec.status_idle"))

        for b in [self.rec_start_btn, self.rec_pause_btn, self.rec_stop_btn, self.play_btn]:
            ctrl.addWidget(b)
        ctrl.addWidget(QtWidgets.QLabel(self.i18n.t("settings.repeat_count")))
        ctrl.addWidget(self.repeats)
        self.rec_infinite_chk = QtWidgets.QCheckBox(self.i18n.t("rec.infinite"))
        self.rec_infinite_chk.setChecked(bool(s.get("infinite", False)))
        self.repeats.setEnabled(not self.rec_infinite_chk.isChecked())
        self.rec_infinite_chk.toggled.connect(lambda on: self.repeats.setEnabled(not on))
        self.rec_infinite_chk.toggled.connect(lambda _v: self._persist_recorder_options())
        self.rec_jitter = QtWidgets.QSpinBox()
        self.rec_jitter.setRange(0, 10_000)
        self.rec_jitter.setSuffix(" ms")
        self.rec_jitter.setValue(int(s.get("random_ms", 0)))
        self.rec_jitter.setToolTip(self.i18n.t("common.random_tooltip"))
        self.rec_jitter.valueChanged.connect(lambda _v: self._persist_recorder_options())
        ctrl.addWidget(self.rec_infinite_chk)
        ctrl.addWidget(QtWidgets.QLabel(self.i18n.t("common.random_delay")))
        ctrl.addWidget(self.rec_jitter)
        ctrl.addWidget(self.rec_ignore_mouse_chk)
        ctrl.addStretch()

        self.event_table = EventTable(self.i18n)
        self.event_table.eventsEdited.connect(self._on_events_edited)

        # Delay (ms) editing row
        edit_row = QtWidgets.QHBoxLayout()
        self.delay_ms_spin = QtWidgets.QSpinBox()
        self.delay_ms_spin.setRange(0, 3_600_000)
        self.delay_ms_spin.setSuffix(" ms")
        self.delay_ms_spin.setValue(int(s.get("default_delay_ms", 50)))
        self.btn_delay_selected = self._btn(self.i18n.t("rec.delay_apply_selected"))
        self.btn_delay_all = self._btn(self.i18n.t("rec.delay_apply_all"))
        self.btn_ev_delete = self._btn(self.i18n.t("rec.delete_selected"))
        self.btn_ev_strip_moves = self._btn(self.i18n.t("rec.strip_moves"))
        self.speed_spin = QtWidgets.QSpinBox()
        self.speed_spin.setRange(10, 1000)
        self.speed_spin.setSuffix(" %")
        self.speed_spin.setValue(int(s.get("speed_percent", 100)))
        self.speed_spin.setToolTip(self.i18n.t("rec.speed_tooltip"))
        edit_row.addWidget(QtWidgets.QLabel(self.i18n.t("rec.delay")))
        edit_row.addWidget(self.delay_ms_spin)
        for b in [self.btn_delay_selected, self.btn_delay_all, self.btn_ev_delete, self.btn_ev_strip_moves]:
            edit_row.addWidget(b)
        edit_row.addSpacing(12)
        edit_row.addWidget(QtWidgets.QLabel(self.i18n.t("rec.speed")))
        edit_row.addWidget(self.speed_spin)
        edit_row.addStretch()
        self.btn_delay_selected.clicked.connect(lambda: self._set_event_delays(selected_only=True))
        self.btn_delay_all.clicked.connect(lambda: self._set_event_delays(selected_only=False))
        self.btn_ev_delete.clicked.connect(self._delete_selected_events)
        self.btn_ev_strip_moves.clicked.connect(self._strip_mouse_moves)
        self.delay_ms_spin.valueChanged.connect(lambda _v: self._persist_recorder_options())
        self.speed_spin.valueChanged.connect(lambda _v: self._persist_recorder_options())

        self.profile_box = QtWidgets.QGroupBox(self.i18n.t("profile.section"))
        pb = QtWidgets.QVBoxLayout(self.profile_box)
        self.profile_list = QtWidgets.QListWidget()
        self.profile_list.addItems(self.profile_manager.list_profiles())
        prow = QtWidgets.QHBoxLayout()
        self.btn_prof_save = self._btn(self.i18n.t("profile.save"))
        self.btn_prof_load = self._btn(self.i18n.t("profile.load"))
        self.btn_prof_del = self._btn(self.i18n.t("profile.delete"))
        self.btn_prof_export = self._btn(self.i18n.t("profile.export"))
        self.btn_prof_import = self._btn(self.i18n.t("profile.import"))
        for b in [self.btn_prof_save, self.btn_prof_load, self.btn_prof_del, self.btn_prof_export, self.btn_prof_import]:
            prow.addWidget(b)
        prow.addStretch()
        pb.addWidget(self.profile_list)
        pb.addLayout(prow)

        # Connections
        self.rec_start_btn.clicked.connect(self._on_rec_start)
        self.rec_pause_btn.clicked.connect(self._on_rec_pause)
        self.rec_stop_btn.clicked.connect(self._on_rec_stop)
        self.play_btn.clicked.connect(self._on_play)
        self.repeats.valueChanged.connect(lambda _v: self._persist_recorder_options())
        self.rec_ignore_mouse_chk.toggled.connect(lambda _v: self._persist_recorder_options())

        self.btn_prof_save.clicked.connect(self._prof_save)
        self.btn_prof_load.clicked.connect(self._prof_load)
        self.btn_prof_del.clicked.connect(self._prof_delete)
        self.btn_prof_export.clicked.connect(self._prof_export)
        self.btn_prof_import.clicked.connect(self._prof_import)

        v.addLayout(ctrl)
        v.addWidget(self.rec_status)
        v.addLayout(edit_row)
        v.addWidget(self.event_table, 3)
        v.addWidget(self.profile_box, 1)
        return w

    def _persist_recorder_options(self):
        rc = self.settings.data.get("recorder", {})
        rc["repeat_count"] = int(self.repeats.value())
        rc["record_mouse"] = not bool(self.rec_ignore_mouse_chk.isChecked())
        if hasattr(self, "rec_jitter"):
            rc["infinite"] = bool(self.rec_infinite_chk.isChecked())
            rc["random_ms"] = int(self.rec_jitter.value())
        if hasattr(self, "delay_ms_spin"):
            rc["default_delay_ms"] = int(self.delay_ms_spin.value())
            rc["speed_percent"] = int(self.speed_spin.value())
        self.settings.data["recorder"] = rc
        self.settings.save()

    # ---- Event editing ----
    def _current_events(self) -> list:
        if self.recorder.events is None:
            self.recorder.events = []
        return self.recorder.events

    def _on_events_edited(self):
        self.statusBar().showMessage(self.i18n.t("rec.events_updated"), 1500)

    def _set_event_delays(self, selected_only: bool):
        events = self._current_events()
        if not events:
            self.statusBar().showMessage(self.i18n.t("rec.no_events"), 3000)
            return
        rows = self.event_table.selected_rows() if selected_only else list(range(len(events)))
        if not rows:
            self.statusBar().showMessage(self.i18n.t("rec.select_rows"), 3000)
            return
        sec = int(self.delay_ms_spin.value()) / 1000.0
        for r in rows:
            if 0 <= r < len(events):
                events[r]["t"] = sec
        self.event_table.load_events(events)
        self.statusBar().showMessage(self.i18n.t("rec.events_updated"), 2000)

    def _delete_selected_events(self):
        events = self._current_events()
        rows = self.event_table.selected_rows()
        if not rows:
            self.statusBar().showMessage(self.i18n.t("rec.select_rows"), 3000)
            return
        for r in reversed(rows):
            if 0 <= r < len(events):
                events.pop(r)
        self.event_table.load_events(events)
        self.statusBar().showMessage(self.i18n.t("rec.events_updated"), 2000)

    def _strip_mouse_moves(self):
        events = self._current_events()
        kept, carry = [], 0.0
        for ev in events:
            if ev.get("type") == "mouse" and ev.get("action") == "move":
                carry += float(ev.get("t", 0) or 0)  # keep total timing
                continue
            if carry:
                ev["t"] = float(ev.get("t", 0) or 0) + carry
                carry = 0.0
            kept.append(ev)
        events[:] = kept
        self.event_table.load_events(events)
        self.statusBar().showMessage(self.i18n.t("rec.events_updated"), 2000)

    def _tab_macros(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        self.macro_table = MacroTable(self.i18n)

        row = QtWidgets.QHBoxLayout()
        self.btn_macro_add = self._btn(self.i18n.t("macro.add"))
        self.btn_macro_edit = self._btn(self.i18n.t("macro.edit"))
        self.btn_macro_del = self._btn(self.i18n.t("macro.delete"))
        self.btn_macro_start = self._btn(self.i18n.t("macro.start"))
        self.btn_macro_stop = self._btn(self.i18n.t("macro.stop"))
        for b in [self.btn_macro_add, self.btn_macro_edit, self.btn_macro_del, self.btn_macro_start, self.btn_macro_stop]:
            row.addWidget(b)
        row.addStretch()

        self.btn_macro_add.clicked.connect(self._macro_add)
        self.btn_macro_edit.clicked.connect(self._macro_edit)
        self.btn_macro_del.clicked.connect(self._macro_delete)
        self.btn_macro_start.clicked.connect(self._macro_start)
        self.btn_macro_stop.clicked.connect(self._macro_stop)

        v.addLayout(row)
        v.addWidget(self.macro_table)
        return w

    def _tab_text_macros(self):
        """Yazı Makrosu sekmesi"""
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        
        # Table
        self.text_macro_table = QtWidgets.QTableWidget()
        self.text_macro_table.setColumnCount(3)
        self.text_macro_table.setHorizontalHeaderLabels([
            self.i18n.t("text_macro.column.name"),
            self.i18n.t("text_macro.column.text"),
            self.i18n.t("text_macro.column.binding"),
        ])
        self.text_macro_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.text_macro_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.text_macro_table.horizontalHeader().setStretchLastSection(True)
        
        # Buttons
        row = QtWidgets.QHBoxLayout()
        self.btn_tm_add = self._btn(self.i18n.t("text_macro.add"))
        self.btn_tm_edit = self._btn(self.i18n.t("text_macro.edit"))
        self.btn_tm_del = self._btn(self.i18n.t("text_macro.delete"))
        self.btn_tm_test = self._btn(self.i18n.t("text_macro.test"))
        
        for b in [self.btn_tm_add, self.btn_tm_edit, self.btn_tm_del, self.btn_tm_test]:
            row.addWidget(b)
        row.addStretch()
        
        # Connections
        self.btn_tm_add.clicked.connect(self._text_macro_add)
        self.btn_tm_edit.clicked.connect(self._text_macro_edit)
        self.btn_tm_del.clicked.connect(self._text_macro_delete)
        self.btn_tm_test.clicked.connect(self._text_macro_test)
        
        v.addLayout(row)
        v.addWidget(self.text_macro_table)
        
        # Bilgi
        self.text_macro_info = QtWidgets.QLabel(self.i18n.t("text_macro.info"))
        self.text_macro_info.setWordWrap(True)
        v.addWidget(self.text_macro_info)
        
        return w

    # ---------- Tema (İstek gereği patch) ----------
    def _apply_theme(self):
        theme_key = self.settings.data.get("theme", "dark")
        self.theme.apply(theme_key, self)
        self.overlay.apply_theme(theme_key)
        colors = self.THEME_BUTTON_COLORS.get(theme_key, self.THEME_BUTTON_COLORS["default"])
        for b in self._anim_buttons:
            b.set_theme_colors(colors["base"], colors["hover"], colors["press"], colors["border"], colors["text"])

        accent = colors["text"] if theme_key != "light" else "#34424f"
        settings_icon = recolor_svg_icon(resource_path("resources/icons/settings.svg"), accent, 20)
        panic_icon = recolor_svg_icon(resource_path("resources/icons/panic.svg"), "#d95c5c", 20)

        app_icon = self._app_icon if not self._app_icon.isNull() else recolor_svg_icon(
            resource_path("resources/icons/settings.svg"), accent, 24
        )
        self.title_bar.set_icons(settings_icon, panic_icon, app_icon)

        # TitleBar şeffaf; border eklemek istersen aşağıdaki satırı aç
        # self.title_bar.setStyleSheet(f"TitleBar {{ background:{colors['base']}; border-bottom:1px solid {colors['border']}; }}")

        self.statusBar().setStyleSheet(
            f"QStatusBar{{background:{colors['base']}; border-top:1px solid {colors['border']};}}"
        )

    # ---------- Binding Kayıt ----------
    def _register_bindings(self):
        self.input_mgr.clear_bindings()
        # Primary AutoClicker
        ac = self.settings.data.get("autoclicker", {})
        bd = ac.get("activation_binding")
        mode = ac.get("mode", "toggle")
        if bd and bd.get("code"):
            try:
                b = Binding.from_dict(bd)
                if mode == "toggle":
                    self.input_mgr.register_binding(b, on_press=lambda _b: self._toggle_primary_ac())
                else:
                    self.input_mgr.register_binding(
                        b,
                        on_press=lambda _b: self._primary_ac_hold_start(),
                        on_release=lambda _b: self._primary_ac_hold_stop()
                    )
            except Exception:
                pass

        # Recorder
        rc = self.settings.data.get("recorder", {})
        def reg(key, fn):
            info = rc.get(key)
            if info and info.get("code"):
                try:
                    self.input_mgr.register_binding(Binding.from_dict(info), on_press=lambda _b: fn())
                except Exception:
                    pass
        reg("hk_start", self._on_rec_start)
        reg("hk_pause", self._on_rec_pause)
        reg("hk_stop", self._on_rec_stop)
        reg("hk_play", self._on_play)
        reg("hk_panic", self._panic_stop)

        # Macros
        self.macro_manager.reload_from_settings()
        for m in self.macro_manager.list_macros():
            bind = m.get("activation_binding", {})
            if not bind or not bind.get("code"):
                continue
            try:
                b = Binding.from_dict(bind)
                if m.get("mode", "toggle") == "toggle":
                    self.input_mgr.register_binding(b, on_press=lambda _b, mid=m.get("id"): self._toggle_macro(mid))
                else:
                    self.input_mgr.register_binding(
                        b,
                        on_press=lambda _b, mid=m.get("id"): self.macro_manager.start_macro(mid),
                        on_release=lambda _b, mid=m.get("id"): self.macro_manager.stop_macro(mid)
                    )
            except Exception:
                pass

        # Çoklu nokta tıklayıcı
        pcb = (self.settings.data.get("point_clicker") or {}).get("binding") or {}
        if pcb.get("code"):
            try:
                self.input_mgr.register_binding(
                    Binding.from_dict(pcb), on_press=lambda _b: self._uiCall.emit(self._toggle_point_clicker)
                )
            except Exception:
                pass

        # Text Macros
        self.text_macro_manager.load_from_settings()
        for tm in self.text_macro_manager.list_macros():
            bind = tm.get("binding", {})
            if not bind or not bind.get("code"):
                continue
            try:
                b = Binding.from_dict(bind)
                self.input_mgr.register_binding(
                    b, 
                    on_press=lambda _b, tid=tm.get("id"): self.text_macro_manager.execute_macro(tid)
                )
            except Exception:
                pass

    # ---------- AutoClicker ----------
    def _current_ac_params(self):
        target = self.ac_target_window_label.text()
        if target == self.i18n.t("settings.all_windows"):
            target = None
        return {
            "unlimited": bool(self.ac_unl.isChecked()),
            "cps": float(self.ac_cps.value()),
            "button": self.ac_button.currentData(),
            "mode": self.ac_mode.currentData(),
            "click_behavior": self.ac_click_behavior.currentData(),
            "target_window": target or None,
            "jitter_ms": int(self.ac_jitter.value()),
        }

    def _persist_autoclicker_settings(self):
        ac = self.settings.data.get("autoclicker", {})
        ac.update({
            "unlimited": bool(self.ac_unl.isChecked()),
            "cps": float(self.ac_cps.value()),
            "button": self.ac_button.currentData(),
            "mode": self.ac_mode.currentData(),
            "click_behavior": self.ac_click_behavior.currentData(),
            "jitter_ms": int(self.ac_jitter.value()) if hasattr(self, "ac_jitter") else int(ac.get("jitter_ms", 0)),
            "target_window": "" if self.ac_target_window_label.text() == self.i18n.t("settings.all_windows")
                            else self.ac_target_window_label.text(),
        })
        self.settings.data["autoclicker"] = ac
        self.settings.save()

    def _on_ac_mode_changed(self, _index: int):
        self._persist_autoclicker_settings()
        self._register_bindings()

    def _select_target_window(self):
        """Açık pencerelerden birini seçmek için dialog göster."""
        try:
            import pygetwindow as gw
            windows = gw.getAllTitles()
            windows = [w for w in windows if w.strip()]
            if not windows:
                QtWidgets.QMessageBox.information(
                    self,
                    self.i18n.t("settings.window_picker_title"),
                    self.i18n.t("settings.no_window_found"),
                )
                return
            windows.insert(0, self.i18n.t("settings.all_windows"))
            item, ok = QtWidgets.QInputDialog.getItem(
                self,
                self.i18n.t("settings.window_picker_title"),
                self.i18n.t("settings.window_picker_label"),
                windows,
                0,
                False,
            )
            if ok and item:
                if item == self.i18n.t("settings.all_windows"):
                    self.ac_target_window_label.setText(self.i18n.t("settings.all_windows"))
                else:
                    self.ac_target_window_label.setText(item)
                self._persist_autoclicker_settings()
        except ImportError:
            QtWidgets.QMessageBox.warning(self, self.i18n.t("common.error"), "pygetwindow modülü yüklü değil.")

    def _manual_ac_start(self):
        self.autoclicker.configure(**self._current_ac_params())
        self.autoclicker.start()
        self.ac_status.setText(self.i18n.t("ac.status_running"))

    def _manual_ac_stop(self):
        self.autoclicker.stop()
        self.ac_status.setText(self.i18n.t("ac.status_idle"))

    def _capture_ac_bind(self):
        self.ac_bind_btn.setText(self.i18n.t("settings.listening"))
        self.ac_bind_btn.setEnabled(False)
        self.input_mgr.capture_next(lambda b: self._on_ac_bind_captured(b))

    def _on_ac_bind_captured(self, binding: Binding):
        ac = self.settings.data.get("autoclicker", {})
        ac["activation_binding"] = binding.to_dict()
        self.settings.data["autoclicker"] = ac
        self._persist_autoclicker_settings()
        self.ac_bind_btn.setText(self.i18n.t("settings.set_activation_bind"))
        self.ac_bind_btn.setEnabled(True)
        self.ac_bind_lbl.setText(binding.label)
        self._register_bindings()

    def _toggle_primary_ac(self):
        self.autoclicker.configure(**self._current_ac_params())
        if self.autoclicker.is_running:
            self.autoclicker.stop()
            self.ac_status.setText(self.i18n.t("ac.status_idle"))
        else:
            self.autoclicker.start()
            self.ac_status.setText(self.i18n.t("ac.status_running"))

    def _primary_ac_hold_start(self):
        self.autoclicker.configure(**self._current_ac_params())
        self.autoclicker.start()
        self.ac_status.setText(self.i18n.t("ac.status_running"))

    def _primary_ac_hold_stop(self):
        self.autoclicker.stop()
        self.ac_status.setText(self.i18n.t("ac.status_idle"))

    # ---------- Çoklu Nokta Tıklayıcı ----------
    def _pc_cfg(self) -> dict:
        pc = self.settings.data.setdefault("point_clicker", {})
        pc.setdefault("points", [])
        return pc

    def _tab_point_clicker(self):
        pc = self._pc_cfg()
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)

        info = QtWidgets.QLabel(self.i18n.t("pc.info"))
        info.setWordWrap(True)
        v.addWidget(info)

        row = QtWidgets.QHBoxLayout()
        self.pc_add_btn = self._btn(self.i18n.t("pc.add"))
        self.pc_add_cursor_btn = self._btn(self.i18n.t("pc.add_cursor"))
        self.pc_del_btn = self._btn(self.i18n.t("pc.delete"))
        self.pc_clear_btn = self._btn(self.i18n.t("pc.clear"))
        self.pc_show_chk = QtWidgets.QCheckBox(self.i18n.t("pc.show_points"))
        self.pc_show_chk.setChecked(bool(pc.get("show_points", True)))
        for b in [self.pc_add_btn, self.pc_add_cursor_btn, self.pc_del_btn, self.pc_clear_btn]:
            row.addWidget(b)
        row.addWidget(self.pc_show_chk)
        row.addStretch()
        v.addLayout(row)

        form = QtWidgets.QFormLayout()
        self.pc_mode = QtWidgets.QComboBox()
        self.pc_mode.addItem(self.i18n.t("pc.mode_independent"), "independent")
        self.pc_mode.addItem(self.i18n.t("pc.mode_sequence"), "sequence")
        idx = self.pc_mode.findData(pc.get("mode", "independent"))
        self.pc_mode.setCurrentIndex(max(0, idx))

        self.pc_interval = QtWidgets.QSpinBox()
        self.pc_interval.setRange(1, 3_600_000)
        self.pc_interval.setSuffix(" ms")
        self.pc_interval.setValue(int(pc.get("default_interval_ms", 100)))
        self.pc_interval_all_btn = self._btn(self.i18n.t("rec.delay_apply_all"))

        self.pc_button = QtWidgets.QComboBox()
        for key in ("left", "right", "middle"):
            self.pc_button.addItem(self.i18n.t(f"mouse.{key}"), key)
        self.pc_button.setCurrentIndex(max(0, self.pc_button.findData(pc.get("default_button", "left"))))

        self.pc_jitter = QtWidgets.QSpinBox()
        self.pc_jitter.setRange(0, 10_000)
        self.pc_jitter.setSuffix(" ms")
        self.pc_jitter.setValue(int(pc.get("jitter_ms", 0)))
        self.pc_jitter.setToolTip(self.i18n.t("common.random_tooltip"))

        self.pc_jitter_px = QtWidgets.QSpinBox()
        self.pc_jitter_px.setRange(0, 200)
        self.pc_jitter_px.setSuffix(" px")
        self.pc_jitter_px.setValue(int(pc.get("jitter_px", 0)))

        self.pc_cycles = QtWidgets.QSpinBox()
        self.pc_cycles.setRange(0, 1_000_000)
        self.pc_cycles.setSpecialValueText(self.i18n.t("pc.infinite"))
        self.pc_cycles.setValue(int(pc.get("cycles", 0)))

        bind = pc.get("binding") or {}
        self.pc_bind_lbl = QtWidgets.QLabel(bind.get("label") or self.i18n.t("settings.bind_not_set"))
        self.pc_bind_btn = self._btn(self.i18n.t("settings.set_activation_bind"))

        self.pc_status = QtWidgets.QLabel(self.i18n.t("ac.status_idle"))
        self.pc_start_btn = self._btn(self.i18n.t("ac.start"))
        self.pc_stop_btn = self._btn(self.i18n.t("ac.stop"))

        form.addRow(self.i18n.t("ac.status"), self.pc_status)
        form.addRow(self.i18n.t("settings.mode"), self.pc_mode)
        form.addRow(self.i18n.t("pc.default_interval"), self._hbox(self.pc_interval, self.pc_interval_all_btn))
        form.addRow(self.i18n.t("settings.mouse_button"), self.pc_button)
        form.addRow(self.i18n.t("common.random_delay"), self.pc_jitter)
        form.addRow(self.i18n.t("pc.jitter_px"), self.pc_jitter_px)
        form.addRow(self.i18n.t("pc.cycles"), self.pc_cycles)
        form.addRow(self.i18n.t("settings.activation_binding"), self._hbox(self.pc_bind_lbl, self.pc_bind_btn))
        form.addRow("", self._hbox(self.pc_start_btn, self.pc_stop_btn))
        v.addLayout(form)

        self.pc_table = QtWidgets.QTableWidget()
        self.pc_table.setColumnCount(6)
        self.pc_table.setHorizontalHeaderLabels([
            "#", "X", "Y", self.i18n.t("pc.interval"), self.i18n.t("settings.mouse_button"), self.i18n.t("pc.enabled"),
        ])
        self.pc_table.horizontalHeader().setStretchLastSection(True)
        self.pc_table.verticalHeader().setVisible(False)
        self.pc_table.setColumnWidth(0, 50)
        self.pc_table.setColumnWidth(4, 130)
        self.pc_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.pc_table.itemChanged.connect(self._on_pc_item_changed)
        v.addWidget(self.pc_table, 1)

        self.pc_add_btn.clicked.connect(self._point_add_center)
        self.pc_add_cursor_btn.clicked.connect(self._point_add_cursor_delayed)
        self.pc_del_btn.clicked.connect(self._point_delete_selected)
        self.pc_clear_btn.clicked.connect(self._point_clear)
        self.pc_show_chk.toggled.connect(self._on_pc_show_toggled)
        self.pc_interval_all_btn.clicked.connect(self._point_interval_all)
        self.pc_start_btn.clicked.connect(self._point_start)
        self.pc_stop_btn.clicked.connect(self._point_stop)
        self.pc_bind_btn.clicked.connect(self._capture_pc_bind)
        for sig in (self.pc_mode.currentIndexChanged, self.pc_interval.valueChanged, self.pc_button.currentIndexChanged,
                    self.pc_jitter.valueChanged, self.pc_jitter_px.valueChanged, self.pc_cycles.valueChanged):
            sig.connect(lambda *_a: self._persist_point_options())

        self._pc_loading = False
        self._reload_point_table()
        return w

    def _persist_point_options(self):
        pc = self._pc_cfg()
        pc.update({
            "mode": self.pc_mode.currentData(),
            "default_interval_ms": int(self.pc_interval.value()),
            "default_button": self.pc_button.currentData(),
            "jitter_ms": int(self.pc_jitter.value()),
            "jitter_px": int(self.pc_jitter_px.value()),
            "cycles": int(self.pc_cycles.value()),
            "show_points": bool(self.pc_show_chk.isChecked()),
        })
        self.settings.save()

    def _reload_point_table(self):
        pts = self._pc_cfg()["points"]
        self._pc_loading = True
        try:
            self.pc_table.setRowCount(len(pts))
            ro = QtCore.Qt.ItemFlag.ItemIsSelectable | QtCore.Qt.ItemFlag.ItemIsEnabled
            for r, p in enumerate(pts):
                num = QtWidgets.QTableWidgetItem(str(r + 1))
                num.setFlags(ro)
                num.setForeground(QtGui.QColor(PointOverlayManager.COLORS[r % len(PointOverlayManager.COLORS)]))
                self.pc_table.setItem(r, 0, num)
                self.pc_table.setItem(r, 1, QtWidgets.QTableWidgetItem(str(int(p.get("x", 0)))))
                self.pc_table.setItem(r, 2, QtWidgets.QTableWidgetItem(str(int(p.get("y", 0)))))
                self.pc_table.setItem(r, 3, QtWidgets.QTableWidgetItem(str(int(p.get("interval_ms", 100)))))
                combo = self.pc_table.cellWidget(r, 4)
                if not isinstance(combo, QtWidgets.QComboBox):
                    combo = QtWidgets.QComboBox()
                    for key in ("left", "right", "middle"):
                        combo.addItem(self.i18n.t(f"mouse.{key}"), key)
                    combo.currentIndexChanged.connect(lambda _i, row=r, cb=combo: self._on_pc_button_changed(row, cb))
                    self.pc_table.setCellWidget(r, 4, combo)
                combo.blockSignals(True)
                combo.setCurrentIndex(max(0, combo.findData(p.get("button", "left"))))
                combo.blockSignals(False)
                en = QtWidgets.QTableWidgetItem()
                en.setFlags(ro | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
                en.setCheckState(QtCore.Qt.CheckState.Checked if p.get("enabled", True) else QtCore.Qt.CheckState.Unchecked)
                self.pc_table.setItem(r, 5, en)
        finally:
            self._pc_loading = False
        self.point_overlays.set_visible(self.pc_show_chk.isChecked(), pts)

    def _on_pc_item_changed(self, item: QtWidgets.QTableWidgetItem):
        if self._pc_loading:
            return
        pts = self._pc_cfg()["points"]
        r, c = item.row(), item.column()
        if not (0 <= r < len(pts)):
            return
        if c == 5:
            pts[r]["enabled"] = item.checkState() == QtCore.Qt.CheckState.Checked
        elif c in (1, 2, 3):
            key = {1: "x", 2: "y", 3: "interval_ms"}[c]
            try:
                val = int(float(item.text().replace("ms", "").strip()))
                if key == "interval_ms":
                    val = max(1, val)
                pts[r][key] = val
            except ValueError:
                pass
        self.settings.save()
        self._reload_point_table()

    def _on_pc_button_changed(self, row: int, combo: QtWidgets.QComboBox):
        pts = self._pc_cfg()["points"]
        if 0 <= row < len(pts):
            pts[row]["button"] = combo.currentData()
            self.settings.save()

    def _on_point_marker_moved(self, index: int, x: int, y: int):
        pts = self._pc_cfg()["points"]
        if 0 <= index < len(pts):
            pts[index]["x"], pts[index]["y"] = x, y
            self.settings.save()
            self._reload_point_table()

    def _point_add(self, x: int, y: int):
        pts = self._pc_cfg()["points"]
        pts.append({
            "x": int(x), "y": int(y),
            "interval_ms": int(self.pc_interval.value()),
            "button": self.pc_button.currentData(),
            "enabled": True,
        })
        self.settings.save()
        if not self.pc_show_chk.isChecked():
            self.pc_show_chk.setChecked(True)
        self._reload_point_table()

    def _point_add_center(self):
        from ui.point_overlay import logical_to_physical
        screen = QtGui.QGuiApplication.screenAt(self.geometry().center()) or QtGui.QGuiApplication.primaryScreen()
        c = screen.availableGeometry().center()
        n = len(self._pc_cfg()["points"])
        off = QtCore.QPoint((n % 5) * 60 - 120, (n // 5 % 4) * 60 - 60)
        p = logical_to_physical(c + off)
        self._point_add(p.x(), p.y())

    def _point_add_cursor_delayed(self):
        self.statusBar().showMessage(self.i18n.t("pc.add_cursor_wait"), 3000)

        def grab():
            from pynput.mouse import Controller
            x, y = Controller().position
            self._point_add(int(x), int(y))
        QtCore.QTimer.singleShot(3000, grab)

    def _point_delete_index(self, index: int):
        if self.point_clicker.is_running:
            return
        pts = self._pc_cfg()["points"]
        if 0 <= index < len(pts):
            pts.pop(index)
            self.settings.save()
            self._reload_point_table()

    def _point_delete_selected(self):
        rows = sorted({i.row() for i in self.pc_table.selectionModel().selectedRows()}, reverse=True)
        if not rows and self.pc_table.currentRow() >= 0:
            rows = [self.pc_table.currentRow()]
        pts = self._pc_cfg()["points"]
        for r in rows:
            if 0 <= r < len(pts):
                pts.pop(r)
        self.settings.save()
        self._reload_point_table()

    def _point_clear(self):
        self._point_stop()
        self._pc_cfg()["points"] = []
        self.settings.save()
        self._reload_point_table()

    def _point_interval_all(self):
        for p in self._pc_cfg()["points"]:
            p["interval_ms"] = int(self.pc_interval.value())
        self.settings.save()
        self._reload_point_table()

    def _on_pc_show_toggled(self, on: bool):
        self._persist_point_options()
        self.point_overlays.set_visible(on, self._pc_cfg()["points"])

    def _point_start(self):
        pts = [p for p in self._pc_cfg()["points"] if p.get("enabled", True)]
        if not pts:
            self.statusBar().showMessage(self.i18n.t("pc.no_points"), 3000)
            return
        cycles = int(self.pc_cycles.value()) if self.pc_mode.currentData() == "sequence" else 0
        self.point_clicker.configure(
            pts, mode=self.pc_mode.currentData(), jitter_ms=int(self.pc_jitter.value()),
            jitter_px=int(self.pc_jitter_px.value()), cycles=cycles or None,
        )
        self.point_overlays.set_running(True)
        self.point_clicker.start()
        self.pc_status.setText(self.i18n.t("ac.status_running"))

    def _point_stop(self):
        self.point_clicker.stop()
        if QtCore.QThread.currentThread() is QtWidgets.QApplication.instance().thread():
            self._on_point_clicker_finished()
        else:
            self._uiCall.emit(self._on_point_clicker_finished)

    def _on_point_clicker_finished(self):
        if self.point_clicker.is_running:
            return
        self.point_overlays.set_running(False)
        self.pc_status.setText(self.i18n.t("ac.status_idle"))

    def _toggle_point_clicker(self):
        if self.point_clicker.is_running:
            self._point_stop()
        else:
            self._point_start()

    def _capture_pc_bind(self):
        self.pc_bind_btn.setText(self.i18n.t("settings.listening"))
        self.pc_bind_btn.setEnabled(False)
        self.input_mgr.capture_next(lambda b: self._uiCall.emit(lambda: self._on_pc_bind_captured(b)))

    def _on_pc_bind_captured(self, binding: Binding):
        self._pc_cfg()["binding"] = binding.to_dict()
        self.settings.save()
        self.pc_bind_btn.setText(self.i18n.t("settings.set_activation_bind"))
        self.pc_bind_btn.setEnabled(True)
        self.pc_bind_lbl.setText(binding.label)
        self._register_bindings()

    # ---------- Sistem Tepsisi ----------
    def _setup_tray(self):
        self.tray = None
        if not QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = self._app_icon if not self._app_icon.isNull() else self.windowIcon()
        self.tray = QtWidgets.QSystemTrayIcon(icon, self)
        self.tray.setToolTip(f"{APP_NAME} v{APP_VERSION}")
        menu = QtWidgets.QMenu(self)
        self._tray_show_act = menu.addAction(self.i18n.t("tray.show"), self._restore_from_tray)
        menu.addSeparator()
        self._tray_panic_act = menu.addAction(self.i18n.t("menu.panic_stop"), self._panic_stop)
        menu.addSeparator()
        self._tray_quit_act = menu.addAction(self.i18n.t("tray.quit"), self._quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _tray_cfg(self) -> dict:
        return self.settings.data.get("tray", {}) or {}

    def _on_tray_activated(self, reason):
        if reason in (QtWidgets.QSystemTrayIcon.ActivationReason.Trigger,
                      QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.isVisible() and not self.isMinimized():
                self._hide_to_tray()
            else:
                self._restore_from_tray()

    def _hide_to_tray(self):
        if not self.tray:
            self.showMinimized()
            return
        self.hide()
        if not self._tray_hint_shown:
            self._tray_hint_shown = True
            self.tray.showMessage(APP_NAME, self.i18n.t("tray.hint"), self._app_icon, 2500)

    def _restore_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit_app(self):
        self._really_quit = True
        self.close()

    def changeEvent(self, e: QtCore.QEvent):
        if (e.type() == QtCore.QEvent.Type.WindowStateChange and self.isMinimized()
                and self.tray and self._tray_cfg().get("minimize_to_tray", False)):
            QtCore.QTimer.singleShot(0, self._hide_to_tray)
        super().changeEvent(e)

    # ---------- Yedekleme ----------
    def _after_settings_restore(self):
        self._point_stop()
        self.settings.load()
        self.i18n.set_language(self.settings.data.get("language", "tr"))
        self._apply_theme()
        self.macro_manager.reload_from_settings()
        self.text_macro_manager.load_from_settings()
        self._register_bindings()
        self._load_from_settings()
        self.profile_list.clear()
        self.profile_list.addItems(self.profile_manager.list_profiles())
        self.statusBar().showMessage(self.i18n.t("backup.restore_ok"), 4000)

    # ---------- Recorder / Replayer ----------
    def _on_rec_start(self):
        if self.recorder.is_recording:
            return
        self._persist_recorder_options()
        if self.settings.data.get("recorder", {}).get("show_overlay", True):
            self.overlay.apply_theme(self.settings.data.get("theme", "dark"))
            self.overlay.show_overlay()
        ignore_rect = self.overlay.geometry()
        self.recorder.start_recording(
            ignore_region=ignore_rect,
            record_mouse=not bool(self.rec_ignore_mouse_chk.isChecked()),
        )
        self.rec_status.setText(self.i18n.t("rec.status_recording"))

    def _on_rec_pause(self):
        if not self.recorder.is_recording:
            return
        if self.recorder.is_paused:
            self.recorder.resume()
            self.rec_status.setText(self.i18n.t("rec.status_recording"))
        else:
            self.recorder.pause()
            self.rec_status.setText(self.i18n.t("rec.status_paused"))

    def _on_rec_stop(self):
        evs = self.recorder.stop_recording()
        self.rec_status.setText(self.i18n.t("rec.status_idle"))
        if evs is not None:
            self.event_table.load_events(evs)

    def _on_play(self):
        events = getattr(self.recorder, "events", []) or []
        if not events:
            self.statusBar().showMessage(self.i18n.t("rec.no_events"), 3000)
            return
        if self.rec_ignore_mouse_chk.isChecked():
            events = [ev for ev in events if ev.get("type") != "mouse"]
            if not events:
                self.statusBar().showMessage(self.i18n.t("rec.no_keyboard_events"), 3000)
                return
        count = None if self.rec_infinite_chk.isChecked() else int(self.repeats.value())
        panic = None
        rc = self.settings.data.get("recorder", {})
        if rc.get("hk_panic"):
            try:
                panic = Binding.from_dict(rc["hk_panic"])
            except Exception:
                panic = None
        speed = max(1, int(self.speed_spin.value())) / 100.0
        if speed != 1.0:
            events = [{**ev, "t": float(ev.get("t", 0) or 0) / speed} for ev in events]
        self.replayer.stop()
        self.replayer.play(events, repeat=count, panic_binding=panic, input_manager=self.input_mgr,
                          jitter_ms=int(self.rec_jitter.value()))

    def _panic_stop(self):
        for fn in [self.autoclicker.stop, self.recorder.stop_recording, self.replayer.stop, 
                   self.macro_manager.stop_all, self.text_macro_manager.stop_all, self._point_stop]:
            try: fn()
            except Exception: pass
        try: self.overlay.hide_overlay()
        except Exception: pass
        self.ac_status.setText(self.i18n.t("ac.status_idle"))
        self.rec_status.setText(self.i18n.t("rec.status_idle"))
        self.statusBar().showMessage(self.i18n.t("status.panic"), 3500)

    # ---------- Profiles ----------
    def _prof_save(self):
        if not self.recorder.events:
            self.statusBar().showMessage(self.i18n.t("profile.no_events"), 3000); return
        name, ok = QtWidgets.QInputDialog.getText(
            self,
            self.i18n.t("profile.name_title"),
            self.i18n.t("profile.name_label"),
        )
        if ok and name.strip():
            if self.profile_manager.save_profile(name.strip(), self.recorder.events):
                self.profile_list.clear()
                self.profile_list.addItems(self.profile_manager.list_profiles())
                self.statusBar().showMessage(self.i18n.t("profile.saved"), 2000)

    def _prof_load(self):
        it = self.profile_list.currentItem()
        if not it: return
        evs = self.profile_manager.load_profile(it.text())
        if evs:
            self.recorder.events = evs
            self.event_table.load_events(evs)
            self.statusBar().showMessage(self.i18n.t("profile.loaded"), 2000)

    def _prof_delete(self):
        it = self.profile_list.currentItem()
        if not it: return
        if self.profile_manager.delete_profile(it.text()):
            self.profile_list.clear()
            self.profile_list.addItems(self.profile_manager.list_profiles())
            self.statusBar().showMessage(self.i18n.t("profile.deleted"), 2000)

    MACRO_FILE_FILTERS = "TaxClicker JSON (*.json);;Macro Recorder (*.mcr)"

    def _prof_export(self):
        # Seçili profil varsa onu, yoksa ekrandaki mevcut kaydı dışa aktar
        it = self.profile_list.currentItem()
        if it:
            events = self.profile_manager.load_profile(it.text()) or []
            base_name = it.text()
        else:
            events = self._current_events()
            base_name = "macro"
        if not events:
            self.statusBar().showMessage(self.i18n.t("profile.no_events"), 3000)
            return
        fn, chosen = QtWidgets.QFileDialog.getSaveFileName(
            self,
            self.i18n.t("profile.export_title"),
            f"{base_name}.json",
            self.MACRO_FILE_FILTERS,
        )
        if not fn:
            return
        from pathlib import Path
        path = Path(fn)
        if "mcr" in (chosen or "") and path.suffix.lower() != ".mcr":
            path = path.with_suffix(".mcr")
        elif not path.suffix:
            path = path.with_suffix(".json")
        try:
            macro_io.export_file(path, events)
            ok = True
        except Exception as e:
            print("Export error:", e)
            ok = False
        self.statusBar().showMessage(
            self.i18n.t("profile.export_ok") if ok else self.i18n.t("profile.export_failed"),
            3000,
        )

    def _prof_import(self):
        fn, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            self.i18n.t("profile.import_title"),
            "",
            "Macro (*.json *.mcr *.txt);;" + self.MACRO_FILE_FILTERS + ";;* (*.*)",
        )
        if not fn:
            return
        from pathlib import Path
        path = Path(fn)
        try:
            events, skipped = macro_io.import_file(path)
        except Exception as e:
            print("Import error:", e)
            self.statusBar().showMessage(self.i18n.t("profile.import_failed"), 3000)
            return
        name = path.stem
        self.profile_manager.save_profile(name, events)
        self.profile_list.clear()
        self.profile_list.addItems(self.profile_manager.list_profiles())
        matches = self.profile_list.findItems(name, QtCore.Qt.MatchFlag.MatchExactly)
        if matches:
            self.profile_list.setCurrentItem(matches[0])
        self.recorder.events = events
        self.event_table.load_events(events)
        msg = self.i18n.t("profile.import_ok") + f" ({len(events)})"
        if skipped:
            msg += " - " + self.i18n.t("profile.import_skipped").format(n=skipped)
        self.statusBar().showMessage(msg, 5000)

    # ---------- Macros ----------
    def _reload_macro_table(self):
        self.macro_table.load_macros(self.macro_manager.list_macros())

    def _macro_add(self):
        dlg = MacroDialog(self.i18n, parent=self)
        if dlg.exec():
            data = dlg.get_data()
            if not data.get("id"):
                data["id"] = str(uuid.uuid4())
            self.macro_manager.add_macro(data)
            self._register_bindings()
            self._reload_macro_table()

    def _macro_edit(self):
        macros = self.macro_manager.list_macros()
        ids = self.macro_table.selected_macro_ids(macros)
        if len(ids) != 1:
            return
        mid = ids[0]
        existing = next((m for m in macros if m.get("id") == mid), None)
        if not existing:
            return
        dlg = MacroDialog(self.i18n, existing=existing, parent=self)
        if dlg.exec():
            new_cfg = dlg.get_data()
            self.macro_manager.update_macro(mid, new_cfg)
            self._register_bindings()
            self._reload_macro_table()

    def _macro_delete(self):
        macros = self.macro_manager.list_macros()
        ids = self.macro_table.selected_macro_ids(macros)
        if not ids:
            return
        # Sadece ilk seçili (SingleSelection modunda zaten 1)
        mid = ids[0]
        self.macro_manager.delete_macro(mid)
        self._register_bindings()
        self._reload_macro_table()

    def _macro_start(self):
        macros = self.macro_manager.list_macros()
        ids = self.macro_table.selected_macro_ids(macros)
        for mid in ids:
            self.macro_manager.start_macro(mid)

    def _macro_stop(self):
        macros = self.macro_manager.list_macros()
        ids = self.macro_table.selected_macro_ids(macros)
        for mid in ids:
            self.macro_manager.stop_macro(mid)

    def _toggle_macro(self, macro_id: str):
        runner = self.macro_manager._runners.get(macro_id)
        if not runner:
            return
        if runner.is_running:
            runner.stop()
        else:
            runner.configure_and_start()

    # ---------- Text Macros ----------
    def _reload_text_macro_table(self):
        """Yazı makrosu tablosunu yenile"""
        self.text_macro_table.setRowCount(0)
        for tm in self.text_macro_manager.list_macros():
            r = self.text_macro_table.rowCount()
            self.text_macro_table.insertRow(r)
            
            # Metin önizlemesi (ilk 50 karakter)
            text_preview = tm.get("text", "")
            if len(text_preview) > 50:
                text_preview = text_preview[:47] + "..."
            
            self.text_macro_table.setItem(r, 0, QtWidgets.QTableWidgetItem(tm.get("name", "")))
            self.text_macro_table.setItem(r, 1, QtWidgets.QTableWidgetItem(text_preview))
            self.text_macro_table.setItem(r, 2, QtWidgets.QTableWidgetItem(
                tm.get("binding", {}).get("label", "")
            ))

    def _text_macro_add(self):
        """Yeni yazı makrosu ekle"""
        dlg = TextMacroDialog(self.i18n, parent=self)
        if dlg.exec():
            import uuid
            data = dlg.get_data()
            data["id"] = str(uuid.uuid4())
            self.text_macro_manager.add_macro(data)
            self._register_bindings()
            self._reload_text_macro_table()

    def _text_macro_edit(self):
        """Yazı makrosunu düzenle"""
        row = self.text_macro_table.currentRow()
        if row < 0:
            return
        
        macros = self.text_macro_manager.list_macros()
        if row >= len(macros):
            return
        
        existing = macros[row]
        dlg = TextMacroDialog(self.i18n, existing=existing, parent=self)
        if dlg.exec():
            data = dlg.get_data()
            self.text_macro_manager.update_macro(existing["id"], data)
            self._register_bindings()
            self._reload_text_macro_table()

    def _text_macro_delete(self):
        """Yazı makrosunu sil"""
        row = self.text_macro_table.currentRow()
        if row < 0:
            return
        
        macros = self.text_macro_manager.list_macros()
        if row >= len(macros):
            return
        
        macro_id = macros[row]["id"]
        self.text_macro_manager.delete_macro(macro_id)
        self._register_bindings()
        self._reload_text_macro_table()

    def _text_macro_test(self):
        """Seçili yazı makrosunu test et"""
        row = self.text_macro_table.currentRow()
        if row < 0:
            return
        
        macros = self.text_macro_manager.list_macros()
        if row >= len(macros):
            return
        
        macro_id = macros[row]["id"]
        self.text_macro_manager.execute_macro(macro_id)
        self.statusBar().showMessage(self.i18n.t("text_macro.run_scheduled"), 2000)

    # ---------- Settings ----------
    def _open_settings(self):
        dlg = SettingsDialog(self.settings, self.i18n, self.theme, self)
        if dlg.exec():
            self.i18n.set_language(self.settings.data.get("language", "tr"))
            self._apply_theme()
            self.macro_manager.reload_from_settings()
            self._register_bindings()
            self._load_from_settings()
            self.statusBar().showMessage(self.i18n.t("status.settings_saved"), 3000)

    # ---------- Load State ----------
    def _load_from_settings(self):
        s = self.settings.data
        ac = s.get("autoclicker", {})
        self.ac_unl.setChecked(bool(ac.get("unlimited", False)))
        self.ac_cps.setValue(float(ac.get("cps", 10)))
        self.ac_cps.setEnabled(not bool(ac.get("unlimited", False)))
        ac_button_idx = self.ac_button.findData(ac.get("button", "left"))
        if ac_button_idx >= 0:
            self.ac_button.setCurrentIndex(ac_button_idx)
        ac_mode_idx = self.ac_mode.findData(ac.get("mode", "toggle"))
        if ac_mode_idx >= 0:
            self.ac_mode.setCurrentIndex(ac_mode_idx)
        ac_behavior_idx = self.ac_click_behavior.findData(ac.get("click_behavior", "repeat"))
        if ac_behavior_idx >= 0:
            self.ac_click_behavior.setCurrentIndex(ac_behavior_idx)
        target_window = ac.get("target_window", "")
        self.ac_target_window_label.setText(target_window if target_window else self.i18n.t("settings.all_windows"))
        self.ac_bind_lbl.setText((ac.get("activation_binding") or {}).get("label", self.i18n.t("settings.bind_not_set")))
        rc = s.get("recorder", {})
        self.repeats.setValue(int(rc.get("repeat_count", 1)))
        self.rec_ignore_mouse_chk.setChecked(not bool(rc.get("record_mouse", True)))
        self.rec_infinite_chk.setChecked(bool(rc.get("infinite", False)))
        self.rec_jitter.setValue(int(rc.get("random_ms", 0)))
        self.ac_jitter.setValue(int(ac.get("jitter_ms", 0)))
        pcb = (s.get("point_clicker") or {}).get("binding") or {}
        self.pc_bind_lbl.setText(pcb.get("label") or self.i18n.t("settings.bind_not_set"))
        self._reload_point_table()
        self._reload_macro_table()
        self._reload_text_macro_table()

    def closeEvent(self, e: QtGui.QCloseEvent):
        if not self._really_quit and self.tray and self._tray_cfg().get("close_to_tray", False):
            e.ignore()
            self._hide_to_tray()
            return
        try: self.point_overlays.close_all()
        except Exception: pass
        try:
            if self.tray: self.tray.hide()
        except Exception: pass
        try: self._panic_stop()
        except Exception: pass
        try: self.input_mgr.shutdown()
        except Exception: pass
        e.accept()
        QtCore.QTimer.singleShot(0, QtWidgets.QApplication.instance().quit)


# ==============================================================
# Entry
# ==============================================================
def main():
    set_windows_app_user_model_id(APP_USER_MODEL_ID)
    app = QtWidgets.QApplication(sys.argv)
    # Tepsiye küçültülünce / diyalog kapanınca uygulama kendiliğinden kapanmasın
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Taxperia")
    app.setApplicationDisplayName(APP_NAME)
    if hasattr(app, "setDesktopFileName"):
        app.setDesktopFileName(APP_USER_MODEL_ID)
    app_icon = load_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    mw = MainWindow()
    mw.show()
    mw._apply_windows_taskbar_icon()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
