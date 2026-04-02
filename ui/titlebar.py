from PySide6 import QtCore, QtGui, QtWidgets

class TitleBar(QtWidgets.QWidget):
    HEIGHT = 34

    def __init__(self, parent_window, on_settings, on_panic):
        super().__init__(parent_window)
        self._window = parent_window
        self._drag_pos = None
        self.setFixedHeight(self.HEIGHT)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_StyledBackground, True)

        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(8, 0, 0, 0)
        lay.setSpacing(6)

        # App icon + title
        self.icon_label = QtWidgets.QLabel()
        self.icon_label.setFixedSize(20, 20)
        self.icon_label.setScaledContents(True)

        self.title_label = QtWidgets.QLabel("TaxClicker")
        font = self.title_label.font()
        font.setBold(True)
        self.title_label.setFont(font)
        self.title_label.setStyleSheet("QLabel{background:transparent;}")

        lay.addWidget(self.icon_label)
        lay.addWidget(self.title_label)
        lay.addStretch()

        # Settings & Panic (tooltip açıklamaları)
        self.btn_settings = QtWidgets.QToolButton()
        self.btn_settings.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.btn_settings.setToolTip("Ayarlar - Tema, dil, kısayollar ve genel tercihleri yapılandırır")
        self.btn_settings.setAutoRaise(True)
        self.btn_settings.setIconSize(QtCore.QSize(18, 18))

        self.btn_panic = QtWidgets.QToolButton()
        self.btn_panic.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.btn_panic.setToolTip("Acil Durdur - Tüm çalışan işlemleri anında durdurur")
        self.btn_panic.setAutoRaise(True)
        self.btn_panic.setIconSize(QtCore.QSize(18, 18))

        lay.addWidget(self.btn_settings)
        lay.addWidget(self.btn_panic)

        # Windows style caption buttons (order: Minimize, Maximize/Restore, Close)
        self.btn_min = self._caption_button("_", "Simge Durumuna Küçült")
        self.btn_max = self._caption_button("□", "Büyüt / Geri")
        self.btn_close = self._caption_button("×", "Kapat")

        lay.addWidget(self.btn_min)
        lay.addWidget(self.btn_max)
        lay.addWidget(self.btn_close)

        self.btn_settings.clicked.connect(on_settings)
        self.btn_panic.clicked.connect(on_panic)
        self.btn_min.clicked.connect(self._window.showMinimized)
        self.btn_max.clicked.connect(self._toggle_max_restore)
        self.btn_close.clicked.connect(self._window.close)

        # Stil – sadece desteklenen özellikler
        self.setStyleSheet("""
            TitleBar {
                background: transparent;
            }
            QToolButton {
                background: transparent;
                border: none;
                padding: 0 10px;
                height: 100%;
                color: #d7dce1;
            }
            QToolButton:hover {
                background: rgba(255,255,255,0.08);
            }
            QToolButton:pressed {
                background: rgba(255,255,255,0.16);
            }
            QToolButton#closeBtn:hover {
                background: #E81123;
                color: #ffffff;
            }
            QToolButton#closeBtn:pressed {
                background: #B50D1B;
            }
        """)

    def _caption_button(self, text: str, tooltip: str) -> QtWidgets.QToolButton:
        btn = QtWidgets.QToolButton()
        btn.setText(text)
        btn.setToolTip(tooltip)
        btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        btn.setAutoRaise(True)
        btn.setMinimumWidth(50)
        btn.setFixedHeight(self.HEIGHT)
        btn.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        # Font boyutunu büyüt
        font = btn.font()
        font.setPointSize(24)
        font.setBold(False)
        btn.setFont(font)
        if text == "×":
            btn.setObjectName("closeBtn")
        return btn

    def _toggle_max_restore(self):
        if self._window.isMaximized():
            self._window.showNormal()
            self.btn_max.setText("□")
        else:
            self._window.showMaximized()
            self.btn_max.setText("■")

    def set_icons(self, settings_icon: QtGui.QIcon, panic_icon: QtGui.QIcon, app_icon: QtGui.QIcon):
        self.btn_settings.setIcon(settings_icon)
        self.btn_panic.setIcon(panic_icon)
        self.icon_label.setPixmap(app_icon.pixmap(20, 20))

    # ---- Dragging ----
    def mousePressEvent(self, e: QtGui.QMouseEvent):
        if e.button() == QtCore.Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint()
            self._orig = self._window.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QtGui.QMouseEvent):
        if self._drag_pos and not self._window.isMaximized():
            delta = e.globalPosition().toPoint() - self._drag_pos
            self._window.move(self._orig + delta)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QtGui.QMouseEvent):
        self._drag_pos = None
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e: QtGui.QMouseEvent):
        if e.button() == QtCore.Qt.MouseButton.LeftButton:
            self._toggle_max_restore()
        super().mouseDoubleClickEvent(e)
