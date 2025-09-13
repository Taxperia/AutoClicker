import threading
import uuid
from typing import Dict, List, Optional

from core.autoclicker import AutoClicker
from core.input_manager import Binding

class MacroRunner:
    def __init__(self, cfg: Dict, input_mgr):
        self.cfg = cfg  # dict
        self.clicker = AutoClicker(input_mgr)

    def configure_and_start(self):
        self.clicker.configure(
            unlimited=bool(self.cfg.get("unlimited", False)),
            cps=float(self.cfg.get("cps", 10.0)),
            button=self.cfg.get("button", "left"),
            mode=self.cfg.get("mode", "toggle")
        )
        if not self.clicker.is_running:
            self.clicker.start()

    def stop(self):
        self.clicker.stop()

    @property
    def is_running(self):
        return self.clicker.is_running


class MacroManager:
    def __init__(self, settings_manager, input_mgr):
        self.settings = settings_manager
        self.input_mgr = input_mgr
        self._runners: Dict[str, MacroRunner] = {}

    def reload_from_settings(self):
        # Stop removed macros
        existing_ids = set(m.get("id") for m in self.settings.data.get("macros", []))
        to_remove = [mid for mid in self._runners if mid not in existing_ids]
        for r in to_remove:
            try:
                self._runners[r].stop()
            except Exception:
                pass
            self._runners.pop(r, None)
        # Ensure runner objects for each macro
        for m in self.settings.data.get("macros", []):
            mid = m.get("id")
            if mid not in self._runners:
                self._runners[mid] = MacroRunner(m, self.input_mgr)
            else:
                self._runners[mid].cfg = m

    def list_macros(self):
        return self.settings.data.get("macros", [])

    def add_macro(self, cfg: Dict):
        cfg = dict(cfg)
        if "id" not in cfg:
            cfg["id"] = str(uuid.uuid4())
        self.settings.data["macros"].append(cfg)
        self.settings.save()
        self.reload_from_settings()
        return cfg

    def update_macro(self, macro_id: str, new_cfg: Dict):
        macros = self.settings.data.get("macros", [])
        for i, m in enumerate(macros):
            if m.get("id") == macro_id:
                new_cfg["id"] = macro_id
                macros[i] = new_cfg
                break
        self.settings.save()
        self.reload_from_settings()

    def delete_macro(self, macro_id: str):
        macros = self.settings.data.get("macros", [])
        self.settings.data["macros"] = [m for m in macros if m.get("id") != macro_id]
        self.settings.save()
        runner = self._runners.pop(macro_id, None)
        if runner:
            runner.stop()

    def start_macro(self, macro_id: str):
        runner = self._runners.get(macro_id)
        if runner:
            runner.configure_and_start()

    def stop_macro(self, macro_id: str):
        runner = self._runners.get(macro_id)
        if runner:
            runner.stop()

    def stop_all(self):
        for r in self._runners.values():
            try:
                r.stop()
            except Exception:
                pass