"""把「没有写入权限」的失败弹窗单独截一张，用来核对文案与换行。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from ui.theme import QSS  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(QSS)

    denied = ["小绿鲸英文文献阅读器.lnk", "WeGame.lnk"]
    text = (
        "下面这些快捷方式没有写入权限，没改成：\n  "
        + "、".join(denied)
        + "\n\n它们通常位于「公共桌面」（对所有用户生效），普通权限只能读。\n"
        "点「以管理员身份重试」会自动带着当前的选择重新打开；"
        "也可以改用「改 exe 副本 / 直接改原 exe」。"
    )
    box = QMessageBox()
    box.setWindowTitle("部分目标处理失败")
    box.setIcon(QMessageBox.Icon.Warning)
    box.setText(text)
    box.addButton("以管理员身份重试", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("知道了", QMessageBox.ButtonRole.RejectRole)
    box.show()

    out = ROOT / "build" / "shots" / "deny_dialog.png"
    out.parent.mkdir(parents=True, exist_ok=True)

    def shoot() -> None:
        box.grab().save(str(out))
        print(out)
        app.quit()

    QTimer.singleShot(600, shoot)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
