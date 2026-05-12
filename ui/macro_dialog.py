from PySide6 import QtCore, QtWidgets
from core.input_manager import InputManager, Binding

class MacroDialog(QtWidgets.QDialog):
    def __init__(self, i18n, existing=None, parent=None):
        super().__init__(parent)
        self.i18n = i18n
        self.existing = existing or {}
        self.setWindowTitle(self.i18n.t("macro.dialog_title"))
        self.resize(400, 260)

        form = QtWidgets.QFormLayout(self)

        self.name_edit = QtWidgets.QLineEdit(self.existing.get("name", ""))
        self.unlimited_chk = QtWidgets.QCheckBox(self.i18n.t("settings.unlimited_cps"))
        self.unlimited_chk.setChecked(bool(self.existing.get("unlimited", False)))
        self.cps_spin = QtWidgets.QDoubleSpinBox()
        self.cps_spin.setRange(0.1, 1000.0)
        self.cps_spin.setDecimals(1)
        self.cps_spin.setValue(float(self.existing.get("cps", 10.0)))
        self.cps_spin.setEnabled(not self.unlimited_chk.isChecked())
        self.unlimited_chk.toggled.connect(lambda on: self.cps_spin.setEnabled(not on))

        self.button_combo = QtWidgets.QComboBox()
        self.button_combo.addItem(self.i18n.t("mouse.left"), "left")
        self.button_combo.addItem(self.i18n.t("mouse.right"), "right")
        self.button_combo.addItem(self.i18n.t("mouse.middle"), "middle")
        button_idx = self.button_combo.findData(self.existing.get("button", "left"))
        if button_idx >= 0:
            self.button_combo.setCurrentIndex(button_idx)

        self.mode_combo = QtWidgets.QComboBox()
        self.mode_combo.addItem(self.i18n.t("mode.toggle"), "toggle")
        self.mode_combo.addItem(self.i18n.t("mode.hold"), "hold")
        mode_idx = self.mode_combo.findData(self.existing.get("mode", "toggle"))
        if mode_idx >= 0:
            self.mode_combo.setCurrentIndex(mode_idx)

        self.bind_label = QtWidgets.QLabel(self.existing.get("activation_binding", {}).get("label", self.i18n.t("settings.bind_not_set")))
        self.bind_btn = QtWidgets.QPushButton(self.i18n.t("settings.set_activation_bind"))
        self.bind_btn.clicked.connect(self._capture_binding)

        form.addRow(self.i18n.t("macro.column.name"), self.name_edit)
        form.addRow(self.i18n.t("settings.unlimited_cps"), self.unlimited_chk)
        form.addRow(self.i18n.t("settings.cps"), self.cps_spin)
        form.addRow(self.i18n.t("settings.mouse_button"), self.button_combo)
        form.addRow(self.i18n.t("settings.mode"), self.mode_combo)
        form.addRow(self.i18n.t("settings.activation_binding"), self._hbox(self.bind_label, self.bind_btn))

        btn_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        btn_box.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText(self.i18n.t("common.ok"))
        btn_box.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(self.i18n.t("common.cancel"))
        form.addRow(btn_box)
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        for button in self.findChildren(QtWidgets.QAbstractButton):
            button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
            if isinstance(button, QtWidgets.QPushButton):
                button.setAutoDefault(False)
                button.setDefault(False)

    def _hbox(self, *widgets):
        lay = QtWidgets.QHBoxLayout()
        for w in widgets:
            lay.addWidget(w)
        lay.addStretch()
        wrap = QtWidgets.QWidget()
        wrap.setLayout(lay)
        return wrap

    def _capture_binding(self):
        self.bind_btn.setText(self.i18n.t("settings.listening"))
        self.bind_btn.setEnabled(False)
        InputManager.instance().capture_next(self._on_binding_captured)

    def _on_binding_captured(self, binding: Binding):
        self.bind_btn.setText(self.i18n.t("settings.set_activation_bind"))
        self.bind_btn.setEnabled(True)
        self.bind_label.setText(binding.label)
        self.existing["activation_binding"] = binding.to_dict()

    def get_data(self):
        return {
            "id": self.existing.get("id"),
            "name": self.name_edit.text().strip() or self.i18n.t("macro.default_name"),
            "unlimited": bool(self.unlimited_chk.isChecked()),
            "cps": float(self.cps_spin.value()),
            "button": self.button_combo.currentData(),
            "mode": self.mode_combo.currentData(),
            "activation_binding": self.existing.get("activation_binding", {})
        }
