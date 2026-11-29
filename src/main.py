"""图标工坊入口。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# 保证源码运行与打包运行都能找到包
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFont, QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.paths import APP_NAME, resource_path  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from ui.theme import QSS  # noqa: E402


def _install_crash_log() -> None:
    """打包成 exe 后没有控制台，崩溃只会一闪而过。把堆栈写进文件，方便排查。"""
    import traceback

    from core.paths import data_dir

    log = data_dir() / "crash.log"

    def hook(exc_type, exc, tb) -> None:
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(f"\n===== {__import__('time').strftime('%Y-%m-%d %H:%M:%S')} =====\n")
                fh.write("".join(traceback.format_exception(exc_type, exc, tb)))
        except Exception:
            pass

    sys.excepthook = hook


def main() -> int:
    if "--selftest" in sys.argv:
        idx = sys.argv.index("--selftest")
        default = str(Path(os.environ.get("TEMP", ".")) / "iconstudio_selftest.log")
        out_path = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else default
        from selftest_cli import run

        return run(out_path)

    _install_crash_log()

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("IconStudio")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(QSS)

    for rel in ("resources/app.ico", "app.ico"):
        ico = resource_path(rel)
        if ico.is_file():
            app.setWindowIcon(QIcon(str(ico)))
            break

    window = MainWindow()
    window.show()

    for arg in sys.argv[1:]:
        if arg.startswith("--resume="):
            window.load_state(arg.split("=", 1)[1].strip('"'))

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
