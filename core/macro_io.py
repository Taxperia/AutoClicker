"""Import / export of recorded macros.

Supported formats:
  * TaxClicker JSON  (.json)  -> {"events": [...]}
  * Macro Recorder   (.mcr)   -> plain-text script, e.g.
        DELAY : 120
        Keyboard : ShiftLeft : KeyDown
        Mouse : 523 : 412 : Move : 0 : 0 : 0
        Mouse : 523 : 412 : LeftButtonDown : 0 : 0 : 0
        Mouse : 523 : 412 : MouseWheel : 0 : 0 : 120

Internally every event carries "t" = delay (seconds) before the event.
"""
import json
from pathlib import Path
from typing import Dict, List, Tuple

# --------------------------------------------------------------------------
# Key name mapping (pynput code  <->  Macro Recorder name)
# --------------------------------------------------------------------------
_SPECIAL_TO_MCR = {
    "Key.shift": "ShiftLeft", "Key.shift_l": "ShiftLeft", "Key.shift_r": "ShiftRight",
    "Key.ctrl": "ControlLeft", "Key.ctrl_l": "ControlLeft", "Key.ctrl_r": "ControlRight",
    "Key.alt": "AltLeft", "Key.alt_l": "AltLeft", "Key.alt_r": "AltRight", "Key.alt_gr": "AltRight",
    "Key.cmd": "LWin", "Key.cmd_l": "LWin", "Key.cmd_r": "RWin",
    "Key.enter": "Return", "Key.space": "Space", "Key.tab": "Tab", "Key.esc": "Escape",
    "Key.backspace": "Back", "Key.delete": "Delete", "Key.insert": "Insert",
    "Key.home": "Home", "Key.end": "End", "Key.page_up": "PageUp", "Key.page_down": "PageDown",
    "Key.up": "Up", "Key.down": "Down", "Key.left": "Left", "Key.right": "Right",
    "Key.caps_lock": "CapsLock", "Key.num_lock": "NumLock", "Key.scroll_lock": "Scroll",
    "Key.print_screen": "PrintScreen", "Key.pause": "Pause", "Key.menu": "Apps",
}
for _i in range(1, 25):
    _SPECIAL_TO_MCR[f"Key.f{_i}"] = f"F{_i}"

_CHAR_TO_MCR = {
    " ": "Space", "-": "OemMinus", "=": "Oemplus", ",": "Oemcomma", ".": "OemPeriod",
    "/": "OemQuestion", ";": "OemSemicolon", "'": "OemQuotes", "[": "OemOpenBrackets",
    "]": "OemCloseBrackets", "\\": "OemPipe", "`": "Oemtilde",
}

# Reverse mapping, lower-cased, with extra aliases used by different tools.
_MCR_TO_CODE: Dict[str, str] = {}
for _code, _name in _SPECIAL_TO_MCR.items():
    _MCR_TO_CODE.setdefault(_name.lower(), _code)
for _ch, _name in _CHAR_TO_MCR.items():
    _MCR_TO_CODE.setdefault(_name.lower(), _ch)
_MCR_TO_CODE.update({
    "shift": "Key.shift", "shiftkey": "Key.shift", "lshiftkey": "Key.shift_l", "leftshift": "Key.shift_l",
    "rshiftkey": "Key.shift_r", "rightshift": "Key.shift_r",
    "control": "Key.ctrl", "controlkey": "Key.ctrl", "ctrl": "Key.ctrl", "lcontrolkey": "Key.ctrl_l",
    "leftctrl": "Key.ctrl_l", "rcontrolkey": "Key.ctrl_r", "rightctrl": "Key.ctrl_r",
    "menu": "Key.alt", "alt": "Key.alt", "lmenu": "Key.alt_l", "leftalt": "Key.alt_l",
    "rmenu": "Key.alt_r", "rightalt": "Key.alt_r",
    "win": "Key.cmd", "lwin": "Key.cmd_l", "rwin": "Key.cmd_r", "leftwindows": "Key.cmd_l",
    "enter": "Key.enter", "return": "Key.enter", "back": "Key.backspace", "backspace": "Key.backspace",
    "esc": "Key.esc", "escape": "Key.esc", "capital": "Key.caps_lock", "capslock": "Key.caps_lock",
    "next": "Key.page_down", "prior": "Key.page_up", "pagedown": "Key.page_down", "pageup": "Key.page_up",
    "snapshot": "Key.print_screen", "printscreen": "Key.print_screen", "apps": "Key.menu",
    "del": "Key.delete", "ins": "Key.insert",
    "multiply": "*", "add": "+", "subtract": "-", "divide": "/", "decimal": ".",
    "oem1": ";", "oem2": "/", "oem3": "`", "oem4": "[", "oem5": "\\", "oem6": "]", "oem7": "'",
})


def key_code_to_mcr(code: str) -> str:
    if code in _SPECIAL_TO_MCR:
        return _SPECIAL_TO_MCR[code]
    if code.startswith("Key."):
        name = code[4:]
        return "".join(p.capitalize() for p in name.split("_"))
    if len(code) == 1:
        if code.isalpha():
            return code.upper()
        if code.isdigit():
            return f"D{code}"
        if code in _CHAR_TO_MCR:
            return _CHAR_TO_MCR[code]
    return code


def mcr_to_key_code(name: str) -> str:
    raw = name.strip()
    low = raw.lower()
    if low in _MCR_TO_CODE:
        return _MCR_TO_CODE[low]
    if len(raw) == 1:
        return raw.lower()
    if len(raw) == 2 and low[0] == "d" and raw[1].isdigit():
        return raw[1]
    if low.startswith("numpad") and low[6:].isdigit():
        return low[6:]
    if low[0] == "f" and low[1:].isdigit():
        return f"Key.f{low[1:]}"
    return raw.lower()


# --------------------------------------------------------------------------
# Macro Recorder (.mcr)
# --------------------------------------------------------------------------
_MOUSE_BTN = {"left": "Button.left", "right": "Button.right", "middle": "Button.middle",
              "x1": "Button.x1", "x2": "Button.x2", "x": "Button.x1"}


def parse_mcr(text: str) -> Tuple[List[Dict], int]:
    """Returns (events, skipped_line_count)."""
    events: List[Dict] = []
    pending_delay = 0.0
    skipped = 0

    def add(ev: Dict):
        nonlocal pending_delay
        ev["t"] = pending_delay
        ev.setdefault("detail", "")
        events.append(ev)
        pending_delay = 0.0

    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("//") or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(":")]
        cmd = parts[0].upper()
        try:
            if cmd == "DELAY" and len(parts) >= 2:
                pending_delay += max(0.0, float(parts[1])) / 1000.0
            elif cmd == "KEYBOARD" and len(parts) >= 3:
                code = mcr_to_key_code(parts[1])
                act = parts[2].lower()
                if act in ("keydown", "down", "press"):
                    add({"type": "key", "action": "press", "code": code})
                elif act in ("keyup", "up", "release"):
                    add({"type": "key", "action": "release", "code": code})
                elif act in ("keypress", "click"):
                    add({"type": "key", "action": "press", "code": code})
                    add({"type": "key", "action": "release", "code": code})
                else:
                    skipped += 1
            elif cmd == "MOUSE" and len(parts) >= 4:
                x, y = int(float(parts[1])), int(float(parts[2]))
                act = parts[3].lower()
                if act == "move":
                    add({"type": "mouse", "action": "move", "pos": (x, y)})
                elif act in ("mousewheel", "wheel", "scroll"):
                    delta = int(float(parts[6])) if len(parts) >= 7 else 0
                    steps = int(delta / 120) if abs(delta) >= 120 else (1 if delta > 0 else -1 if delta < 0 else 0)
                    add({"type": "mouse", "action": "scroll", "code": "wheel", "pos": (x, y),
                         "delta": (0, steps), "detail": f"0,{steps}"})
                elif act.endswith("buttondown") or act.endswith("buttonup") or act.endswith("click"):
                    btn, actions = None, []
                    for suffix, actions in (("buttondown", ["press"]), ("buttonup", ["release"]),
                                            ("buttonclick", ["press", "release"]), ("click", ["press", "release"])):
                        if act.endswith(suffix):
                            btn = _MOUSE_BTN.get(act[: -len(suffix)] or "left")
                            break
                    if not btn:
                        skipped += 1
                        continue
                    for a in actions:
                        add({"type": "mouse", "action": a, "code": btn, "pos": (x, y)})
                else:
                    skipped += 1
            else:
                skipped += 1
        except (ValueError, IndexError):
            skipped += 1
    return events, skipped


def to_mcr(events: List[Dict]) -> str:
    lines: List[str] = []
    for ev in events:
        ms = int(round(float(ev.get("t", 0) or 0) * 1000))
        if ms > 0:
            lines.append(f"DELAY : {ms}")
        typ, act = ev.get("type"), ev.get("action")
        if typ == "key":
            name = key_code_to_mcr(str(ev.get("code", "")))
            lines.append(f"Keyboard : {name} : {'KeyDown' if act == 'press' else 'KeyUp'}")
        elif typ == "mouse":
            x, y = (ev.get("pos") or (0, 0))[:2]
            x, y = int(x), int(y)
            if act == "move":
                lines.append(f"Mouse : {x} : {y} : Move : 0 : 0 : 0")
            elif act == "scroll":
                dy = (ev.get("delta") or (0, 0))[1]
                lines.append(f"Mouse : {x} : {y} : MouseWheel : 0 : 0 : {int(dy * 120)}")
            else:
                btn = str(ev.get("code", "Button.left")).replace("Button.", "")
                btn = {"left": "Left", "right": "Right", "middle": "Middle", "x1": "X1", "x2": "X2"}.get(btn, "Left")
                lines.append(f"Mouse : {x} : {y} : {btn}Button{'Down' if act == 'press' else 'Up'} : 0 : 0 : 0")
    return "\r\n".join(lines) + "\r\n"


# --------------------------------------------------------------------------
# Generic entry points
# --------------------------------------------------------------------------
def _normalize(events: List[Dict]) -> List[Dict]:
    out = []
    for ev in events:
        if not isinstance(ev, dict) or "type" not in ev:
            continue
        ev = dict(ev)
        ev["t"] = max(0.0, float(ev.get("t", 0) or 0))
        ev.setdefault("detail", "")
        if ev.get("pos") is not None:
            ev["pos"] = tuple(ev["pos"])
        if ev.get("delta") is not None:
            ev["delta"] = tuple(ev["delta"])
        out.append(ev)
    return out


def import_file(path: Path) -> Tuple[List[Dict], int]:
    """Read a macro file. Returns (events, skipped). Raises ValueError on bad files."""
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-16", "cp1254", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        data = json.loads(stripped)
        events = data.get("events") if isinstance(data, dict) else data
        if not isinstance(events, list):
            raise ValueError("no events")
        return _normalize(events), 0
    events, skipped = parse_mcr(text)
    if not events:
        raise ValueError("no events")
    return events, skipped


def export_file(path: Path, events: List[Dict]) -> None:
    if path.suffix.lower() == ".mcr":
        path.write_text(to_mcr(events), encoding="utf-8", newline="")
    else:
        path.write_text(json.dumps({"events": events}, indent=2, ensure_ascii=False), encoding="utf-8")
