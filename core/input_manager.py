from __future__ import annotations
from typing import Callable, Optional, Dict, Any, List, Set
from dataclasses import dataclass, field
from threading import Lock, Timer

from pynput import keyboard as kb, mouse as ms

MODIFIER_KEYS = {
    "Key.ctrl", "Key.ctrl_l", "Key.ctrl_r",
    "Key.alt", "Key.alt_l", "Key.alt_r",
    "Key.shift", "Key.shift_l", "Key.shift_r",
    "Key.cmd", "Key.cmd_l", "Key.cmd_r",
    "Key.alt_gr"
}

def is_modifier(code: str) -> bool:
    return code in MODIFIER_KEYS

@dataclass
class Binding:
    kind: str
    code: str
    label: str
    modifiers: List[str] = field(default_factory=list)

    def matches_key_press(self, key_code: str, pressed_mods: Set[str]) -> bool:
        if not self.kind.startswith("keyboard"):
            return False
        if self.modifiers:
            if not set(self.modifiers).issubset(pressed_mods):
                return False
            return key_code == self.code
        return key_code == self.code

    def matches_mouse(self, button_code: str) -> bool:
        return self.kind == "mouse" and self.code == button_code

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "code": self.code,
            "label": self.label,
            "modifiers": self.modifiers
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Binding":
        return Binding(
            kind=d.get("kind", "keyboard"),
            code=d.get("code", ""),
            label=d.get("label", d.get("code", "")),
            modifiers=d.get("modifiers", [])
        )

def normalize_button(btn) -> str:
    try:
        if isinstance(btn, ms.Button):
            return f"Button.{btn.name}"
        return str(btn)
    except Exception:
        return str(btn)

def _key_to_vk_letter(key) -> Optional[str]:
    vk = getattr(key, "vk", None)
    if vk is None:
        return None
    if 65 <= vk <= 90:
        return chr(vk).lower()
    if 48 <= vk <= 57:
        return chr(vk)
    return None

def normalize_key_for_capture(key) -> str:
    try:
        if isinstance(key, kb.Key):
            return f"Key.{key.name}"
        ch = getattr(key, "char", None)
        if ch:
            return ch.lower()
        vk_letter = _key_to_vk_letter(key)
        if vk_letter:
            return vk_letter
        return str(key)
    except Exception:
        return str(key)

def normalize_key_runtime(key) -> str:
    return normalize_key_for_capture(key)

# Backward compatibility alias (Recorder eski importları için)
def normalize_key(key):
    return normalize_key_runtime(key)

class InputManager:
    _instance: Optional["InputManager"] = None

    @staticmethod
    def instance() -> "InputManager":
        if InputManager._instance is None:
            InputManager._instance = InputManager()
        return InputManager._instance

    def __init__(self):
        self._bindings: List[Dict[str, Any]] = []
        self._bindings_lock = Lock()

        self._capture_callback: Optional[Callable[[Binding], None]] = None
        self._capture_modifiers: Set[str] = set()
        self._capture_timer: Optional[Timer] = None
        self._capture_active = False
        self._capture_finished = False

        self._pressed_modifiers: Set[str] = set()

        self._key_listener = kb.Listener(on_press=self._on_key_press, on_release=self._on_key_release)
        self._mouse_listener = ms.Listener(on_click=self._on_click)
        self._key_listener.start()
        self._mouse_listener.start()

    def register_binding(self, binding: Binding,
                         on_press: Optional[Callable[[Binding], None]] = None,
                         on_release: Optional[Callable[[Binding], None]] = None):
        with self._bindings_lock:
            self._bindings.append({"binding": binding, "on_press": on_press, "on_release": on_release})

    def clear_bindings(self):
        with self._bindings_lock:
            self._bindings.clear()

    def capture_next(self, callback: Callable[[Binding], None]):
        self._capture_callback = callback
        self._capture_modifiers.clear()
        self._capture_active = True
        self._capture_finished = False
        if self._capture_timer:
            self._capture_timer.cancel()
            self._capture_timer = None

    def shutdown(self):
        try:
            self._key_listener.stop()
            self._mouse_listener.stop()
        except Exception:
            pass

    def _pretty(self, code: str) -> str:
        if code.startswith("Key."):
            nm = code[4:]
            mapping = {
                "ctrl_l": "Ctrl", "ctrl_r": "Ctrl", "ctrl": "Ctrl",
                "alt_l": "Alt", "alt_r": "Alt", "alt_gr": "AltGr", "alt": "Alt",
                "shift_l": "Shift", "shift_r": "Shift", "shift": "Shift",
                "cmd_l": "Win", "cmd_r": "Win", "cmd": "Win"
            }
            return mapping.get(nm, nm.capitalize())
        if len(code) == 1:
            return code.upper()
        return code

    def _finalize_capture_combo(self, main_code: str):
        if not self._capture_active or self._capture_finished:
            return
        mods = sorted(self._capture_modifiers)
        label_parts = [self._pretty(m) for m in mods]
        if main_code and (not mods or main_code not in mods):
            label_parts.append(self._pretty(main_code))
        label = " + ".join(label_parts) if label_parts else self._pretty(main_code)
        kind = "keyboard_combo" if mods and (main_code not in mods) else "keyboard"
        b = Binding(kind=kind, code=main_code, label=label, modifiers=mods if main_code not in mods else [])
        cb = self._capture_callback
        self._capture_callback = None
        self._capture_active = False
        self._capture_finished = True
        if cb:
            try: cb(b)
            except Exception: pass

    def _finalize_capture_mouse(self, code: str):
        if not self._capture_active or self._capture_finished:
            return
        b = Binding(kind="mouse", code=code, label=code.replace("Button.", "").capitalize())
        cb = self._capture_callback
        self._capture_callback = None
        self._capture_active = False
        self._capture_finished = True
        if cb:
            try: cb(b)
            except Exception: pass

    def _timeout_finalize_modifiers_only(self):
        if self._capture_active and not self._capture_finished and self._capture_modifiers:
            mods = sorted(self._capture_modifiers)
            main = mods[-1]
            rest = mods[:-1]
            self._capture_modifiers = set(rest)
            self._finalize_capture_combo(main_code=main)

    # Listeners
    def _on_key_press(self, key):
        code = normalize_key_runtime(key)
        if self._capture_active and not self._capture_finished:
            if is_modifier(code):
                self._capture_modifiers.add(code)
                if self._capture_timer:
                    self._capture_timer.cancel()
                self._capture_timer = Timer(0.5, self._timeout_finalize_modifiers_only)
                self._capture_timer.start()
                return
            else:
                if self._capture_timer:
                    self._capture_timer.cancel()
                self._finalize_capture_combo(main_code=code)
                return

        if is_modifier(code):
            self._pressed_modifiers.add(code)

        with self._bindings_lock:
            entries = list(self._bindings)
        for e in entries:
            b: Binding = e["binding"]
            if b.kind.startswith("keyboard") and b.matches_key_press(code, self._pressed_modifiers):
                if e["on_press"]:
                    try: e["on_press"](b)
                    except Exception: pass

    def _on_key_release(self, key):
        code = normalize_key_runtime(key)
        if is_modifier(code) and code in self._pressed_modifiers:
            self._pressed_modifiers.discard(code)

        with self._bindings_lock:
            entries = list(self._bindings)
        for e in entries:
            b: Binding = e["binding"]
            if b.kind.startswith("keyboard") and code == b.code:
                if e["on_release"]:
                    try: e["on_release"](b)
                    except Exception: pass

    def _on_click(self, x, y, button, pressed):
        code = normalize_button(button)
        if self._capture_active and not self._capture_finished and pressed:
            self._finalize_capture_mouse(code)
            return

        with self._bindings_lock:
            entries = list(self._bindings)
        for e in entries:
            b: Binding = e["binding"]
            if b.kind == "mouse" and b.matches_mouse(code):
                cb = e["on_press"] if pressed else e["on_release"]
                if cb:
                    try: cb(b)
                    except Exception: pass