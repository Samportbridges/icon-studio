"""从被改写的副本 exe 里取出系统实际显示的图标，确认资源真的生效。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QFileInfo, QSize  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileIconProvider  # noqa: E402


def main() -> int:
    target = ROOT / "build" / "itest" / "notepad_新图标.exe"
    if not target.is_file():
        print("找不到测试副本，先跑 ui_itest.py")
        return 1
    app = QApplication(sys.argv)  # noqa: F841
    provider = QFileIconProvider()
    icon = provider.icon(QFileInfo(str(target)))
    print("图标为空:", icon.isNull(), "可用尺寸:", icon.availableSizes())
    pix = icon.pixmap(QSize(256, 256))
    out = ROOT / "build" / "shots" / "exe_icon_result.png"
    img = pix.toImage()
    # 拼到白底上便于观察
    img.save(str(out))
    print("已保存", out, img.width(), img.height())
    return 0 if not icon.isNull() else 1


if __name__ == "__main__":
    raise SystemExit(main())
