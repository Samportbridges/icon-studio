"""资源管理器重启后的忙碌期观测：UI 线程延迟随时间变化。"""
from __future__ import annotations

import ctypes
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import shortcut_helper  # noqa: E402
from ui_lag_probe import ping, user32, wt  # noqa: E402


def find_desktop_window() -> int:
    """桌面窗口（Progman）也活在 explorer.exe 里，用它测 explorer 的 UI 线程。"""
    found = []

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value in ("Progman", "WorkerW"):
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return found[0] if found else 0


def main() -> int:
    t0 = time.perf_counter()
    shortcut_helper.restart_explorer()
    print(f"restart_explorer 返回，用时 {time.perf_counter() - t0:.2f}s")

    samples = []
    hwnd = 0
    for i in range(40):  # 20 秒
        if not hwnd:
            hwnd = find_desktop_window()
        if hwnd:
            lat = [ping(hwnd) for _ in range(5)]
            samples.append((round(time.perf_counter() - t0, 1), round(sorted(lat)[2], 1), round(max(lat), 1)))
        time.sleep(0.5)

    print("秒 / p50 / max (ms)")
    for row in samples:
        print(f"{row[0]:5.1f}  {row[1]:6.1f}  {row[2]:6.1f}")
    if not samples:
        print("测不到窗口")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
