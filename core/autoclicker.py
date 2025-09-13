import threading
import time
from typing import Optional

from pynput.mouse import Controller as MouseController, Button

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
        self.mouse = MouseController()

    def configure(self, unlimited: bool, cps: float, button: str, mode: str):
        with self._lock:
            self.unlimited = unlimited
            self.cps = max(0.0, cps)
            self.button = button if button in BUTTON_MAP else "left"
            self.mode = mode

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

    def _run(self):
        btn = BUTTON_MAP.get(self.button, Button.left)
        if self.unlimited:
            # Minimal sleep to keep UI responsive
            while not self._stop_flag.is_set():
                self.mouse.press(btn)
                self.mouse.release(btn)
                # tiny yield
                time.sleep(0)
        else:
            interval = 1.0 / self.cps if self.cps > 0 else 0.1
            next_t = time.perf_counter()
            while not self._stop_flag.is_set():
                now = time.perf_counter()
                if now >= next_t:
                    self.mouse.press(btn)
                    self.mouse.release(btn)
                    next_t += interval
                else:
                    time.sleep(min(0.001, next_t - now))