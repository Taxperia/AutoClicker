import json
from pathlib import Path

class I18N:
    def __init__(self, lang: str = "tr"):
        self.lang = lang
        self._data = {}
        self._load()

    def set_language(self, lang: str):
        self.lang = lang
        self._load()

    def _load(self):
        base = Path(__file__).resolve().parent.parent / "resources" / "i18n"
        f = base / f"{self.lang}.json"
        if not f.exists():
            f = base / "en.json"
        try:
            self._data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            self._data = {}

    def t(self, key: str) -> str:
        return self._data.get(key, key)