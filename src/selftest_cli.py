"""打包版自检入口：在冻结环境里验证核心库是否都能工作。

用法：图标工坊.exe --selftest <输出日志路径>
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path


def run(out_path: str) -> int:
    lines: list[str] = []
    ok = True

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PySide6.QtGui import QGuiApplication

        app = QGuiApplication(sys.argv[:1])  # noqa: F841
        lines.append("[OK] Qt 平台插件加载正常")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"[FAIL] Qt 初始化：{exc!r}")
        ok = False

    from PIL import Image, ImageDraw

    tmp = Path(tempfile.mkdtemp(prefix="istudio_selftest_"))
    try:
        from core import exe_res, folder_style, imageutil, shortcut_helper

        img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        ImageDraw.Draw(img).ellipse((40, 40, 472, 472), fill=(47, 107, 255, 255))
        src = tmp / "s.png"
        img.save(src)
        ico = tmp / "a.ico"
        imageutil.make_ico(src, ico)
        lines.append(f"[OK] Pillow 生成 {len(exe_res.read_ico_entries(ico))} 尺寸 ICO")

        svg = tmp / "a.svg"
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
            '<circle cx="50" cy="50" r="45" fill="#37b24d"/></svg>', encoding="utf-8"
        )
        try:
            imageutil.load_any_image(svg)
            lines.append("[OK] QtSvg 渲染正常")
        except Exception as exc:  # noqa: BLE001
            lines.append(f"[FAIL] SVG 渲染：{exc!r}")
            ok = False

        exe_src = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
        if exe_src.is_file():
            target = tmp / "n.exe"
            shutil.copy2(exe_src, target)
            res = exe_res.replace_icon(target, ico, backup=False)
            lines.append(f"[OK] exe 资源写入（{res.groups} 组），Windows API 可用")
        else:
            lines.append("[SKIP] 找不到 notepad.exe")

        lnk = tmp / "t.lnk"
        shortcut_helper.create_shortcut(lnk, Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe", icon=ico)
        lines.append(f"[OK] 快捷方式写入：{shortcut_helper.read_shortcut_icon(lnk)}")

        folder = tmp / "f"
        folder.mkdir()
        folder_style.apply_to_folder(folder, ico, tip="自检")
        lines.append("[OK] desktop.ini 写入")
        folder_style.revert_folder(folder)
        lines.append("[OK] desktop.ini 还原")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"[FAIL] 核心模块：{exc!r}")
        ok = False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    lines.append("SELFTEST_RESULT=" + ("PASS" if ok else "FAIL"))
    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
    return 0 if ok else 1
