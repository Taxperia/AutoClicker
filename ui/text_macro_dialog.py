"""
Text Macro Dialog - Yazı makrosu ekleme/düzenleme penceresi
"""
from PySide6 import QtCore, QtWidgets
from core.input_manager import InputManager, Binding


class TextMacroDialog(QtWidgets.QDialog):
    """Yazı makrosu ekleme/düzenleme dialogu"""
    
    def __init__(self, i18n, existing: dict = None, parent=None):
        super().__init__(parent)
        self.i18n = i18n
        self.existing = existing or {}
        self._binding = None
        
        self.setWindowTitle(
            self.i18n.t("text_macro.dialog.new_title")
            if not existing else
            self.i18n.t("text_macro.dialog.edit_title")
        )
        self.setMinimumWidth(500)
        self.setMinimumHeight(350)
        
        self._build_ui()
        self._load_existing()
    
    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        # Form
        form = QtWidgets.QFormLayout()
        
        # İsim
        self.name_edit = QtWidgets.QLineEdit()
        self.name_edit.setPlaceholderText(self.i18n.t("text_macro.dialog.name_placeholder"))
        form.addRow(self.i18n.t("text_macro.dialog.name"), self.name_edit)
        
        # Metin
        self.text_edit = QtWidgets.QPlainTextEdit()
        self.text_edit.setPlaceholderText(self.i18n.t("text_macro.dialog.text_placeholder"))
        self.text_edit.setMinimumHeight(120)
        form.addRow(self.i18n.t("text_macro.dialog.text"), self.text_edit)
        
        # Tuş Ataması
        binding_layout = QtWidgets.QHBoxLayout()
        self.binding_label = QtWidgets.QLabel(self.i18n.t("text_macro.dialog.binding_unset"))
        self.binding_button = QtWidgets.QPushButton(self.i18n.t("text_macro.dialog.bind_button"))
        self.binding_button.clicked.connect(self._capture_binding)
        binding_layout.addWidget(self.binding_label)
        binding_layout.addWidget(self.binding_button)
        binding_layout.addStretch()
        form.addRow(self.i18n.t("text_macro.dialog.binding"), binding_layout)
        
        layout.addLayout(form)
        
        # Bilgi
        info = QtWidgets.QLabel(
            f"<i>{self.i18n.t('text_macro.dialog.info')}</i>"
        )
        info.setWordWrap(True)
        layout.addWidget(info)
        
        # Butonlar
        button_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Save |
            QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        button_box.button(QtWidgets.QDialogButtonBox.StandardButton.Save).setText(self.i18n.t("common.save"))
        button_box.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(self.i18n.t("common.cancel"))
        button_box.accepted.connect(self._on_save)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        for button in self.findChildren(QtWidgets.QAbstractButton):
            button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
            if isinstance(button, QtWidgets.QPushButton):
                button.setAutoDefault(False)
                button.setDefault(False)
    
    def _load_existing(self):
        """Mevcut veriyi yükle"""
        if not self.existing:
            return
        
        self.name_edit.setText(self.existing.get("name", ""))
        self.text_edit.setPlainText(self.existing.get("text", ""))
        
        binding = self.existing.get("binding")
        if binding and binding.get("label"):
            self.binding_label.setText(binding["label"])
            self._binding = binding
    
    def _capture_binding(self):
        """Tuş kombinasyonunu yakala"""
        self.binding_button.setText(self.i18n.t("settings.listening"))
        self.binding_button.setEnabled(False)
        InputManager.instance().capture_next(self._on_binding_captured)
    
    def _on_binding_captured(self, binding: Binding):
        """Tuş yakalandı"""
        self.binding_button.setText(self.i18n.t("text_macro.dialog.bind_button"))
        self.binding_button.setEnabled(True)
        self.binding_label.setText(binding.label)
        self._binding = binding.to_dict()
    
    def _on_save(self):
        """Kaydet"""
        name = self.name_edit.text().strip()
        text = self.text_edit.toPlainText().strip()
        
        if not name:
            QtWidgets.QMessageBox.warning(
                self,
                self.i18n.t("text_macro.dialog.warn_title"),
                self.i18n.t("text_macro.dialog.warn_name"),
            )
            return
        
        if not text:
            QtWidgets.QMessageBox.warning(
                self,
                self.i18n.t("text_macro.dialog.warn_title"),
                self.i18n.t("text_macro.dialog.warn_text"),
            )
            return
        
        if not self._binding or not self._binding.get("code"):
            QtWidgets.QMessageBox.warning(
                self,
                self.i18n.t("text_macro.dialog.warn_title"),
                self.i18n.t("text_macro.dialog.warn_binding"),
            )
            return
        
        self.accept()
    
    def get_data(self) -> dict:
        """Girilen veriyi al"""
        return {
            "id": self.existing.get("id", ""),
            "name": self.name_edit.text().strip(),
            "text": self.text_edit.toPlainText().strip(),
            "binding": self._binding
        }
