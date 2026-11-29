"""给指定文件夹应用颜色样式并完成刷新通知（供验证脚本调用）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core import folder_style, imageutil, shortcut_helper  # noqa: E402


def main() -> int:
    folder = Path(sys.argv[1])
    color = sys.argv[2] if len(sys.argv) > 2 else "#E5484D"
    ico = ROOT / "build" / "sh_foldertest.ico"
    imageutil.make_folder_ico(ico, color=color)
    folder_style.apply_to_folder(folder, ico, tip="刷新测试")
    shortcut_helper.refresh_folder(folder)
    shortcut_helper.rebuild_icon_cache(wait=0.2)
    shortcut_helper.refresh_folder(folder)
    print("applied", folder, color)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
