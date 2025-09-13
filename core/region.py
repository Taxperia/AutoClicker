from dataclasses import dataclass
from typing import Optional, Tuple

try:
    import win32gui
    import win32con
except ImportError:
    win32gui = None  # pywin32 yoksa pencere sınırlama devre dışı

@dataclass
class Region:
    x: int
    y: int
    width: int
    height: int

    def contains(self, px: int, py: int) -> bool:
        return self.x <= px <= self.x + self.width and self.y <= py <= self.y + self.height

def find_window_rect_by_title(title_substr: str) -> Optional[Region]:
    """Pencere başlığında geçen alt string'e göre ilk eşleşen pencerenin rect'ini döndür."""
    if not win32gui:
        return None
    result = []

    def enum_handler(hwnd, _ctx):
        if not win32gui.IsWindowVisible(hwnd):
            return
        text = win32gui.GetWindowText(hwnd)
        if title_substr.lower() in text.lower():
            rect = win32gui.GetWindowRect(hwnd)
            result.append((hwnd, rect))

    win32gui.EnumWindows(enum_handler, None)
    if not result:
        return None
    hwnd, (l, t, r, b) = result[0]
    return Region(l, t, r - l, b - t)

def window_is_foreground(title_substr: str) -> bool:
    if not win32gui:
        return True
    fg = win32gui.GetForegroundWindow()
    if not fg:
        return False
    text = win32gui.GetWindowText(fg)
    return title_substr.lower() in text.lower()