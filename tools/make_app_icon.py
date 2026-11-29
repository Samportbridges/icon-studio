"""把生成的方形原图处理成带透明圆角的 app.ico。"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from core.imageutil import make_ico  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "resources" / "_app_raw.png"
OUT = ROOT / "resources" / "app.ico"
PREVIEW = ROOT / "resources" / "app_preview.png"


def main() -> int:
    img = Image.open(RAW).convert("RGB")
    # 找非白内容区域
    w, h = img.size
    px = img.load()
    left, top, right, bottom = w, h, 0, 0
    step = max(1, w // 512)
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b = px[x, y]
            if not (r > 242 and g > 242 and b > 242):
                left, top = min(left, x), min(top, y)
                right, bottom = max(right, x), max(bottom, y)
    if right <= left or bottom <= top:
        left, top, right, bottom = 0, 0, w, h
    pad = int((right - left) * 0.012)
    box = (max(0, left - pad), max(0, top - pad), min(w, right + pad), min(h, bottom + pad))
    img = img.crop(box).convert("RGBA")
    size = 1024
    img = img.resize((size, size), Image.LANCZOS)

    # 圆角蒙版，去掉外部白底
    mask = Image.new("L", (size, size), 0)
    radius = int(size * 0.205)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=255)
    img.putalpha(mask)

    img.resize((512, 512), Image.LANCZOS).save(PREVIEW)
    make_ico(img, OUT, padding_ratio=0.0)
    print(f"app.ico {OUT.stat().st_size // 1024} KB, 预览 {PREVIEW.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
