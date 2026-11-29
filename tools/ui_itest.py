"""通过界面层跑一遍真实流程，验证「改副本图标」与「文件夹样式」。"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core import folder_style, shortcut_helper  # noqa: E402
from ui.main_window import FolderPage, MainWindow  # noqa: E402
from ui.theme import QSS  # noqa: E402

WORK = ROOT / "build" / "itest"


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)

    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(QSS)
    win = MainWindow()
    win.resize(1120, 800)
    win.show()

    src_exe = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
    app_copy = WORK / "notepad.exe"
    shutil.copy2(src_exe, app_copy)

    img = ROOT / "build" / "samples" / "demo.png"
    assert img.is_file(), "示例图片缺失"

    page = win.pages[0]
    page.add_targets([str(app_copy)])
    page.set_image_from_paths([str(img)])
    page.set_mode("copy")
    page.chk_desktop.setChecked(False)
    page.apply_all()
    app.processEvents()

    new_exe = WORK / "notepad_新图标.exe"
    checks = []
    checks.append(("副本生成", new_exe.is_file()))
    if new_exe.is_file():
        from core import exe_res

        before = new_exe.stat().st_size
        info = exe_res.inspect(new_exe)
        checks.append(("副本含图标组", info["groups"] >= 1))
        checks.append(("副本大小合理", before > 0))
    checks.append(("日志有记录", bool(page.log.toPlainText().strip())))

    # 风格：切到扁平化后预览与生成的 ico 都要有变化
    ico_default = page._prepare_ico()
    idx = page.style_combo.findData("flat")
    page.style_combo.setCurrentIndex(idx)
    app.processEvents()
    ico_flat = page._prepare_ico()
    checks.append(("风格已切换", page.style == "flat" and page.style_hint.text() != ""))
    checks.append(("风格预览已刷新", page.big_preview.pixmap() is not None and not page.big_preview.pixmap().isNull()))
    checks.append(("风格影响产物", ico_default != ico_flat and ico_flat.is_file()))
    checks.append(("描边风格可见", page.style_combo.count() >= 5))

    # 还原默认：副本记录能按台账还原（对话框在测试里绕过，直接走单条还原）
    from core import restore

    entry = restore.lookup(new_exe)
    if entry:
        page._restore_entry(entry)
        checks.append(("副本已删除", not new_exe.exists()))
    else:
        checks.append(("副本已记台账", False))


    # 文件夹样式
    folder = WORK / "styled"
    folder.mkdir()
    fp = win.pages[1]
    fp.set_folders([str(folder)])
    fp.restart_after_apply = False  # 测试时不要真去重启资源管理器
    fp.on_color("#F76808")
    fp.apply_style()
    app.processEvents()
    checks.append(("desktop.ini 写入", (folder / "desktop.ini").is_file()))
    checks.append(("文件夹已只读", bool(folder_style._attrs(folder) & 0x1)))

    fp.revert_style()
    app.processEvents()
    checks.append(("desktop.ini 已清除", not (folder / "desktop.ini").exists()))

    # 图片 + 风格，以及「清空」
    fp.set_folders([str(folder)])
    fp.set_image_from_paths([str(img)])
    fp.img_style_combo.setCurrentIndex(fp.img_style_combo.findData("rounded"))
    app.processEvents()
    fp.apply_style()
    app.processEvents()
    checks.append(("图片风格写入", (folder / "desktop.ini").is_file()))
    fp.on_color("#E5484D")  # 图片模式下换底色：不能把模式打回纯色
    app.processEvents()
    checks.append(("图片模式可换底色", fp.mode == "image" and fp.color.lower() == "#e5484d"))
    fp.apply_style()
    app.processEvents()
    checks.append(("换底色后仍可写入", (folder / "desktop.ini").is_file()))
    fp.revert_style()
    fp.clear_image()
    fp.clear_folder()
    app.processEvents()
    checks.append(("清空选择", fp.folder is None and fp.image_path is None and "未选择" in fp.path_label.text()))

    # 快捷方式：在临时目录内做，避免污染桌面
    lnk = WORK / "temp.lnk"
    shortcut_helper.create_shortcut(lnk, app_copy, icon=img)
    original_icon = shortcut_helper.read_shortcut_icon(lnk)
    shortcut_helper.set_shortcut_icon(lnk, img)
    checks.append(("快捷方式图标路径", "demo.png" in shortcut_helper.read_shortcut_icon(lnk).lower()))

    # 还原默认：快捷方式回到原来的 IconLocation
    restore.remember(lnk, "lnk", original_icon=original_icon)
    page._restore_entry(restore.lookup(lnk))
    checks.append(("快捷方式已还原", shortcut_helper.read_shortcut_icon(lnk) == original_icon))

    # 提权重启后的状态恢复（--resume 读回来的那一步）
    state = WORK / "resume.json"
    state.write_text(
        json.dumps(
            {
                "targets": [str(app_copy)],
                "image": str(img),
                "style": "mono",
                "style_color": "#E5484D",
                "mode": "copy",
                "desktop": False,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    page.clear_targets()
    win.load_state(state)
    app.processEvents()
    checks.append(
        (
            "提权重启状态恢复",
            len(page.targets) == 1
            and page.style == "mono"
            and page.style_color.lower() == "#e5484d"
            and page.mode == "copy"
            and page.image_path is not None
            and not state.exists(),
        )
    )

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(f"\n{len(checks) - len(failed)}/{len(checks)} 通过")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
