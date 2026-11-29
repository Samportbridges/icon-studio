"""图片处理：任意格式读取、规范化、多尺寸 ICO 生成、文件夹图标渲染。"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Iterable, Optional

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .paths import ICON_SIZES

RASTER_EXTS = {
    ".png", ".jpg", ".jpeg", ".jpe", ".jfif", ".bmp", ".dib", ".gif",
    ".webp", ".tif", ".tiff", ".ico", ".icns", ".avif", ".heic", ".heif",
}
VECTOR_EXTS = {".svg", ".svgz"}
SUPPORTED_EXTS = RASTER_EXTS | VECTOR_EXTS


def is_supported(path: str | Path) -> bool:
    return Path(path).suffix.lower() in SUPPORTED_EXTS


def _qimage_to_pil(qimg) -> Image.Image:
    """把 QImage 转成 PIL.Image，兼容 PySide6 的 memoryview 返回。"""
    from PySide6.QtGui import QImage

    buf = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h, stride = buf.width(), buf.height(), buf.bytesPerLine()
    try:
        raw = bytes(buf.bits())
    except TypeError:  # 某些绑定返回 sip 风格指针
        raw = bytes(buf.constBits())
    if stride != w * 4:
        rows = [raw[y * stride : y * stride + w * 4] for y in range(h)]
        raw = b"".join(rows)
    return Image.frombytes("RGBA", (w, h), raw)


def _render_svg(path: Path, master: int = 512) -> Image.Image:
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    renderer = QSvgRenderer(QByteArray(path.read_bytes()))
    if not renderer.isValid():
        raise ValueError("SVG 文件无法解析")
    size = renderer.defaultSize()
    w, h = (size.width(), size.height()) if size.width() > 0 else (master, master)
    scale = master / max(w, h)
    w, h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))

    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, w, h))
    painter.end()
    if QGuiApplication.instance() is None:
        pass  # 由调用方保证已有 Qt 应用实例
    return _qimage_to_pil(img)


def load_any_image(path: str | Path, master: int = 512) -> Image.Image:
    """读取任意支持的图片格式，统一返回 RGBA 模式。"""
    p = Path(path)
    ext = p.suffix.lower()
    if ext in VECTOR_EXTS:
        img = _render_svg(p, master)
    else:
        img = Image.open(p)
        try:
            img.seek(0)  # 动图取第一帧
        except Exception:
            pass
        img = img.convert("RGBA")
    return img


def fit_square(img: Image.Image, size: int, padding_ratio: float = 0.02) -> Image.Image:
    """裁剪透明边后等比缩放并居中放到透明正方形画布上。"""
    img = img.convert("RGBA")
    bbox = img.getchannel("A").getbbox() or (0, 0, img.width, img.height)
    img = img.crop(bbox)
    inner = max(1, int(size * (1 - padding_ratio * 2)))
    ratio = min(inner / img.width, inner / img.height)
    new_size = (max(1, int(img.width * ratio)), max(1, int(img.height * ratio)))
    img = img.resize(new_size, Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(img, ((size - new_size[0]) // 2, (size - new_size[1]) // 2))
    return canvas


# ---------------------------------------------------------------- 风格化

STYLES: list[tuple[str, str]] = [
    ("original", "原图"),
    ("flat", "扁平化"),
    ("outline", "白色描边"),
    ("mono", "单色剪影"),
    ("rounded", "圆角图片"),
]

STYLE_HINTS = {
    "original": "保持图片原样，只做裁边和缩放",
    "flat": "压掉渐变的中间层次，只留纯色块，接近扁平化图标",
    "outline": "沿轮廓加一圈白边，深色背景、小尺寸下更清楚",
    "mono": "把图形压成单色剪影，颜色跟下面选的主题色一致",
    "rounded": "整张图片铺满正方形，只把四个角裁成圆角（透明），不是垫一块圆角底色",
}


def _cover_square(img: Image.Image, size: int) -> Image.Image:
    """把图片按「填满」方式裁成正方形：缩放到覆盖正方形，居中裁掉多出来的部分。"""
    img = img.convert("RGBA")
    bbox = img.getchannel("A").getbbox() or (0, 0, img.width, img.height)
    img = img.crop(bbox)
    ratio = max(size / img.width, size / img.height)
    resized = img.resize(
        (max(1, int(round(img.width * ratio))), max(1, int(round(img.height * ratio)))), Image.LANCZOS
    )
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(resized, ((size - resized.width) // 2, (size - resized.height) // 2))
    return out


def stylize(img: Image.Image, style: str = "original", color: str = "#2F6BFF") -> Image.Image:
    """按指定风格处理图片，返回 RGBA 图。original 表示不做任何处理。"""
    img = img.convert("RGBA")
    if not style or style == "original":
        return img

    size = img.size
    alpha = img.getchannel("A")

    if style == "flat":
        # 量化到 10 色并关掉抖动，渐变会被压成几块纯色（扁平化的核心手感）
        rgb = img.convert("RGB")
        quant = rgb.quantize(
            colors=10,
            method=Image.Quantize.MEDIANCUT,
            dither=Image.Dither.NONE,
        ).convert("RGB")
        out = quant.convert("RGBA")
        out.putalpha(alpha)
        return out

    if style == "outline":
        radius = max(3, int(min(size) * 0.035))
        radius = radius if radius % 2 else radius + 1
        solid = alpha.point(lambda v: 255 if v > 40 else 0)
        grown = solid.filter(ImageFilter.MaxFilter(radius))
        ring = ImageChops.subtract(grown, solid)
        halo = Image.new("RGBA", size, (255, 255, 255, 0))
        halo.putalpha(ring)
        return Image.alpha_composite(halo, img)

    if style == "mono":
        if alpha.getextrema() == (255, 255):
            # 完全不透明的照片没有可用轮廓，改用亮度二值化保住形状
            mask = img.convert("L").point(lambda v: 255 if v > 110 else 0)
        else:
            mask = alpha.point(lambda v: 255 if v > 40 else 0)
        flat = Image.new("RGBA", size, _hex_to_rgb(color))
        flat.putalpha(mask)
        return flat

    if style == "rounded":
        # 整张图片铺满正方形，只裁四角，不垫底色
        side = max(size)
        square = _cover_square(img, side)
        radius = int(side * 0.18)
        mask = Image.new("L", (side, side), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, side - 1, side - 1], radius=radius, fill=255)
        alpha = ImageChops.multiply(square.getchannel("A"), mask)
        square.putalpha(alpha)
        return square

    return img


def make_ico(    src: str | Path | Image.Image,
    out_path: str | Path,
    sizes: Iterable[int] = ICON_SIZES,
    padding_ratio: float = 0.02,
) -> Path:
    """把任意图片写成多尺寸 ICO（256 以上按 PNG 压缩）。"""
    sizes = sorted({int(s) for s in sizes if 1 <= int(s) <= 256}, reverse=True)
    if not sizes:
        raise ValueError("图标尺寸列表为空")
    img = src if isinstance(src, Image.Image) else load_any_image(src)
    master = fit_square(img, max(sizes), padding_ratio)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    master.save(out, format="ICO", sizes=[(s, s) for s in sizes])
    return out


# ---------------------------------------------------------------- 文件夹图标


def _mix(c1: tuple, c2: tuple, t: float) -> tuple:
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


def _gradient(size: int, top: tuple, bottom: tuple) -> Image.Image:
    grad = Image.new("RGBA", (1, size))
    for y in range(size):
        grad.putpixel((0, y), _mix(top, bottom, y / max(1, size - 1)))
    return grad.resize((size, size), Image.NEAREST)


def _hex_to_rgb(value: str) -> tuple:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4)) + (255,)


def render_folder_icon(
    size: int = 256,
    color: Optional[str] = None,
    image: Optional[Image.Image] = None,
) -> Image.Image:
    """用颜色或图片渲染一个立体感的文件夹图标。"""
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    base = _hex_to_rgb(color) if color else (75, 144, 234, 255)

    tab_box = (0.055 * s, 0.155 * s, 0.445 * s, 0.445 * s)
    body_box = (0.035 * s, 0.265 * s, 0.965 * s, 0.905 * s)
    tab_r = 0.07 * s
    body_r = 0.105 * s

    # 底部阴影，小尺寸下会显得糊，仅在较大尺寸添加
    if s >= 48:
        shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(shadow)
        d.rounded_rectangle(
            (body_box[0] + 0.01 * s, body_box[1] + 0.03 * s, body_box[2], body_box[3] + 0.03 * s),
            radius=body_r, fill=(0, 0, 0, 70),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(0.035 * s))
        img.alpha_composite(shadow)

    # 标签页（比主体略深）
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(tab_box, radius=tab_r, fill=_mix(base, (0, 0, 0), 0.10)[:3] + (255,))

    # 主体：图片模式先贴图，再叠色感
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle(body_box, radius=body_r, fill=255)

    if image is not None:
        bw = body_box[2] - body_box[0]
        bh = body_box[3] - body_box[1]
        cover = image.convert("RGBA")
        bbox = cover.getchannel("A").getbbox() or (0, 0, cover.width, cover.height)
        cover = cover.crop(bbox)
        ratio = max(bw / cover.width, bh / cover.height)
        resized = cover.resize((max(1, int(cover.width * ratio)), max(1, int(cover.height * ratio))), Image.LANCZOS)
        layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        left = int(body_box[0] + (bw - resized.width) / 2)
        top = int(body_box[1] + (bh - resized.height) / 2)
        layer.alpha_composite(resized, (left, top))
        body = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        body.paste(layer, (0, 0), mask)
    else:
        grad = _gradient(s, _mix(base, (255, 255, 255), 0.28), _mix(base, (0, 0, 0), 0.12))
        body = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        body.paste(grad, (0, 0), mask)

    # 顶部高光
    sheen = Image.new("RGBA", (s, s), (255, 255, 255, 0))
    sd = ImageDraw.Draw(sheen)
    sd.rounded_rectangle(
        (body_box[0] + 0.02 * s, body_box[1] + 0.015 * s, body_box[2] - 0.02 * s, body_box[1] + 0.13 * s),
        radius=0.055 * s, fill=(255, 255, 255, 46),
    )
    sheen.putalpha(Image.composite(sheen.getchannel("A"), Image.new("L", (s, s), 0), mask))
    body.alpha_composite(sheen)

    img.alpha_composite(body)

    # 描边
    if s >= 32:
        edge = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ed = ImageDraw.Draw(edge)
        ed.rounded_rectangle(body_box, radius=body_r, outline=_mix(base, (0, 0, 0), 0.30)[:3] + (190,), width=max(1, int(s * 0.012)))
        img.alpha_composite(edge)
    return img


def make_folder_ico(
    out_path: str | Path,
    color: Optional[str] = None,
    image_path: Optional[str | Path] = None,
    image=None,
) -> Path:
    img = image if image is not None else (load_any_image(image_path) if image_path else None)
    master = render_folder_icon(256, color=color, image=img)
    return make_ico(master, out_path, padding_ratio=0.0)
