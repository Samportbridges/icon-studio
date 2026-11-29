"""在真实特殊文件夹上验证 desktop.ini 是否被外壳采纳（改完立即还原）。"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core import folder_style, icon_probe, imageutil, shortcut_helper  # noqa: E402

RED = "#E5484D"
BACKUP = ROOT / "build" / "ini_backup"


def probe_size(path: Path) -> str:
    return icon_probe.describe(path)


def test_folder(path: Path, label: str) -> None:
    ini = path / "desktop.ini"
    BACKUP.mkdir(parents=True, exist_ok=True)
    saved = None
    if ini.is_file():
        saved = BACKUP / f"{label}_desktop.ini"
        shutil.copy2(ini, saved)
    saved_attrs = folder_style._attrs(path)

    ico = ROOT / "build" / f"probe_{label}.ico"
    imageutil.make_folder_ico(ico, color=RED)

    before = probe_size(path)
    folder_style.apply_to_folder(path, ico, tip="probe")
    shortcut_helper.refresh_folder(path)
    shortcut_helper.rebuild_icon_cache(wait=0.2)
    shortcut_helper.refresh_folder(path)
    time.sleep(0.6)
    after = probe_size(path)

    print(f"[{label}] 改前 {before}")
    print(f"[{label}] 改后 {after}")
    print(f"[{label}] 判定 {'生效 ✅' if '251, 210' not in after else '没生效 ❌'}")

    # 还原
    folder_style.revert_folder(path)
    if saved:
        shutil.copy2(saved, ini)
        from core.folder_style import _set_attrs, FILE_ATTRIBUTE_HIDDEN, FILE_ATTRIBUTE_SYSTEM
        _set_attrs(ini, add=FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)
    else:
        ini.unlink(missing_ok=True)
    folder_style._set_attrs(path, add=0, remove=0)
    # 恢复原始属性位
    attrs = folder_style._attrs(path)
    if saved_attrs & 0x1 and not attrs & 0x1:
        folder_style._set_attrs(path, add=0x1)
    shortcut_helper.refresh_folder(path)
    print()


def main() -> int:
    tmp = ROOT / "build" / "probe_plain"
    tmp.mkdir(parents=True, exist_ok=True)
    test_folder(tmp, "普通临时文件夹")
    for name in ("Downloads", "Documents", "Pictures"):
        p = Path.home() / name
        if p.is_dir():
            test_folder(p, name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
