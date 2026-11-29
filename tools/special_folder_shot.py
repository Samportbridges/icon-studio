"""PrintWindow 抓取资源管理器窗口，验证特殊文件夹（下载/文档）的图标变化。"""
from __future__ import annotations

import ctypes
import shutil
import subprocess
import sys
import time
from ctypes import wintypes as wt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

OUT = ROOT / "build" / "shots"
NOSTATE = ROOT / "build" / "ini_backup"

u32 = ctypes.WinDLL("user32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32", use_last_error=True)

EnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
u32.EnumWindows.argtypes = [EnumProc, wt.LPARAM]
u32.GetWindowTextW.argtypes = [wt.HWND, ctypes.c_wchar_p, ctypes.c_int]
u32.GetClassNameW.argtypes = [wt.HWND, ctypes.c_wchar_p, ctypes.c_int]
u32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
u32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
u32.SetForegroundWindow.argtypes = [wt.HWND]
u32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
g32.CreateCompatibleDC.argtypes = [wt.HDC]
g32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
g32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
g32.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT]


class BMIH(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


def find_window(title_part: str, cls: str = "CabinetWClass"):
    found = []

    @EnumProc
    def cb(hwnd, _l):
        n = u32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        t = ctypes.create_unicode_buffer(n + 1)
        u32.GetWindowTextW(hwnd, t, n + 1)
        c = ctypes.create_unicode_buffer(256)
        u32.GetClassNameW(hwnd, c, 256)
        if c.value == cls and title_part.lower() in t.value.lower():
            found.append(hwnd)
        return True

    u32.EnumWindows(cb, 0)
    return found[0] if found else None


def capture(hwnd, path: Path) -> str:
    from PIL import Image

    rect = wt.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w < 50 or h < 50:
        return "empty"
    src_dc = u32.GetDC(None)
    mem_dc = g32.CreateCompatibleDC(src_dc)
    bmp = g32.CreateCompatibleBitmap(src_dc, w, h)
    old = g32.SelectObject(mem_dc, bmp)
    u32.PrintWindow(hwnd, mem_dc, 2)

    bmi = BMIH()
    bmi.biSize = ctypes.sizeof(BMIH)
    bmi.biWidth = w
    bmi.biHeight = -h
    bmi.biPlanes = 1
    bmi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    g32.GetDIBits(mem_dc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    img = Image.frombuffer("RGBA", (w, h), buf.raw, "raw", "BGRA", w * 4, 1).copy()
    img.save(path)

    g32.SelectObject(mem_dc, old)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mem_dc)
    u32.ReleaseDC(None, src_dc)
    return f"{w}x{h}"


def snapshot_state(folder: Path) -> dict:
    from core import folder_style

    ini = folder / "desktop.ini"
    saved = None
    if ini.is_file():
        NOSTATE.mkdir(parents=True, exist_ok=True)
        saved = NOSTATE / f"{folder.name}.desktop.ini.bak"
        shutil.copy2(ini, saved)
    return {"ini": saved, "attrs": folder_style._attrs(folder)}


def restore_state(folder: Path, state: dict) -> None:
    from core import folder_style, shortcut_helper

    ini = folder / "desktop.ini"
    folder_style.revert_folder(folder)
    if state["ini"]:
        shutil.copy2(state["ini"], ini)
        folder_style._set_attrs(
            ini, add=folder_style.FILE_ATTRIBUTE_HIDDEN | folder_style.FILE_ATTRIBUTE_SYSTEM
        )
    else:
        ini.unlink(missing_ok=True)
    cur = folder_style._attrs(folder)
    want_ro = bool(state["attrs"] & 0x1)
    if want_ro and not cur & 0x1:
        folder_style._set_attrs(folder, add=0x1)
    elif not want_ro and cur & 0x1:
        folder_style._set_attrs(folder, remove=0x1)
    shortcut_helper.refresh_folder(folder)


def run_case(folder: Path, label: str, root_listing: Path, hwnd) -> None:
    from core import folder_style, imageutil, shortcut_helper

    state = snapshot_state(folder)
    ico = ROOT / "build" / f"case_{label}.ico"
    imageutil.make_folder_ico(ico, color="#E5484D")

    # 让资源管理器窗口回到上级目录并刷新
    u32.SetForegroundWindow(hwnd)
    shortcut_helper.refresh_folder(root_listing)
    time.sleep(1.0)
    before = capture(hwnd, OUT / f"special_{label}_before.png")

    folder_style.apply_to_folder(folder, ico, tip="case")
    shortcut_helper.refresh_folder(folder)
    shortcut_helper.refresh_folder(root_listing)
    shortcut_helper.rebuild_icon_cache(wait=0.2)
    shortcut_helper.refresh_folder(root_listing)
    time.sleep(2.0)
    after = capture(hwnd, OUT / f"special_{label}_after.png")

    restore_state(folder, state)
    shortcut_helper.refresh_folder(root_listing)
    time.sleep(1.0)
    capture(hwnd, OUT / f"special_{label}_restored.png")

    print(f"[{label}] before={before} after={after}")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    profile = Path.home()
    subprocess.Popen(["explorer.exe", str(profile)])
    time.sleep(3)
    hwnd = find_window(profile.name)
    if not hwnd:
        hwnd = find_window("Users")
    if not hwnd:
        print("未找到资源管理器窗口")
        return 1

    choices = [p for p in (profile / "Downloads", profile / "Documents", profile / "Pictures") if p.is_dir()]
    for folder in choices:
        run_case(folder, folder.name, profile, hwnd)
    u32.PostMessageW(hwnd, 0x0010, 0, 0)
    print("done ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
