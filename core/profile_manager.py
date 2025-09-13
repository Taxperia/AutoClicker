import json
from pathlib import Path
from typing import List, Dict, Optional
from core.settings import get_appdata_dir

class ProfileManager:
    def __init__(self):
        self.base = get_appdata_dir() / "profiles"
        self.base.mkdir(parents=True, exist_ok=True)

    def list_profiles(self) -> List[str]:
        return [p.stem for p in self.base.glob("*.json")]

    def profile_path(self, name: str) -> Path:
        safe = "".join(c for c in name if c.isalnum() or c in "-_ ")
        return self.base / f"{safe}.json"

    def save_profile(self, name: str, events: List[Dict]) -> bool:
        try:
            path = self.profile_path(name)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"events": events}, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print("Profile save error:", e)
            return False

    def load_profile(self, name: str) -> Optional[List[Dict]]:
        path = self.profile_path(name)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data.get("events", [])
        except Exception as e:
            print("Profile load error:", e)
            return None

    def delete_profile(self, name: str) -> bool:
        path = self.profile_path(name)
        if path.exists():
            try:
                path.unlink()
                return True
            except Exception:
                return False
        return False

    def export_profile(self, name: str, dest_path: Path) -> bool:
        src = self.profile_path(name)
        if not src.exists():
            return False
        try:
            dest_path.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
            return True
        except Exception:
            return False

    def import_profile(self, source_file: Path, new_name: Optional[str] = None) -> bool:
        try:
            data = json.loads(source_file.read_text(encoding="utf-8"))
            events = data.get("events")
            if not isinstance(events, list):
                return False
            name = new_name or source_file.stem
            return self.save_profile(name, events)
        except Exception:
            return False