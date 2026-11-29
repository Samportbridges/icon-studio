"""界面通用组件：卡片、拖放区、模式选择卡、色板、图标预览。"""
from __future__ import annotations

from typing import Iterable, Sequence

from PIL import Image
from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from .qtimg import pil_to_pixmap


def refresh_style(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


class ChevronCombo(QComboBox):
    """下拉框：QComboBox 一旦被 QSS 定制边框，系统箭头就不再绘制，这里自己补一个。"""

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#7C8AA5"), 1.4))
        cx = self.width() - 14
        cy = self.height() // 2
        painter.drawPolyline([QPointF(cx - 4, cy - 2.5), QPointF(cx, cy + 2.5), QPointF(cx + 4, cy - 2.5)])
        painter.end()


class Card(QFrame):
    """白底圆角卡片，内部自带纵向布局。"""

    def __init__(self, title: str | None = None, parent: QWidget | None = None, spacing: int = 10):
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 12, 16, 12)
        self.body.setSpacing(9)
        if title:
            label = QLabel(title)
            label.setObjectName("SectionTitle")
            self.body.addWidget(label)


class StepCard(Card):
    """带序号标题的卡片。"""

    def __init__(self, step: int, title: str, hint: str = "", parent: QWidget | None = None):
        super().__init__(parent=parent)
        head = QHBoxLayout()
        head.setSpacing(8)
        no = QLabel(str(step))
        no.setObjectName("StepNo")
        no.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head.addWidget(no, 0)
        text = QVBoxLayout()
        text.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("SectionTitle")
        text.addWidget(t)
        if hint:
            h = QLabel(hint)
            h.setObjectName("Hint")
            text.addWidget(h)
        head.addLayout(text, 1)
        self.body.addLayout(head)


class DropZone(QFrame):
    """虚线拖放区域，点击也可触发选择。"""

    files_dropped = Signal(list)
    clicked = Signal()

    def __init__(self, title: str, hint: str, modes: str = "file", icon: str = "⬇", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(56)
        self._modes = modes  # "file" / "folder" / "any"
        self._active = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        glyph = QLabel(icon)
        glyph.setStyleSheet("color:#2F6BFF; font-size:18px;")
        glyph.setFixedWidth(22)
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(glyph)

        text = QVBoxLayout()
        text.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("DropTitle")
        self.hint_label = QLabel(hint)
        self.hint_label.setObjectName("DropHint")
        self.hint_label.setWordWrap(True)
        text.addWidget(self.title_label)
        text.addWidget(self.hint_label)
        layout.addLayout(text, 1)

    # -- 拖放 --------------------------------------------------------
    def _accepts(self, path: str) -> bool:
        import os

        if self._modes == "folder":
            return os.path.isdir(path)
        if self._modes == "file":
            return os.path.isfile(path)
        return os.path.exists(path)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls()]
            if any(self._accepts(p) for p in paths):
                self._active = True
                self.setProperty("active", True)
                refresh_style(self)
                event.acceptProposedAction()
                return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._active = False
        self.setProperty("active", False)
        refresh_style(self)

    def dropEvent(self, event):
        self._active = False
        self.setProperty("active", False)
        refresh_style(self)
        paths = [u.toLocalFile() for u in event.mimeData().urls() if self._accepts(u.toLocalFile())]
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class ModeCard(QFrame):
    """单选的模式卡片。"""

    clicked = Signal()

    def __init__(
        self,
        title: str,
        desc: str,
        badge: str = "",
        danger: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("ModeCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("checked", False)
        self.setMinimumHeight(58)

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(10)

        self.indicator = QLabel("○")
        self.indicator.setStyleSheet("color:#B7C1D4; font-size:15px;")
        self.indicator.setFixedWidth(18)
        self.indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.indicator)

        col = QVBoxLayout()
        col.setSpacing(2)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("ModeTitle")
        row.addWidget(self.title_label)
        if badge:
            b = QLabel(badge)
            b.setObjectName("ModeBadgeDanger" if danger else "ModeBadge")
            b.setFixedHeight(18)
            row.addWidget(b, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch(1)
        col.addLayout(row)
        d = QLabel(desc)
        d.setObjectName("ModeDesc")
        d.setWordWrap(True)
        col.addWidget(d)
        root.addLayout(col, 1)

    def set_checked(self, checked: bool) -> None:
        self.setProperty("checked", bool(checked))
        self.indicator.setText("●" if checked else "○")
        self.indicator.setStyleSheet(
            "color:#2F6BFF; font-size:15px;" if checked else "color:#B7C1D4; font-size:15px;"
        )
        refresh_style(self)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class SwatchBar(QWidget):
    """一排颜色小方块。"""

    color_selected = Signal(str)

    def __init__(self, colors: Sequence[str], parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.buttons: list[QPushButton] = []
        for hexcolor in colors:
            b = QPushButton()
            b.setObjectName("Swatch")
            b.setFixedSize(24, 24)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(hexcolor)
            b.setStyleSheet(f"background:{hexcolor}; border-radius:7px;")
            b.clicked.connect(lambda _=False, c=hexcolor: self.select(c))
            layout.addWidget(b)
            self.buttons.append(b)
        layout.addStretch(1)
        self._colors = list(colors)
        self._selected = ""

    def select(self, hexcolor: str) -> None:
        self._selected = hexcolor
        for b, c in zip(self.buttons, self._colors):
            b.setProperty("selected", c.lower() == hexcolor.lower())
            border = "2px solid #101828" if c.lower() == hexcolor.lower() else "none"
            b.setStyleSheet(f"background:{c}; border-radius:7px; border:{border};")
        self.color_selected.emit(hexcolor)

    def current(self) -> str:
        return self._selected


def icon_strip(images: Iterable[tuple[int, Image.Image]], height: int = 56, gap: int = 14) -> QPixmap:
    """把多个尺寸的图标横向拼成一张预览图。"""
    items = []
    for size, img in images:
        pix = pil_to_pixmap(img, size)
        items.append((max(size, pix.width()), pix))
    width = sum(w for w, _ in items) + gap * (len(items) - 1) + 8
    canvas = QPixmap(max(width, 10), height)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    x = 4
    for w, pix in items:
        y = (height - pix.height()) // 2
        painter.drawPixmap(x + (w - pix.width()) // 2, y, pix)
        x += w + gap
    painter.end()
    return canvas


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def muted(text: str, size: int = 11) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Hint")
    label.setWordWrap(True)
    return label
