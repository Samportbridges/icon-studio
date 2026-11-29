"""PIL ↔ Qt 图像转换小工具。"""
from __future__ import annotations

from PIL import Image
from PySide6.QtGui import QImage, QPixmap


def pil_to_qimage(img: Image.Image) -> QImage:
    img = img.convert("RGBA")
    data = img.tobytes("raw", "RGBA")
    qimg = QImage(data, img.width, img.height, img.width * 4, QImage.Format.Format_RGBA8888)
    return qimg.copy()


def pil_to_pixmap(img: Image.Image, size: int | None = None) -> QPixmap:
    qimg = pil_to_qimage(img)
    pix = QPixmap.fromImage(qimg)
    if size:
        from PySide6.QtCore import Qt

        pix = pix.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return pix
