"""
Text Macro Manager - Tuş kombinasyonlarıyla otomatik metin yazma
"""
import threading
import time
from typing import Optional, Dict, List
from pynput.keyboard import Controller as KeyboardController


class TextMacro:
    """Tek bir yazı makrosu"""
    def __init__(self, macro_id: str, name: str, text: str, binding: Optional[dict] = None):
        self.id = macro_id
        self.name = name
        self.text = text
        self.binding = binding or {}
        self.keyboard = KeyboardController()
        self._thread: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()
        self.is_running = False

    def execute(self):
        """Metni yaz"""
        if self.is_running:
            return
        self._stop_flag.clear()
        self._thread = threading.Thread(target=self._write_text, daemon=True)
        self.is_running = True
        self._thread.start()

    def _write_text(self):
        """Metni karakter karakter yaz"""
        try:
            # Kısa bir gecikme (tuşu bırakması için)
            time.sleep(0.05)
            for char in self.text:
                if self._stop_flag.is_set():
                    break
                self.keyboard.type(char)
                time.sleep(0.01)  # Karakterler arası küçük gecikme
        finally:
            self.is_running = False

    def stop(self):
        """Yazmayı durdur"""
        self._stop_flag.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.5)
        self.is_running = False


class TextMacroManager:
    """Tüm yazı makrolarını yönet"""
    def __init__(self, settings_manager, input_manager):
        self.settings = settings_manager
        self.input_mgr = input_manager
        self.macros: Dict[str, TextMacro] = {}
        
    def load_from_settings(self):
        """Ayarlardan yazı makrolarını yükle"""
        self.macros.clear()
        text_macros = self.settings.data.get("text_macros", [])
        for tm_data in text_macros:
            macro = TextMacro(
                macro_id=tm_data.get("id", ""),
                name=tm_data.get("name", ""),
                text=tm_data.get("text", ""),
                binding=tm_data.get("binding")
            )
            self.macros[macro.id] = macro
    
    def save_to_settings(self):
        """Yazı makrolarını ayarlara kaydet"""
        text_macros = []
        for macro in self.macros.values():
            text_macros.append({
                "id": macro.id,
                "name": macro.name,
                "text": macro.text,
                "binding": macro.binding
            })
        self.settings.data["text_macros"] = text_macros
        self.settings.save()
    
    def add_macro(self, macro_data: dict):
        """Yeni yazı makrosu ekle"""
        macro = TextMacro(
            macro_id=macro_data.get("id", ""),
            name=macro_data.get("name", ""),
            text=macro_data.get("text", ""),
            binding=macro_data.get("binding")
        )
        self.macros[macro.id] = macro
        self.save_to_settings()
    
    def update_macro(self, macro_id: str, new_data: dict):
        """Mevcut makroyu güncelle"""
        if macro_id in self.macros:
            macro = self.macros[macro_id]
            macro.name = new_data.get("name", macro.name)
            macro.text = new_data.get("text", macro.text)
            macro.binding = new_data.get("binding", macro.binding)
            self.save_to_settings()
    
    def delete_macro(self, macro_id: str):
        """Makroyu sil"""
        if macro_id in self.macros:
            self.macros[macro_id].stop()
            del self.macros[macro_id]
            self.save_to_settings()
    
    def execute_macro(self, macro_id: str):
        """Makroyu çalıştır"""
        if macro_id in self.macros:
            self.macros[macro_id].execute()
    
    def stop_all(self):
        """Tüm makroları durdur"""
        for macro in self.macros.values():
            macro.stop()
    
    def list_macros(self) -> List[dict]:
        """Tüm makroları listele"""
        return [
            {
                "id": m.id,
                "name": m.name,
                "text": m.text,
                "binding": m.binding
            }
            for m in self.macros.values()
        ]
