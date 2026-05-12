import json
import os
import uuid
from pathlib import Path

DEFAULT_SETTINGS = {
    "language": "tr",
    "theme": "dark",
    "updates": {
        "check_on_startup": True
    },
    "autoclicker": {
        "unlimited": False,
        "cps": 10.0,
        "button": "left",
        "mode": "toggle",
        "click_behavior": "repeat",
        "target_window": "",
        "activation_binding": None
    },
    "recorder": {
        "repeat_count": 1,
        "show_overlay": True,
        "record_mouse": True,
        "hk_start": None,
        "hk_pause": None,
        "hk_stop": None,
        "hk_play": None,
        "hk_panic": None
    },
    "macros": [
        # örnek format (boş başlayacak):
        # {
        #   "id": "uuid4",
        #   "name": "Sağ Tık",
        #   "button": "right",
        #   "unlimited": False,
        #   "cps": 12.0,
        #   "mode": "toggle",
        #   "activation_binding": { ... Binding dict ... }
        # }
    ],
    "text_macros": [
        # örnek format:
        # {
        #   "id": "uuid4",
        #   "name": "Selamlama",
        #   "text": "Hello World!",
        #   "binding": { ... Binding dict ... }
        # }
    ]
}

def get_appdata_dir():
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    d = Path(base) / "MacroAutoClicker"
    d.mkdir(parents=True, exist_ok=True)
    return d

class SettingsManager:
    def __init__(self):
        self.path = get_appdata_dir() / "settings.json"
        self.data = json.loads(json.dumps(DEFAULT_SETTINGS))
        self.load()

    def load(self):
        if self.path.exists():
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # merge shallow
                for k, v in DEFAULT_SETTINGS.items():
                    if k not in loaded:
                        loaded[k] = v
                # normalize None cases
                ac = {**DEFAULT_SETTINGS["autoclicker"], **(loaded.get("autoclicker") or {})}
                if ac.get("activation_binding") is None:
                    ac["activation_binding"] = {}
                loaded["autoclicker"] = ac
                loaded["recorder"] = {**DEFAULT_SETTINGS["recorder"], **(loaded.get("recorder") or {})}
                loaded["updates"] = {**DEFAULT_SETTINGS["updates"], **(loaded.get("updates") or {})}
                if "macros" not in loaded or not isinstance(loaded["macros"], list):
                    loaded["macros"] = []
                # ensure each macro has id
                for m in loaded["macros"]:
                    if "id" not in m:
                        m["id"] = str(uuid.uuid4())
                
                # text_macros kontrolü
                if "text_macros" not in loaded or not isinstance(loaded["text_macros"], list):
                    loaded["text_macros"] = []
                for tm in loaded["text_macros"]:
                    if "id" not in tm:
                        tm["id"] = str(uuid.uuid4())
                
                self.data = loaded
            except Exception:
                self.data = json.loads(json.dumps(DEFAULT_SETTINGS))
        else:
            self.save()

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print("Failed to save settings:", e)
