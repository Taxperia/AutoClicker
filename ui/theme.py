import sys
import os
from pathlib import Path
from PySide6 import QtWidgets

def resource_path(relative_path):
    """PyInstaller ile paketlendiğinde doğru yolu döndürür"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath(os.path.dirname(__file__)), '..', relative_path)

THEMES = {
    "light": "Light",
    "dark": "Dark",
    "nord": "Nord",
    "purple": "Purple",
}

class ThemeManager:
    def __init__(self):
        self.base = Path(resource_path("resources/themes"))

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