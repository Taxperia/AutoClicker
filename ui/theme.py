from pathlib import Path
from PySide6 import QtWidgets

THEMES = {
    "light": "Light",
    "dark": "Dark",
    "nord": "Nord",
    "purple": "Purple",
}

class ThemeManager:
    def __init__(self):
        self.base = Path(__file__).resolve().parent.parent / "resources" / "themes"

    def available_themes(self):
        return THEMES

    def apply(self, key: str, widget: QtWidgets.QWidget):
        name = f"{key}.qss"
        p = self.base / name
        if not p.exists():
            return
        try:
            qss = p.read_text(encoding="utf-8")
            widget.setStyleSheet(qss)
        except Exception:
            pass