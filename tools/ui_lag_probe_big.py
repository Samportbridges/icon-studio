"""在大量子项的文件夹上再测一遍：打开耗时 + UI 线程延迟。"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ui_lag_probe import find_window, ping  # noqa: E402

ROOT = Path.home() / "Desktop" / "_bench_ui_big"


def build(name: str, styled: bool) -> Path:
    d = ROOT / name
    d.mkdir(parents=True, exist_ok=True)
    for i in range(2000):
        (d / f"f{i:04d}.dat").write_bytes(b"x" * 4096)
    if styled:
        from core import folder_style, imageutil
        from core.paths import icons_dir

        ico = icons_dir() / "folderbench_big.ico"
        imageutil.make_folder_ico(ico, color="#2F6BFF")
        folder_style.apply_to_folder(d, ico)
    return d


def open_and_measure(folder: Path, label: str) -> None:
    t0 = time.perf_counter()
    subprocess.Popen(["explorer.exe", str(folder)])
    hwnd = 0
    while time.perf_counter() - t0 < 8:
        hwnd = find_window(folder.name)
        if hwnd:
            break
        time.sleep(0.05)
    appear = (time.perf_counter() - t0) * 1000
    time.sleep(2.0)
    lat = sorted(ping(hwnd) for _ in range(20)) if hwnd else []
    print(
        f"{label}: 窗口出现 {appear:6.0f}ms | 空闲 ping p50 {lat[len(lat)//2]:.1f}ms "
        f"max {lat[-1]:.1f}ms" if lat else f"{label}: 窗口没出现"
    )


def main() -> int:
    if ROOT.exists():
        shutil.rmtree(ROOT, ignore_errors=True)
    plain = build("plain2000", False)
    styled = build("styled2000", True)
    open_and_measure(plain, "2000 文件·普通")
    open_and_measure(styled, "2000 文件·改样式")
    print("目录:", ROOT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
