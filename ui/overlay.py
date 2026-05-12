from PySide6 import QtCore, QtWidgets, QtGui

class RecordingOverlay(QtWidgets.QDialog):
    def __init__(self, i18n):
        super().__init__(None)
        self.i18n = i18n
        self.setWindowTitle("Overlay")
        self.setWindowFlags(
            QtCore.Qt.WindowType.FramelessWindowHint
            | QtCore.Qt.WindowType.Tool
            | QtCore.Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.move(14, 14)

        self.container = QtWidgets.QFrame()
        self.container.setObjectName("overlayContainer")
        lay = QtWidgets.QVBoxLayout(self.container)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        btns = QtWidgets.QHBoxLayout()
        self.btn_pause = QtWidgets.QPushButton()
        self.btn_stop = QtWidgets.QPushButton()
        self.btn_pause.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.btn_stop.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.btn_pause.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self.btn_stop.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self.btn_pause.setAutoDefault(False)
        self.btn_stop.setAutoDefault(False)
        btns.addWidget(self.btn_pause)
        btns.addWidget(self.btn_stop)
        btns.addStretch()

        self.log_view = QtWidgets.QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setFixedWidth(360)
        self.log_view.setFixedHeight(160)
        self.log_view.setObjectName("overlayLog")

        lay.addLayout(btns)
        lay.addWidget(self.log_view)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.container)

        self.btn_pause.clicked.connect(self._emit_pause)
        self.btn_stop.clicked.connect(self._emit_stop)

        self._sig_pause = None
        self._sig_stop = None

        self.retranslate_overlay()

    def retranslate_overlay(self):
        self.btn_pause.setText(self.i18n.t("overlay.pause"))
        self.btn_stop.setText(self.i18n.t("overlay.stop"))

    def set_actions(self, on_pause, on_stop):
        self._sig_pause = on_pause
        self._sig_stop = on_stop

    def apply_theme(self, theme_key: str):
        # Basit renk haritaları; gerekirse genişlet
        if theme_key in ("dark", "nord", "purple"):
            bg = "rgba(36,38,40,0.92)" if theme_key == "dark" else \
                 "rgba(59,66,82,0.92)" if theme_key == "nord" else \
                 "rgba(39,25,54,0.92)"
            border = "#3a3d40" if theme_key == "dark" else "#4C566A" if theme_key == "nord" else "#3a284b"
            txt = "#E5E7EB" if theme_key == "dark" else "#E5E9F0" if theme_key == "nord" else "#E9E1F4"
        else:
            bg = "rgba(255,255,255,0.92)"
            border = "#d5dbe1"
            txt = "#1f2328"

        self.container.setStyleSheet(
            f"#overlayContainer {{ background:{bg}; border:1px solid {border}; border-radius:14px; }}"
            f"QPushButton {{ background:transparent; color:{txt}; padding:6px 14px; border:1px solid {border}; border-radius:6px; }}"
            f"QPushButton:hover {{ background:rgba(255,255,255,0.06); }}"
            f"#overlayLog {{ background:rgba(0,0,0,0.15); border:1px solid {border}; border-radius:8px; color:{txt}; }}"
        )

    def show_overlay(self):
        self.show()

    def hide_overlay(self):
        self.hide()

    def log(self, text: str):
        self.log_view.append(text)

    def clear_log(self):
        self.log_view.clear()

    def _emit_pause(self):
        if self._sig_pause:
            self._sig_pause()

    def _emit_stop(self):
        if self._sig_stop:
            self._sig_stop()
