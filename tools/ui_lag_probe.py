"""测量资源管理器窗口 UI 线程响应延迟（有样式 / 无样式文件夹对比）。

思路：向 CabinetWClass 窗口发 WM_NULL，这条消息必须由 UI 线程处理，
所以它的排队耗时就是窗口"卡不卡"的直接指标。
"""
from __future__ import annotations

import ctypes
import shutil
import statistics
import subprocess
import sys
import time
from ctypes import wintypes as wt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.SendMessageTimeoutW.argtypes = [
    wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, wt.UINT, wt.DWORD, ctypes.POINTER(wt.DWORD)
]
user32.SendMessageTimeoutW.restype = wt.LPARAM

WM_NULL = 0x0000
SMTO_ABORTIFHUNG = 0x0002

ROOT = Path.home() / "Desktop" / "_bench_ui"


def find_window(title_part: str) -> int:
    found = []

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value != "CabinetWClass":
            return True
        title = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, title, 512)
        if title_part.lower() in title.value.lower():
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return found[0] if found else 0


def ping(hwnd: int) -> float:
    t = time.perf_counter()
    res = wt.DWORD(0)
    ok = user32.SendMessageTimeoutW(hwnd, WM_NULL, 0, 0, SMTO_ABORTIFHUNG, 3000, ctypes.byref(res))
    cost = (time.perf_counter() - t) * 1000
    return cost if ok else 3000.0


def sample(hwnd: int, folder: Path, label: str) -> None:
    for old in folder.glob("n*.dat"):
        old.unlink(missing_ok=True)
    idle = [ping(hwnd) for _ in range(12)]
    src = sorted((ROOT / "_src").glob("*.dat"))
    busy = []
    for i in range(24):
        shutil.copy2(src[i % len(src)], folder / f"n{i}.dat")
        busy.append(ping(hwnd))
        time.sleep(0.04)
    busy_sorted = sorted(busy)
    print(
        f"{label}: 空闲 p50 {statistics.median(idle):6.1f}ms | "
        f"写入时 p50 {statistics.median(busy):6.1f}ms  p90 {busy_sorted[int(len(busy_sorted)*0.9)-1]:6.1f}ms  "
        f"max {max(busy):6.1f}ms"
    )


def main() -> int:
    if ROOT.exists():
        shutil.rmtree(ROOT, ignore_errors=True)
    (ROOT / "_src").mkdir(parents=True)
    for i in range(24):
        (ROOT / "_src" / f"f{i}.dat").write_bytes(b"x" * 20000)
    for name in ("plain", "styled"):
        (ROOT / name).mkdir()

    from core import folder_style, imageutil
    from core.paths import icons_dir

    ico = icons_dir() / "folderbench.ico"
    imageutil.make_folder_ico(ico, color="#F76808")
    folder_style.apply_to_folder(ROOT / "styled", ico)

    subprocess.Popen(["explorer.exe", str(ROOT / "plain")])
    time.sleep(2.0)
    hwnd = find_window("plain")
    print("窗口句柄(plain):", hwnd)
    if hwnd:
        sample(hwnd, ROOT / "plain", "窗口=普通文件夹")

    subprocess.Popen(["explorer.exe", str(ROOT / "styled")])
    time.sleep(2.0)
    hwnd2 = find_window("styled")
    print("窗口句柄(styled):", hwnd2)
    if hwnd2:
        sample(hwnd2, ROOT / "styled", "窗口=改样式文件夹")

    print("基准目录：", ROOT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
