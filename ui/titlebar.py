from PySide6 import QtCore, QtGui, QtWidgets

class CaptionButton(QtWidgets.QAbstractButton):
    def __init__(self, icon_name: str, tooltip: str, parent=None):
        super().__init__(parent)
        self._icon_name = icon_name
        self.setToolTip(tooltip)
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self.setFixedSize(48, TitleBar.HEIGHT)

    def set_icon_name(self, icon_name: str):
        self._icon_name = icon_name
        self.update()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        hovered = self.underMouse()
        pressed = self.isDown()
        if hovered:
            if self._icon_name == "close":
                bg = QtGui.QColor("#b91c1c" if pressed else "#dc2626")
            else:
                bg = QtGui.QColor(255, 255, 255, 34 if pressed else 20)
            painter.fillRect(self.rect(), bg)

        if self._icon_name == "close" and hovered:
            color = QtGui.QColor("#ffffff")
        else:
            # Temadan gelen yazı rengi (açık temada da görünür kalsın)
            color = self.palette().color(QtGui.QPalette.ColorRole.WindowText)
        pen = QtGui.QPen(color, 1.65)
        pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(QtCore.Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)

        cx = self.width() / 2
        cy = self.height() / 2
        if self._icon_name == "minimize":
            painter.drawLine(QtCore.QPointF(cx - 6, cy + 5), QtCore.QPointF(cx + 6, cy + 5))
        elif self._icon_name == "maximize":
            painter.drawRoundedRect(QtCore.QRectF(cx - 6, cy - 5, 12, 10), 1.2, 1.2)
        elif self._icon_name == "restore":
            painter.drawRoundedRect(QtCore.QRectF(cx - 3, cy - 6, 10, 9), 1.0, 1.0)
            painter.drawLine(QtCore.QPointF(cx - 6, cy - 2), QtCore.QPointF(cx - 6, cy + 6))
            painter.drawLine(QtCore.QPointF(cx - 6, cy + 6), QtCore.QPointF(cx + 3, cy + 6))
            painter.drawLine(QtCore.QPointF(cx - 6, cy - 2), QtCore.QPointF(cx - 3, cy - 2))
        elif self._icon_name == "close":
            painter.drawLine(QtCore.QPointF(cx - 5, cy - 5), QtCore.QPointF(cx + 5, cy + 5))
            painter.drawLine(QtCore.QPointF(cx + 5, cy - 5), QtCore.QPointF(cx - 5, cy + 5))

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
        self.btn_settings.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)

        self.btn_panic = QtWidgets.QToolButton()
        self.btn_panic.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.btn_panic.setToolTip("Acil Durdur - Tüm çalışan işlemleri anında durdurur")
        self.btn_panic.setAutoRaise(True)
        self.btn_panic.setIconSize(QtCore.QSize(18, 18))
        self.btn_panic.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)

        lay.addWidget(self.btn_settings)
        lay.addWidget(self.btn_panic)

        # Windows style caption buttons (order: Minimize, Maximize/Restore, Close)
        self.btn_min = CaptionButton("minimize", "Simge Durumuna Küçült", self)
        self.btn_max = CaptionButton("maximize", "Büyüt / Geri", self)
        self.btn_close = CaptionButton("close", "Kapat", self)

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
        """)

    def _toggle_max_restore(self):
        if self._window.isMaximized():
            self._window.showNormal()
            self.btn_max.set_icon_name("maximize")
        else:
            self._window.showMaximized()
            self.btn_max.set_icon_name("restore")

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


class DialogTitleBar(QtWidgets.QWidget):
    """Compact custom title bar for frameless dialogs (title + custom X button)."""
    HEIGHT = TitleBar.HEIGHT

    def __init__(self, dialog: QtWidgets.QWidget, title: str, close_tooltip: str = "Kapat"):
        super().__init__(dialog)
        self._dialog = dialog
        self._drag_pos = None
        self._orig = None
        self.setObjectName("dialogTitleBar")
        self.setFixedHeight(self.HEIGHT)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_StyledBackground, True)

        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 0, 0)
        lay.setSpacing(6)

        self.title_label = QtWidgets.QLabel(title)
        font = self.title_label.font()
        font.setBold(True)
        self.title_label.setFont(font)
        self.title_label.setStyleSheet("QLabel{background:transparent;}")
        lay.addWidget(self.title_label)
        lay.addStretch()

        self.btn_close = CaptionButton("close", close_tooltip, self)
        self.btn_close.clicked.connect(dialog.reject if hasattr(dialog, "reject") else dialog.close)
        lay.addWidget(self.btn_close)

    def set_title(self, title: str):
        self.title_label.setText(title)

    def mousePressEvent(self, e: QtGui.QMouseEvent):
        if e.button() == QtCore.Qt.MouseButton.LeftButton:
            self._drag_pos = e.globalPosition().toPoint()
            self._orig = self._dialog.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QtGui.QMouseEvent):
        if self._drag_pos is not None:
            self._dialog.move(self._orig + (e.globalPosition().toPoint() - self._drag_pos))
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QtGui.QMouseEvent):
        self._drag_pos = None
        super().mouseReleaseEvent(e)
