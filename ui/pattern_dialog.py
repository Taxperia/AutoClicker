from PySide6 import QtWidgets, QtCore

class PatternDialog(QtWidgets.QDialog):
    def __init__(self, i18n, existing=None, parent=None):
        super().__init__(parent)
        self.i18n = i18n
        self.setWindowTitle("Pattern Macro")
        self.resize(520, 400)
        self.existing = existing or {}
        self.pattern = self.existing.get("pattern", [])

        main = QtWidgets.QVBoxLayout(self)

        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["X", "Y", "Delay(s)"])
        self.table.horizontalHeader().setStretchLastSection(True)
        main.addWidget(self.table)
        self._reload_table()

        btns = QtWidgets.QHBoxLayout()
        self.btn_add_current = QtWidgets.QPushButton("Add Cursor Pos")
        self.btn_del = QtWidgets.QPushButton("Delete Selected")
        self.btn_up = QtWidgets.QPushButton("Up")
        self.btn_down = QtWidgets.QPushButton("Down")
        btns.addWidget(self.btn_add_current)
        btns.addWidget(self.btn_del)
        btns.addWidget(self.btn_up)
        btns.addWidget(self.btn_down)
        btns.addStretch()
        main.addLayout(btns)

        form = QtWidgets.QFormLayout()
        self.loop_chk = QtWidgets.QCheckBox("Loop")
        self.loop_chk.setChecked(bool(self.existing.get("loop", True)))
        self.repeat_spin = QtWidgets.QSpinBox()
        self.repeat_spin.setRange(1, 1_000_000)
        self.repeat_spin.setValue(int(self.existing.get("repeat_count", 1)))
        form.addRow("Loop", self.loop_chk)
        form.addRow("Repeat Count", self.repeat_spin)
        main.addLayout(form)

        box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                         QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        main.addWidget(box)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        for button in self.findChildren(QtWidgets.QAbstractButton):
            button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
            if isinstance(button, QtWidgets.QPushButton):
                button.setAutoDefault(False)
                button.setDefault(False)

        # connections
        self.btn_add_current.clicked.connect(self._add_current)
        self.btn_del.clicked.connect(self._delete_selected)
        self.btn_up.clicked.connect(lambda: self._move_selected(-1))
        self.btn_down.clicked.connect(lambda: self._move_selected(1))

    def _reload_table(self):
        self.table.setRowCount(0)
        for step in self.pattern:
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QtWidgets.QTableWidgetItem(str(step.get("x", ""))))
            self.table.setItem(r, 1, QtWidgets.QTableWidgetItem(str(step.get("y", ""))))
            self.table.setItem(r, 2, QtWidgets.QTableWidgetItem(str(step.get("delay", 0.05))))

    def _add_current(self):
        try:
            from pynput.mouse import Controller
            m = Controller()
            x, y = m.position
        except Exception:
            x, y = 0, 0
        self.pattern.append({"x": x, "y": y, "delay": 0.05})
        self._reload_table()

    def _delete_selected(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rows:
            if 0 <= r < len(self.pattern):
                self.pattern.pop(r)
        self._reload_table()

    def _move_selected(self, delta: int):
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if len(rows) != 1:
            return
        r = rows[0]
        new_r = r + delta
        if not (0 <= r < len(self.pattern)) or not (0 <= new_r < len(self.pattern)):
            return
        self.pattern[r], self.pattern[new_r] = self.pattern[new_r], self.pattern[r]
        self._reload_table()
        self.table.selectRow(new_r)

    def get_data(self):
        # Table’daki değişiklikleri pattern’e geri alalım
        new_pattern = []
        for r in range(self.table.rowCount()):
            try:
                x = int(float(self.table.item(r, 0).text()))
                y = int(float(self.table.item(r, 1).text()))
                d = float(self.table.item(r, 2).text())
            except Exception:
                continue
            new_pattern.append({"x": x, "y": y, "delay": d})
        return {
            "pattern": new_pattern,
            "loop": bool(self.loop_chk.isChecked()),
            "repeat_count": int(self.repeat_spin.value())
        }
