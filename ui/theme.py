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

CONTROL_PALETTE = {
    "dark": {
        "border": "#454a50",
        "hover_border": "#5a6168",
        "button": "#303338",
        "button_hover": "#3a3e44",
        "menu": "#26282b",
        "selection": "#35393d",
        "icon_variant": "dark",
    },
    "light": {
        "border": "#c8d0d8",
        "hover_border": "#9aa8b7",
        "button": "#e8edf3",
        "button_hover": "#dce4ed",
        "menu": "#ffffff",
        "selection": "#e9edf2",
        "icon_variant": "light",
    },
    "nord": {
        "border": "#566174",
        "hover_border": "#6a768b",
        "button": "#434C5E",
        "button_hover": "#4C566A",
        "menu": "#3B4252",
        "selection": "#4C566A",
        "icon_variant": "dark",
    },
    "purple": {
        "border": "#4a3260",
        "hover_border": "#684184",
        "button": "#302041",
        "button_hover": "#3b2850",
        "menu": "#271936",
        "selection": "#3a284b",
        "icon_variant": "dark",
    },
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
            widget.setStyleSheet(qss + "\n" + self._control_qss(key))
        except Exception:
            pass

    def _control_qss(self, key: str) -> str:
        colors = CONTROL_PALETTE.get(key, CONTROL_PALETTE["dark"])
        variant = colors["icon_variant"]
        down_icon = Path(resource_path(f"resources/icons/chevron_down_{variant}.svg")).as_posix()
        up_icon = Path(resource_path(f"resources/icons/chevron_up_{variant}.svg")).as_posix()

        return f"""
QPushButton:focus, QToolButton:focus, QCheckBox:focus, QRadioButton:focus {{
  outline: none;
}}

QComboBox {{
  min-height: 24px;
  padding: 4px 34px 4px 8px;
}}

QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
  border-color: {colors["hover_border"]};
}}

QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
  border-color: {colors["border"]};
  outline: none;
}}

QComboBox::drop-down {{
  subcontrol-origin: border;
  subcontrol-position: top right;
  width: 30px;
  border-left: 1px solid {colors["border"]};
  border-top-right-radius: 6px;
  border-bottom-right-radius: 6px;
  background: {colors["button"]};
}}

QComboBox::drop-down:hover {{
  background: {colors["button_hover"]};
  border-left-color: {colors["hover_border"]};
}}

QComboBox::down-arrow {{
  image: url("{down_icon}");
  width: 13px;
  height: 13px;
}}

QComboBox QAbstractItemView {{
  background: {colors["menu"]};
  border: 1px solid {colors["border"]};
  border-radius: 6px;
  padding: 4px;
  outline: 0;
  selection-background-color: {colors["selection"]};
}}

QSpinBox, QDoubleSpinBox {{
  min-height: 24px;
  padding: 4px 34px 4px 8px;
}}

QSpinBox::up-button, QDoubleSpinBox::up-button {{
  subcontrol-origin: border;
  subcontrol-position: top right;
  width: 28px;
  border-left: 1px solid {colors["border"]};
  border-bottom: 1px solid {colors["border"]};
  border-top-right-radius: 6px;
  background: {colors["button"]};
}}

QSpinBox::down-button, QDoubleSpinBox::down-button {{
  subcontrol-origin: border;
  subcontrol-position: bottom right;
  width: 28px;
  border-left: 1px solid {colors["border"]};
  border-bottom-right-radius: 6px;
  background: {colors["button"]};
}}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
  background: {colors["button_hover"]};
}}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
  image: url("{up_icon}");
  width: 11px;
  height: 11px;
}}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
  image: url("{down_icon}");
  width: 11px;
  height: 11px;
}}
"""
