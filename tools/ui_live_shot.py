"""真实平台上逐页截图，用于确认字体与最终效果（会短暂弹出窗口）。"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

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
    win.show()

    def pump(rounds: int = 40) -> None:
        for _ in range(rounds):
            app.processEvents()
            time.sleep(0.01)

    def shot(name: str) -> None:
        pump()
        win.grab().save(str(OUT / name))

    sample = ROOT / "build" / "samples" / "demo.png"
    page = win.pages[0]
    page.add_targets([str(Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe")])
    if sample.is_file():
        page.set_image_from_paths([str(sample)])
    page.set_mode("copy")
    shot("live_program.png")

    page.style_combo.setCurrentIndex(page.style_combo.findData("mono"))
    shot("live_program_mono.png")

    page.style_combo.setCurrentIndex(page.style_combo.findData("rounded"))
    shot("live_program_rounded.png")

    win.switch_page(1)
    folder = win.pages[1]
    folder.set_folders([str(ROOT)])
    folder.on_color("#37B24D")
    shot("live_folder.png")

    if sample.is_file():
        folder.set_image_from_paths([str(sample)])
        folder.img_style_combo.setCurrentIndex(folder.img_style_combo.findData("rounded"))
        shot("live_folder_image.png")

    win.switch_page(2)
    shot("live_about.png")

    win.close()
    app.quit()
    print("截图完成：", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
