import time
from typing import Optional, List, Dict, Tuple

from pynput import keyboard, mouse
from PySide6 import QtCore

from core.input_manager import normalize_key, normalize_button

class Recorder(QtCore.QObject):
    updated = QtCore.Signal()

    def __init__(self, input_manager, overlay):
        super().__init__()
        self.input_manager = input_manager
        self.overlay = overlay
        self.events: List[Dict] = []
        self._k_listener = None
        self._m_listener = None
        self._t0 = 0.0
        self._last_t = 0.0
        self.is_recording = False
        self.is_paused = False
        self.record_mouse = True
        self._ignore_region = None  # QtCore.QRect

    def start_recording(self, ignore_region=None, record_mouse=True):
        if self.is_recording:
            return
        self.events = []
        self._ignore_region = ignore_region
        self.record_mouse = bool(record_mouse)
        self._t0 = time.perf_counter()
        self._last_t = self._t0
        self.is_recording = True
        self.is_paused = False
        self.overlay.clear_log()
        self.overlay.log(self.overlay.i18n.t("overlay.recording_started"))

        self._k_listener = keyboard.Listener(on_press=self._on_key_press, on_release=self._on_key_release)
        self._k_listener.start()
        self._m_listener = None
        if self.record_mouse:
            self._m_listener = mouse.Listener(on_click=self._on_click, on_scroll=self._on_scroll, on_move=self._on_move)
            self._m_listener.start()

    def pause(self):
        self.is_paused = True
        self.overlay.log(self.overlay.i18n.t("overlay.paused"))

    def resume(self):
        self.is_paused = False
        self._last_t = time.perf_counter()
        self.overlay.log(self.overlay.i18n.t("overlay.resumed"))

    def stop_recording(self):
        if not self.is_recording:
            return None
        self.is_recording = False
        try:
            if self._k_listener:
                self._k_listener.stop()
            if self._m_listener:
                self._m_listener.stop()
        except Exception:
            pass
        self.overlay.log(self.overlay.i18n.t("overlay.stopped"))
        self.overlay.hide_overlay()
        return self.events

    def _elapsed(self):
        now = time.perf_counter()
        dt = now - self._last_t
        self._last_t = now
        return dt

    def _in_ignore_region(self, x, y):
        if not self._ignore_region:
            return False
        r = self._ignore_region
        return r.x() <= x <= r.x() + r.width() and r.y() <= y <= r.y() + r.height()

    # Keyboard handlers
    def _on_key_press(self, key):
        if not self.is_recording or self.is_paused:
            return
        dt = self._elapsed()
        code = normalize_key(key)
        ev = {"type": "key", "action": "press", "code": code, "t": dt, "detail": ""}
        self.events.append(ev)
        self.overlay.log(f"+ {code}")

    def _on_key_release(self, key):
        if not self.is_recording or self.is_paused:
            return
        dt = self._elapsed()
        code = normalize_key(key)
        ev = {"type": "key", "action": "release", "code": code, "t": dt, "detail": ""}
        self.events.append(ev)
        self.overlay.log(f"- {code}")

    # Mouse handlers
    def _on_click(self, x, y, button, pressed):
        if not self.is_recording or self.is_paused or not self.record_mouse:
            return
        if self._in_ignore_region(x, y):
            return
        dt = self._elapsed()
        code = normalize_button(button)
        ev = {"type": "mouse", "action": "press" if pressed else "release", "code": code, "pos": (x, y), "t": dt, "detail": ""}
        self.events.append(ev)
        self.overlay.log(f"{'+' if pressed else '-'} {code} @ {x},{y}")

    def _on_scroll(self, x, y, dx, dy):
        if not self.is_recording or self.is_paused or not self.record_mouse:
            return
        if self._in_ignore_region(x, y):
            return
        dt = self._elapsed()
        ev = {"type": "mouse", "action": "scroll", "code": "wheel", "pos": (x, y), "delta": (dx, dy), "t": dt, "detail": f"{dx},{dy}"}
        self.events.append(ev)
        self.overlay.log(f"scroll {dx},{dy} @ {x},{y}")

    def _on_move(self, x, y):
        if not self.is_recording or self.is_paused or not self.record_mouse:
            return
        if self._in_ignore_region(x, y):
            return
        dt = self._elapsed()
        ev = {"type": "mouse", "action": "move", "pos": (x, y), "t": dt, "detail": ""}
        self.events.append(ev)
        # To reduce spam, we can skip logging every move. Uncomment to show.
        # self.overlay.log(f"move @ {x},{y}")
