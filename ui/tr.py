import json
import sys
import os
from pathlib import Path

def resource_path(relative_path):
    """PyInstaller ile paketlendiğinde doğru yolu döndürür"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath(os.path.dirname(__file__)), '..', relative_path)

class I18N:
    def __init__(self, lang: str = "tr"):
        self.lang = lang
        self._data = {}
        self._fallback = {}
        self._load()

    def set_language(self, lang: str):
        self.lang = lang
        self._load()

    def _load(self):
        base = Path(resource_path("resources/i18n"))
        fallback_file = base / "en.json"
        try:
            self._fallback = json.loads(fallback_file.read_text(encoding="utf-8"))
        except Exception:
            self._fallback = {}
        f = base / f"{self.lang}.json"
        if not f.exists():
            f = fallback_file
        try:
            self._data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            self._data = {}

    def t(self, key: str) -> str:
        return self._data.get(key, self._fallback.get(key, key))
