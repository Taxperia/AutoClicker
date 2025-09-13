from PySide6 import QtGui, QtCore
try:
    from PySide6.QtSvg import QSvgRenderer
    _SVG_OK = True
except Exception:
    _SVG_OK = False

def recolor_svg_icon(path: str, color: str, size: int = 20) -> QtGui.QIcon:
    """
    Path tek renkli bir svg ise renk üzerine basılır.
    """
    if not _SVG_OK:
        return QtGui.QIcon(path)  # fallback
    renderer = QSvgRenderer(path)
    pm = QtGui.QPixmap(size, size)
    pm.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pm)
    renderer.render(painter)
    painter.setCompositionMode(QtGui.QPainter.CompositionMode_SourceIn)
    painter.fillRect(pm.rect(), QtGui.QColor(color))
    painter.end()
    return QtGui.QIcon(pm)