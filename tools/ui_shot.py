"""离屏渲染界面截图，用于开发期检查布局。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ui.main_window import MainWindow  # noqa: E402
from ui.theme import QSS  # noqa: E402

OUT = ROOT / "build" / "shots"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(QSS)
    win = MainWindow()
    win.resize(1120, 800)
    win.show()
    app.processEvents()

    win.grab().save(str(OUT / "page_program_empty.png"))

    # 填充示例数据
    page = win.pages[0]
    sample_dir = ROOT / "build" / "samples"
    sample_dir.mkdir(parents=True, exist_ok=True)
    img = sample_dir / "demo.png"
    if not img.exists():
        from PIL import Image, ImageDraw

        im = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((60, 60, 540, 540), fill=(47, 107, 255, 255))
        d.polygon([(300, 150), (360, 300), (520, 310), (395, 405), (430, 555),
                  (300, 470), (170, 555), (205, 405), (80, 310), (240, 300)], fill=(255, 255, 255, 255))
        im.save(img)

    page.add_targets([str(Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"),
                      str(Path(os.environ["SystemRoot"]) / "System32" / "mspaint.exe")])
    page.set_image_from_paths([str(img)])
    page.set_mode("copy")
    app.processEvents()
    app.processEvents()
    win.grab().save(str(OUT / "page_program_filled.png"))

    win.switch_page(1)
    folder_page = win.pages[1]
    folder_page.set_folders([str(ROOT)])
    folder_page.on_color("#7C5CFF")
    app.processEvents()
    app.processEvents()
    win.grab().save(str(OUT / "page_folder_color.png"))

    folder_page.set_image_from_paths([str(img)])
    app.processEvents()
    app.processEvents()
    win.grab().save(str(OUT / "page_folder_image.png"))

    win.switch_page(2)
    app.processEvents()
    win.grab().save(str(OUT / "page_about.png"))
    print("shots saved:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
