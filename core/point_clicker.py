"""Çoklu nokta tıklayıcı (mobil 'multi target' auto clicker benzeri).

Her nokta: {"x": int, "y": int, "interval_ms": int, "button": "left"|"right"|"middle", "enabled": bool}
x/y fiziksel ekran pikseli (pynput koordinatı).

Modlar:
  * "independent": her nokta kendi aralığıyla, birbirinden bağımsız tıklar.
  * "sequence":    noktalar sırayla tıklanır; her tıklamadan sonra o noktanın aralığı kadar beklenir.
"""
import random
import threading
import time
from typing import Callable, Dict, List, Optional

from pynput.mouse import Button, Controller as MouseController

BUTTON_MAP = {"left": Button.left, "right": Button.right, "middle": Button.middle}


class PointClicker:
    def __init__(self):
        self.mouse = MouseController()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.points: List[Dict] = []
        self.mode = "independent"
        self.jitter_ms = 0
        self.jitter_px = 0
        self.cycles: Optional[int] = None  # None = sonsuz (sequence modunda tur sayısı)
        self.on_finished: Optional[Callable[[], None]] = None

    @property
    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def configure(self, points: List[Dict], mode: str = "independent", jitter_ms: int = 0,
                  jitter_px: int = 0, cycles: Optional[int] = None):
        self.points = [dict(p) for p in points if p.get("enabled", True)]
        self.mode = mode if mode in ("independent", "sequence") else "independent"
        self.jitter_ms = max(0, int(jitter_ms or 0))
        self.jitter_px = max(0, int(jitter_px or 0))
        self.cycles = cycles if (cycles and cycles > 0) else None

    def start(self):
        if self.is_running or not self.points:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(timeout=1.0)

    # ------------------------------------------------------------------
    def _interval(self, p: Dict) -> float:
        base = max(1, int(p.get("interval_ms", 100))) / 1000.0
        if self.jitter_ms:
            j = self.jitter_ms / 1000.0
            base += random.uniform(-j, j)
        return max(0.001, base)

    def _click(self, p: Dict):
        x, y = int(p.get("x", 0)), int(p.get("y", 0))
        if self.jitter_px:
            x += random.randint(-self.jitter_px, self.jitter_px)
            y += random.randint(-self.jitter_px, self.jitter_px)
        btn = BUTTON_MAP.get(p.get("button", "left"), Button.left)
        try:
            self.mouse.position = (x, y)
            self.mouse.press(btn)
            self.mouse.release(btn)
        except Exception:
            pass

    def _run(self):
        try:
            if self.mode == "sequence":
                done = 0
                while not self._stop.is_set() and (self.cycles is None or done < self.cycles):
                    for p in self.points:
                        if self._stop.is_set():
                            return
                        self._click(p)
                        if self._stop.wait(self._interval(p)):
                            return
                    done += 1
            else:
                now = time.perf_counter()
                due = [now + i * 0.005 for i in range(len(self.points))]  # aynı anda başlamasınlar
                while not self._stop.is_set():
                    i = min(range(len(due)), key=due.__getitem__)
                    wait = due[i] - time.perf_counter()
                    if wait > 0 and self._stop.wait(wait):
                        return
                    self._click(self.points[i])
                    due[i] = max(due[i] + self._interval(self.points[i]), time.perf_counter())
        finally:
            cb = self.on_finished
            if cb:
                try:
                    cb()
                except Exception:
                    pass
