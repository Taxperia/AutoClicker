import random
import threading
import time
from typing import Optional

from pynput.mouse import Controller as MouseController, Button

try:
    import pygetwindow as gw
    _PYGETWINDOW_OK = True
except ImportError:
    _PYGETWINDOW_OK = False

BUTTON_MAP = {
    "left": Button.left,
    "right": Button.right,
    "middle": Button.middle,
}

class AutoClicker:
    def __init__(self, input_manager):
        self.input_manager = input_manager
        self._thread: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()
        self._lock = threading.Lock()
        self.is_running = False
        # config
        self.unlimited = False
        self.cps = 10.0
        self.button = "left"
        self.mode = "toggle"
        self.click_behavior = "repeat"
        self.target_window = None  # Hedef pencere adı (None = masaüstü)
        self.jitter_ms = 0  # her aralığa ±rastgele ms
        self.mouse = MouseController()

    def configure(
        self,
        unlimited: bool,
        cps: float,
        button: str,
        mode: str,
        target_window: Optional[str] = None,
        click_behavior: str = "repeat",
        jitter_ms: int = 0,
    ):
        with self._lock:
            self.unlimited = unlimited
            self.cps = max(0.0, cps)
            self.button = button if button in BUTTON_MAP else "left"
            self.mode = mode
            self.click_behavior = click_behavior if click_behavior in {"repeat", "hold"} else "repeat"
            self.target_window = target_window
            self.jitter_ms = max(0, int(jitter_ms or 0))

    def start(self):
        if self.is_running:
            return
        self._stop_flag.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.is_running = True
        self._thread.start()

    def stop(self):
        if not self.is_running:
            return
        self._stop_flag.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self.is_running = False

    def _is_target_window_active(self) -> bool:
        """Hedef pencere aktif mi kontrol et. None ise her zaman True döner."""
        if not self.target_window:
            return True
        if not _PYGETWINDOW_OK:
            return True  # Lib yoksa her durumda çalış
        try:
            active = gw.getActiveWindow()
            if active and self.target_window.lower() in active.title.lower():
                return True
        except Exception:
            pass
        return False

    def _run(self):
        btn = BUTTON_MAP.get(self.button, Button.left)
        hold_pressed = False
        try:
            if self.click_behavior == "hold":
                while not self._stop_flag.is_set():
                    if self._is_target_window_active():
                        if not hold_pressed:
                            self.mouse.press(btn)
                            hold_pressed = True
                    elif hold_pressed:
                        self.mouse.release(btn)
                        hold_pressed = False
                    time.sleep(0.01)
                return

            if self.unlimited:
                # Minimal sleep to keep UI responsive
                while not self._stop_flag.is_set():
                    if self._is_target_window_active():
                        self.mouse.press(btn)
                        self.mouse.release(btn)
                    # tiny yield
                    time.sleep(0.001)
            else:
                interval = 1.0 / self.cps if self.cps > 0 else 0.1
                next_t = time.perf_counter()
                while not self._stop_flag.is_set():
                    now = time.perf_counter()
                    if now >= next_t:
                        if self._is_target_window_active():
                            self.mouse.press(btn)
                            self.mouse.release(btn)
                        j = self.jitter_ms / 1000.0
                        next_t += max(0.001, interval + (random.uniform(-j, j) if j else 0.0))
                    else:
                        time.sleep(min(0.001, next_t - now))
        finally:
            if hold_pressed:
                try:
                    self.mouse.release(btn)
                except Exception:
                    pass
