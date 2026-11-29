"""绘制应用图标母版并生成多尺寸 app.ico（不依赖任何外部素材）。

设计：蓝色圆角磁贴 + 纸白色立体文件夹 + 斜置画笔（蓝色笔毛）+ 星芒。
贴切在于「这个工具就是把程序 / 文件夹的外观换成你想要的图」：
形状大块、边缘硬，16–32 px 也能认出是「文件夹 + 画笔」。
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "resources"

S = 1024          # 母版边长
SS = 4            # 超采样倍数
W = S * SS

ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def px(v: float) -> float:
    """0..1 的归一化坐标 → 画布像素。"""
    return v * W


def lin_grad(size: int, c0: str, c1: str, angle: float) -> Image.Image:
    """线性渐变（低分辨率生成再放大，平滑且便宜）。"""
    rgb0 = tuple(int(c0[i:i + 2], 16) for i in (1, 3, 5))
    rgb1 = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    n = 512
    small = Image.new("RGB", (n, n))
    dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    span = abs(dx) * (n - 1) + abs(dy) * (n - 1)
    ox, oy = (0 if dx >= 0 else n - 1), (0 if dy >= 0 else n - 1)
    for y in range(n):
        for x in range(n):
            t = ((x - ox) * dx + (y - oy) * dy) / span
            t = min(max(t, 0.0), 1.0)
            small.putpixel((x, y), tuple(int(round(rgb0[i] + (rgb1[i] - rgb0[i]) * t)) for i in range(3)))
    return small.resize((size, size), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(0.5))


def rounded_mask(size: int, box, radius: float) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=radius, fill=255)
    return mask


def thick_segment(draw: ImageDraw.ImageDraw, p0, p1, w0, w1, fill) -> None:
    """两端平齐的锥形粗线段（画笔的笔杆 / 箍 / 笔毛都用它）。"""
    x0, y0 = p0
    x1, y1 = p1
    length = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    nx, ny = -uy, ux
    steps = 96
    left, right = [], []
    for i in range(steps + 1):
        t = i / steps
        w = (w0 + (w1 - w0) * t) / 2
        cx, cy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        left.append((cx + nx * w, cy + ny * w))
        right.append((cx - nx * w, cy - ny * w))
    draw.polygon(left + right[::-1], fill=fill)


def sparkle(draw: ImageDraw.ImageDraw, cx, cy, r, fill) -> None:
    k = 0.2
    pts = []
    for i in range(4):
        ang = math.pi / 2 * i
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        ang2 = ang + math.pi / 4
        pts.append((cx + math.cos(ang2) * r * k, cy + math.sin(ang2) * r * k))
    draw.polygon(pts, fill=fill)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def midpoint(p0, p1, t: float = 0.5):
    return (lerp(p0[0], p1[0], t), lerp(p0[1], p1[1], t))


def normal(p0, p1):
    """p0→p1 的单位法向。"""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    return (-dy / length, dx / length)


def capsule(draw: ImageDraw.ImageDraw, p0, p1, w: float, fill) -> None:
    """两端带半圆的胶囊线条。"""
    thick_segment(draw, p0, p1, w, w, fill)
    r = w / 2
    for p in (p0, p1):
        draw.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=fill)


def _circle(center, r: float):
    return (center[0] - r, center[1] - r, center[0] + r, center[1] + r)


def grow_box(box, factor: float):
    """以画面中心为基准放大矩形（用于小尺寸简化版的文件夹）。"""
    cx, cy = 0.5 * W, 0.53 * W
    return tuple(
        c + (v - c) * factor for c, v in zip((cx, cy, cx, cy), box)
    )


def build_master(simple: bool = False) -> Image.Image:
    """simple=True 时只画蓝底 + 白文件夹，供 16–32 px 使用。"""
    # ---------------- 磁贴 ----------------
    canvas = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    tile_box = (px(0.035), px(0.035), px(0.965), px(0.965))
    colors = ("#4C93FF", "#1B39B4") if simple else ("#4A93FF", "#1230B4")
    canvas.paste(lin_grad(W, colors[0], colors[1], angle=58).convert("RGBA"),
                 (0, 0), rounded_mask(W, tile_box, px(0.205)))

    if not simple:
        # 左上柔光（限制在磁贴内）
        glow = Image.new("L", (W, W), 0)
        ImageDraw.Draw(glow).ellipse((px(-0.22), px(-0.32), px(0.6), px(0.46)), fill=255)
        glow = glow.filter(ImageFilter.GaussianBlur(px(0.11)))
        glow = Image.composite(glow, Image.new("L", (W, W), 0), rounded_mask(W, tile_box, px(0.205)))
        canvas.paste(Image.new("RGBA", (W, W), (255, 255, 255, 255)), (0, 0), glow.point(lambda v: v * 22 // 255))

        # 右下压暗
        dark = Image.new("L", (W, W), 0)
        ImageDraw.Draw(dark).ellipse((px(0.42), px(0.52), px(1.3), px(1.3)), fill=255)
        dark = dark.filter(ImageFilter.GaussianBlur(px(0.15)))
        dark = Image.composite(dark, Image.new("L", (W, W), 0), rounded_mask(W, tile_box, px(0.205)))
        canvas.paste(Image.new("RGBA", (W, W), (8, 24, 96, 255)), (0, 0), dark.point(lambda v: v * 34 // 255))

        # 内侧高光边
        rim = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        inset = px(0.005)
        ImageDraw.Draw(rim).rounded_rectangle(
            (tile_box[0] + inset, tile_box[1] + inset, tile_box[2] - inset, tile_box[3] - inset),
            radius=px(0.2), outline=(255, 255, 255, 60), width=int(px(0.0045)),
        )
        canvas.alpha_composite(rim)

    # ---------------- 文件夹 ----------------
    tab_box = (px(0.166), px(0.262), px(0.45), px(0.41))
    back_box = (px(0.166), px(0.315), px(0.834), px(0.735))
    front_box = (px(0.128), px(0.418), px(0.872), px(0.778))
    if simple:
        tab_box, back_box, front_box = (grow_box(b, 1.16) for b in (tab_box, back_box, front_box))

    # 投影
    sh = Image.new("L", (W, W), 0)
    shd = ImageDraw.Draw(sh)
    shd.rounded_rectangle((tab_box[0], tab_box[1], back_box[2], back_box[3]), radius=px(0.028), fill=255)
    shd.rounded_rectangle((front_box[0], front_box[1], front_box[2], front_box[3]), radius=px(0.036), fill=255)
    sh = sh.filter(ImageFilter.GaussianBlur(px(0.026)))
    sh = offset_mask(sh, dx=int(px(0.006)), dy=int(px(0.016)))
    canvas.paste(Image.new("RGBA", (W, W), (2, 10, 52, 255)), (0, 0), sh.point(lambda v: v * 150 // 255))

    # 背板 + 标签页
    back = lin_grad(W, "#E4F0FF", "#C6DCFF", angle=90).convert("RGBA")
    canvas.paste(back, (0, 0), rounded_mask(W, (tab_box[0], tab_box[1], tab_box[2], back_box[3]), px(0.026)))
    canvas.paste(back, (0, 0), rounded_mask(W, back_box, px(0.03)))

    # 前板
    front = lin_grad(W, "#FFFFFF", "#EAF3FF", angle=90).convert("RGBA")
    canvas.paste(front, (0, 0), rounded_mask(W, front_box, px(0.036)))
    fd = ImageDraw.Draw(canvas)
    fd.rounded_rectangle(front_box, radius=px(0.036), outline=(255, 255, 255, 200), width=int(px(0.005)))

    if not simple:
        # 前板左上的一抹斜向柔光，避免大片死白
        fmask = rounded_mask(W, front_box, px(0.036))
        sheen = Image.new("L", (W, W), 0)
        thick_segment(ImageDraw.Draw(sheen), (px(0.03), px(0.56)), (px(0.62), px(0.30)),
                      px(0.20), px(0.20), 255)
        sheen = sheen.filter(ImageFilter.GaussianBlur(px(0.045)))
        sheen = Image.composite(sheen, Image.new("L", (W, W), 0), fmask)
        canvas.paste(Image.new("RGBA", (W, W), (255, 255, 255, 255)), (0, 0), sheen.point(lambda v: v * 46 // 255))

    # 前板顶部的接缝阴影
    seam = Image.new("L", (W, W), 0)
    ImageDraw.Draw(seam).rounded_rectangle(
        (front_box[0], front_box[1] - px(0.004), front_box[2], front_box[1] + px(0.012)), radius=px(0.008), fill=255)
    seam = seam.filter(ImageFilter.GaussianBlur(px(0.012)))
    canvas.paste(Image.new("RGBA", (W, W), (16, 38, 100, 255)), (0, 0), seam.point(lambda v: v * 30 // 255))

    if simple:
        return canvas

    # ---------------- 画笔（放在文件夹右上角，比例收小，别抢主体） ----------------
    A = (px(0.905), px(0.895))
    M = (px(0.725), px(0.672))
    N = (px(0.683), px(0.615))
    B = (px(0.600), px(0.500))
    unit = normal(M, N)

    # 画笔整体画在独立图层上，最后统一取描边 + 投影，接缝干净
    brush = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    b = ImageDraw.Draw(brush)
    # 笔毛：宽头扁刷，尖端收窄但不收成尖锥
    thick_segment(b, N, B, px(0.056), px(0.018), (238, 100, 30, 255))
    b.ellipse(_circle(N, px(0.028)), fill=(238, 100, 30, 255))
    b.ellipse(_circle(B, px(0.009)), fill=(238, 100, 30, 255))
    thick_segment(b, (N[0] - unit[0] * px(0.010), N[1] - unit[1] * px(0.010)),
                  (B[0] - unit[0] * px(0.004), B[1] - unit[1] * px(0.004)),
                  px(0.024), px(0.008), (255, 165, 78, 255))
    # 笔杆（先画，末端会被金属箍盖住）
    capsule(b, A, M, px(0.052), (255, 255, 255, 255))
    # 金属箍（最后画：两端圆头同时盖住笔毛与笔杆的接缝）
    capsule(b, M, N, px(0.06), (198, 218, 247, 255))

    # 投影
    alpha = brush.getchannel("A")
    sh = alpha.filter(ImageFilter.GaussianBlur(px(0.014)))
    sh = offset_mask(sh, dx=int(px(0.011)), dy=int(px(0.013)))
    canvas.paste(Image.new("RGBA", (W, W), (2, 10, 52, 255)), (0, 0), sh.point(lambda v: v * 115 // 255))

    # 描边：把 alpha 膨胀一圈再减掉本体，得到均匀的 1px 边（白笔杆压在白文件夹上也有轮廓）
    dilated = alpha.filter(ImageFilter.MaxFilter(9))
    ring = ImageChops.subtract(dilated, alpha)
    border = Image.new("RGBA", (W, W), (150, 175, 226, 255))
    border.putalpha(ring.point(lambda v: v * 200 // 255))
    canvas.alpha_composite(border)
    canvas.alpha_composite(brush)

    # ---------------- 星芒 ----------------
    star = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    sd = ImageDraw.Draw(star)
    sparkle(sd, px(0.225), px(0.235), px(0.058), (255, 255, 255, 235))
    canvas.alpha_composite(star)

    return canvas


def offset_mask(mask: Image.Image, dx: int = 0, dy: int = 0) -> Image.Image:
    """把蒙版平移，越界部分丢弃。"""
    out = Image.new("L", mask.size, 0)
    out.paste(mask, (dx, dy))
    return out


def main() -> int:
    master = build_master().resize((S, S), Image.Resampling.LANCZOS)
    master.save(RES / "app_icon_master.png")

    # 小尺寸（≤32）用简化版：只留蓝底 + 白文件夹，16 px 才不会糊成一团亮边
    simple = build_master(simple=True).resize((256, 256), Image.Resampling.LANCZOS)

    def size_image(size: int) -> Image.Image:
        src = simple if size <= 32 else master
        return src.resize((size, size), Image.Resampling.LANCZOS)

    images = [(s, size_image(s)) for s in ICO_SIZES]
    base = dict(images)[256]
    extras = [im for s, im in images if s != 256]
    base.save(RES / "app.ico", sizes=[(s, s) for s in ICO_SIZES], append_images=extras)
    master.resize((512, 512), Image.Resampling.LANCZOS).save(RES / "app_preview.png")

    # 预览条：大图 + 各真实尺寸（小尺寸放大到 128 便于肉眼判断可读性）
    sheet = Image.new("RGBA", (1220, 400), (245, 247, 251, 255))
    sheet.alpha_composite(master.resize((320, 320), Image.Resampling.LANCZOS), (30, 40))
    x = 400
    for size in (16, 24, 32, 48, 64, 128, 256):
        thumb = size_image(size)
        scale = max(1, 128 // size)
        shown = thumb.resize((size * scale, size * scale), Image.Resampling.NEAREST)
        sheet.alpha_composite(shown, (x, 130))
        x += shown.width + 28
    sheet.save(ROOT / "build" / "icon_sheet.png")
    print("已生成 app.ico（多尺寸，≤32 用简化版） / app_icon_master.png / app_preview.png / build/icon_sheet.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
