import random
import threading
import time
from typing import List, Dict, Optional

from pynput.keyboard import Controller as KeyController, Key
from pynput.mouse import Controller as MouseController, Button

from core.input_manager import Binding

BUTTON_MAP = {
    "Button.left": Button.left,
    "Button.right": Button.right,
    "Button.middle": Button.middle,
    "Button.x1": Button.x1 if hasattr(Button, "x1") else Button.left,
    "Button.x2": Button.x2 if hasattr(Button, "x2") else Button.right,
}

class Replayer:
    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()
        self.keyboard = KeyController()
        self.mouse = MouseController()
        self._panic_binding: Optional[Binding] = None
        self._input_mgr = None
        self._jitter = 0.0

    def play(self, events: List[Dict], repeat: Optional[int] = 1, panic_binding: Optional[Binding] = None,
             input_manager=None, jitter_ms: int = 0):
        """repeat=None -> sonsuz döngü. jitter_ms -> her gecikmeye ±rastgele ms."""
        self.stop()
        self._jitter = max(0, int(jitter_ms or 0)) / 1000.0
        self._stop_flag.clear()
        self._panic_binding = panic_binding
        self._input_mgr = input_manager
        if panic_binding and input_manager:
            input_manager.register_binding(panic_binding, on_press=lambda _: self.stop())
        self._thread = threading.Thread(target=self._run, args=(events, repeat), daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_flag.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    @property
    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and not self._stop_flag.is_set())

    def _sleep(self, dt: float):
        # Durdurma isteğine hızlı tepki vermek için bekleme
        self._stop_flag.wait(dt)

    def _run(self, events: List[Dict], repeat: Optional[int]):
        try:
            i = 0
            while repeat is None or i < repeat:
                i += 1
                for ev in events:
                    if self._stop_flag.is_set():
                        return
                    dt = float(ev.get("t", 0) or 0)
                    if self._jitter:
                        dt = max(0.0, dt + random.uniform(-self._jitter, self._jitter))
                    if dt > 0:
                        self._sleep(dt)
                        if self._stop_flag.is_set():
                            return
                    t = ev.get("type")
                    action = ev.get("action")
                    if t == "key":
                        code = ev.get("code")
                        self._do_key(action, code)
                    elif t == "mouse":
                        act = ev.get("action")
                        if act == "move":
                            pos = ev.get("pos")
                            if pos:
                                self.mouse.position = tuple(pos)
                        elif act == "scroll":
                            dx, dy = ev.get("delta", (0, 0))
                            self.mouse.scroll(dx, dy)
                        else:
                            code = ev.get("code")
                            pos = ev.get("pos")
                            if pos:
                                self.mouse.position = tuple(pos)
                            self._do_mouse(act, code)
        finally:
            # Clean up panic binding
            pass

    def _do_key(self, action: str, code: str):
        try:
            if code.startswith("Key."):
                name = code.split(".", 1)[1]
                key_obj = getattr(Key, name, None)
                if key_obj is None:
                    return
                if action == "press":
                    self.keyboard.press(key_obj)
                else:
                    self.keyboard.release(key_obj)
            else:
                # character
                if action == "press":
                    self.keyboard.press(code)
                else:
                    self.keyboard.release(code)
        except Exception:
            pass

    def _do_mouse(self, action: str, code: str):
        btn = BUTTON_MAP.get(code)
        if not btn:
            return
        try:
            if action == "press":
                self.mouse.press(btn)
            elif action == "release":
                self.mouse.release(btn)
        except Exception:
            pass