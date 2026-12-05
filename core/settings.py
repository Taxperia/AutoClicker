import json
import os
import uuid
import zipfile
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
        "hk_panic": None,
        "infinite": False,
        "random_ms": 0
    },
    "tray": {
        "minimize_to_tray": False,
        "close_to_tray": False
    },
    "point_clicker": {
        "points": [],
        "mode": "independent",
        "default_interval_ms": 100,
        "default_button": "left",
        "jitter_ms": 0,
        "jitter_px": 0,
        "cycles": 0,
        "show_points": True,
        "binding": None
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
                loaded["tray"] = {**DEFAULT_SETTINGS["tray"], **(loaded.get("tray") or {})}
                pc = {**DEFAULT_SETTINGS["point_clicker"], **(loaded.get("point_clicker") or {})}
                if not isinstance(pc.get("points"), list):
                    pc["points"] = []
                loaded["point_clicker"] = pc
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

    # ------------------------------------------------------------------
    # Yedekleme: settings.json + profiles/*.json -> tek .zip
    # ------------------------------------------------------------------
    def export_backup(self, dest: Path):
        base = get_appdata_dir()
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("settings.json", json.dumps(self.data, indent=2, ensure_ascii=False))
            prof = base / "profiles"
            if prof.exists():
                for f in prof.glob("*.json"):
                    z.write(f, f"profiles/{f.name}")

    def import_backup(self, src: Path):
        """Yedeği geri yükler. Geçersiz dosyada ValueError fırlatır (mevcut ayarlara dokunmadan)."""
        base = get_appdata_dir()
        if zipfile.is_zipfile(src):
            with zipfile.ZipFile(src) as z:
                names = z.namelist()
                if "settings.json" not in names:
                    raise ValueError("settings.json not found in backup")
                data = json.loads(z.read("settings.json").decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("invalid settings.json")
                profiles = {}
                for n in names:
                    if n.startswith("profiles/") and n.endswith(".json"):
                        fname = Path(n).name  # yol kaçışlarını engelle
                        if fname:
                            profiles[fname] = z.read(n)
        else:
            data = json.loads(src.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("invalid settings file")
            profiles = {}
        prof_dir = base / "profiles"
        prof_dir.mkdir(parents=True, exist_ok=True)
        for fname, raw in profiles.items():
            (prof_dir / fname).write_bytes(raw)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self.load()
