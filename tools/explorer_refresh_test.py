"""真实资源管理器验证：改文件夹样式后，窗口里的图标是否立刻变化。

步骤：建测试文件夹 → 打开资源管理器窗口 → 截图 → 应用样式 → 等 2 秒 → 再截图。
"""
from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

OUT = ROOT / "build" / "shots"
CASE = ROOT / "build" / "foldertest"

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
user32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
user32.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int * 4)]
user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]

EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def find_explorer_window(title_part: str):
    found = []

    @EnumProc
    def cb(hwnd, _lp):
        title_len = user32.GetWindowTextLengthW(hwnd)
        if title_len <= 0:
            return True
        buf = ctypes.create_unicode_buffer(title_len + 1)
        user32.GetWindowTextW(hwnd, buf, title_len + 1)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        if cls.value == "CabinetWClass" and title_part.lower() in buf.value.lower():
            found.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    return found[0] if found else None


def window_rect(hwnd):
    r = (ctypes.c_int * 4)()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return int(r[0]), int(r[1]), int(r[2]), int(r[3])


def grab(hwnd, path: Path, title_part: str = "parent"):
    from PIL import ImageGrab

    box = window_rect(hwnd)
    if box[2] - box[0] < 50 or box[3] - box[1] < 50:
        fresh = find_explorer_window(title_part)
        if fresh:
            hwnd = fresh
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.5)
            box = window_rect(hwnd)
        print(f"窗口矩形异常，重新定位: {box}")
    img = ImageGrab.grab(bbox=box, all_screens=True)
    img.save(path)
    return path


def main() -> int:
    from core import folder_style, imageutil, shortcut_helper

    OUT.mkdir(parents=True, exist_ok=True)
    if CASE.exists():
        # 带只读属性的目录 rmtree 删不干净，交给系统命令处理
        subprocess.run(["cmd", "/c", "rmdir", "/s", "/q", str(CASE)], capture_output=True)
    (CASE / "parent" / "目标文件夹").mkdir(parents=True, exist_ok=True)
    (CASE / "parent" / "对照组").mkdir(parents=True, exist_ok=True)

    target = CASE / "parent" / "目标文件夹"
    parent = CASE / "parent"

    subprocess.Popen(["explorer.exe", str(parent)])
    time.sleep(2.5)
    hwnd = find_explorer_window("parent")
    if not hwnd:
        print("没找到资源管理器窗口，可能是打开了已有标签页，改用 /separate")
        subprocess.Popen(["explorer.exe", "/separate", ",", str(parent)])
        time.sleep(3)
        hwnd = find_explorer_window("parent")
    if not hwnd:
        print("FAIL 无法定位资源管理器窗口")
        return 1

    user32.SetForegroundWindow(hwnd)
    time.sleep(0.6)
    grab(hwnd, OUT / "explorer_before.png")
    print("已截取修改前画面")

    ico = ROOT / "build" / "sh_foldertest.ico"
    imageutil.make_folder_ico(ico, color="#E5484D")
    t0 = time.time()
    folder_style.apply_to_folder(target, ico, tip="刷新测试")
    shortcut_helper.refresh_folder(target)
    time.sleep(0.2)
    shortcut_helper.rebuild_icon_cache()
    shortcut_helper.refresh_folder(target)
    elapsed = time.time() - t0
    print(f"应用 + 通知耗时 {elapsed:.2f}s")

    user32.SetForegroundWindow(hwnd)
    time.sleep(1.8)
    grab(hwnd, OUT / "explorer_after.png")
    print("已截取修改后画面（2 秒）")

    print("-- 文件内容检查 --")
    ini = target / "desktop.ini"
    print("desktop.ini:", ini.is_file(), "只读属性:", bool(folder_style._attrs(target) & 0x1))
    if ini.is_file():
        print(ini.read_text(encoding="utf-16"))

    # 还原并关窗
    folder_style.revert_folder(target)
    shortcut_helper.refresh_folder(target)
    user32.PostMessageW(hwnd, 0x0010, None, None)  # WM_CLOSE
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
