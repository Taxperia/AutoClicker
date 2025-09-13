import threading
import time
from typing import List, Dict, Optional
from pynput.mouse import Controller as MouseController, Button

BUTTON_MAP = {
    "left": Button.left,
    "right": Button.right,
    "middle": Button.middle
}

class PatternClicker:
    def __init__(self):
        self.pattern: List[Dict] = []
        self.loop = True
        self.repeat_count = 1
        self.button = "left"
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.mouse = MouseController()

    def configure(self, pattern: List[Dict], button: str = "left", loop=True, repeat=1):
        self.pattern = pattern
        self.button = button if button in BUTTON_MAP else "left"
        self.loop = loop
        self.repeat_count = max(1, repeat)

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def _run(self):
        btn = BUTTON_MAP.get(self.button, Button.left)
        cycles = self.repeat_count if not self.loop else 10**12  # "sonsuz" gibi
        try:
            for _ in range(cycles):
                for step in self.pattern:
                    if self._stop.is_set():
                        return
                    x = step.get("x")
                    y = step.get("y")
                    delay = float(step.get("delay", 0.05))
                    if x is not None and y is not None:
                        self.mouse.position = (int(x), int(y))
                        self.mouse.press(btn)
                        self.mouse.release(btn)
                    time.sleep(delay)
        except Exception:
            pass