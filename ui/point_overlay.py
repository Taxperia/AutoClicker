"""Ekran üzerinde sürüklenebilir tıklama noktaları (yuvarlaklar)."""
from typing import Callable, List, Optional

from PySide6 import QtCore, QtGui, QtWidgets


# ----------------------------------------------------------------------
# Koordinat dönüşümü: Qt mantıksal piksel <-> fiziksel piksel (pynput)
# Qt6 Windows'ta ekranın sol-üst köşesi fiziksel, boyutu ölçeklenmiş verilir.
# ----------------------------------------------------------------------
def logical_to_physical(pt: QtCore.QPoint) -> QtCore.QPoint:
    screen = QtGui.QGuiApplication.screenAt(pt) or QtGui.QGuiApplication.primaryScreen()
    g = screen.geometry()
    dpr = screen.devicePixelRatio()
    return QtCore.QPoint(round(g.x() + (pt.x() - g.x()) * dpr), round(g.y() + (pt.y() - g.y()) * dpr))


def physical_to_logical(x: int, y: int) -> QtCore.QPoint:
    for screen in QtGui.QGuiApplication.screens():
        g = screen.geometry()
        dpr = screen.devicePixelRatio()
        if g.x() <= x < g.x() + g.width() * dpr and g.y() <= y < g.y() + g.height() * dpr:
            return QtCore.QPoint(round(g.x() + (x - g.x()) / dpr), round(g.y() + (y - g.y()) / dpr))
    screen = QtGui.QGuiApplication.primaryScreen()
    dpr = screen.devicePixelRatio()
    return QtCore.QPoint(round(x / dpr), round(y / dpr))


class PointMarker(QtWidgets.QWidget):
    """Tek bir yuvarlak. Merkezi tıklama noktasıdır."""
    SIZE = 46
    moved = QtCore.Signal(int, int)      # yeni fiziksel merkez
    deleteRequested = QtCore.Signal()

    def __init__(self, index: int, color: str = "#4E8AF7"):
        super().__init__(None)
        self.index = index
        self.color = QtGui.QColor(color)
        self._drag_off: Optional[QtCore.QPoint] = None
        self._running = False
        self._base_flags = (
            QtCore.Qt.WindowType.FramelessWindowHint
            | QtCore.Qt.WindowType.Tool
            | QtCore.Qt.WindowType.WindowStaysOnTopHint
            | QtCore.Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setWindowFlags(self._base_flags)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(QtCore.Qt.CursorShape.SizeAllCursor)

    # -- konum
    def set_physical_center(self, x: int, y: int):
        c = physical_to_logical(x, y)
        self.move(c.x() - self.SIZE // 2, c.y() - self.SIZE // 2)

    def physical_center(self) -> QtCore.QPoint:
        return logical_to_physical(self.geometry().center())

    def set_index(self, i: int):
        self.index = i
        self.update()

    def set_running(self, running: bool):
        """Çalışırken tıklamalar yuvarlağın içinden geçsin (click-through)."""
        if running == self._running:
            return
        self._running = running
        visible = self.isVisible()
        flags = self._base_flags
        if running:
            flags |= QtCore.Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        if visible:
            self.show()
        self.update()

    # -- çizim
    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        r = QtCore.QRectF(3, 3, self.SIZE - 6, self.SIZE - 6)
        fill = QtGui.QColor(self.color)
        fill.setAlpha(90 if self._running else 150)
        p.setBrush(fill)
        p.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 230), 2))
        p.drawEllipse(r)
        # merkez artı işareti
        c = r.center()
        p.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 200), 1))
        p.drawLine(QtCore.QPointF(c.x() - 4, c.y()), QtCore.QPointF(c.x() + 4, c.y()))
        p.drawLine(QtCore.QPointF(c.x(), c.y() - 4), QtCore.QPointF(c.x(), c.y() + 4))
        f = p.font()
        f.setBold(True)
        f.setPointSize(9)
        p.setFont(f)
        p.setPen(QtGui.QColor("#ffffff"))
        p.drawText(QtCore.QRectF(0, 2, self.SIZE, 16), QtCore.Qt.AlignmentFlag.AlignHCenter, str(self.index + 1))

    # -- sürükleme
    def mousePressEvent(self, e: QtGui.QMouseEvent):
        if e.button() == QtCore.Qt.MouseButton.LeftButton:
            self._drag_off = e.position().toPoint()
        elif e.button() == QtCore.Qt.MouseButton.RightButton:
            self.deleteRequested.emit()

    def mouseMoveEvent(self, e: QtGui.QMouseEvent):
        if self._drag_off is not None:
            self.move(e.globalPosition().toPoint() - self._drag_off)

    def mouseReleaseEvent(self, e: QtGui.QMouseEvent):
        if self._drag_off is not None:
            self._drag_off = None
            c = self.physical_center()
            self.moved.emit(c.x(), c.y())


class PointOverlayManager(QtCore.QObject):
    """Nokta listesiyle yuvarlakları senkron tutar."""
    pointMoved = QtCore.Signal(int, int, int)   # index, x, y
    pointDeleteRequested = QtCore.Signal(int)

    COLORS = ["#4E8AF7", "#E0475B", "#2FB57A", "#F2A33A", "#9B5DE5",
              "#14B8C4", "#E85D9E", "#8AB83F", "#F25F3A", "#5D7BE5"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.markers: List[PointMarker] = []
        self.visible = True
        self._running = False

    def sync(self, points: List[dict]):
        while len(self.markers) > len(points):
            m = self.markers.pop()
            m.close()
            m.deleteLater()
        while len(self.markers) < len(points):
            i = len(self.markers)
            m = PointMarker(i, self.COLORS[i % len(self.COLORS)])
            m.moved.connect(lambda x, y, mk=m: self.pointMoved.emit(mk.index, x, y))
            m.deleteRequested.connect(lambda mk=m: self.pointDeleteRequested.emit(mk.index))
            m.set_running(self._running)
            self.markers.append(m)
        for i, (m, p) in enumerate(zip(self.markers, points)):
            m.set_index(i)
            m.color = QtGui.QColor(self.COLORS[i % len(self.COLORS)])
            m.set_physical_center(int(p.get("x", 0)), int(p.get("y", 0)))
            m.setVisible(self.visible and p.get("enabled", True))
            m.update()

    def set_visible(self, on: bool, points: List[dict]):
        self.visible = on
        self.sync(points)

    def set_running(self, running: bool):
        self._running = running
        for m in self.markers:
            m.set_running(running)

    def close_all(self):
        for m in self.markers:
            m.close()
            m.deleteLater()
        self.markers = []
