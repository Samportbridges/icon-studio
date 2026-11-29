"""探测某个路径在 Windows 外壳里“实际显示”的图标，并给出平均颜色。

用途：验证 desktop.ini 到底有没有被资源管理器采纳，而不是靠肉眼看起来像不像。
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes as wt
from pathlib import Path

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32", use_last_error=True)

SHGFI_ICON = 0x00000100
SHGFI_LARGEICON = 0x00000000
SHGFI_SMALLICON = 0x00000001
DI_NORMAL = 0x0003
DIB_RGB_COLORS = 0


class SHFILEINFOW(ctypes.Structure):
    _fields_ = [
        ("hIcon", wt.HICON),
        ("iIcon", ctypes.c_int),
        ("dwAttributes", wt.DWORD),
        ("szDisplayName", wt.WCHAR * 260),
        ("szTypeName", wt.WCHAR * 80),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


_shell32.SHGetFileInfoW.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.POINTER(SHFILEINFOW), wt.UINT, wt.UINT]
_shell32.SHGetFileInfoW.restype = ctypes.c_void_p


def get_icon_image(path: str | Path, size: int = 48, small: bool = False):
    """返回该路径在外壳中的图标（PIL Image，RGBA）。"""
    from PIL import Image

    sfi = SHFILEINFOW()
    flags = SHGFI_ICON | (SHGFI_SMALLICON if small else SHGFI_LARGEICON)
    ok = _shell32.SHGetFileInfoW(str(path), 0, ctypes.byref(sfi), ctypes.sizeof(sfi), flags)
    if not ok or not sfi.hIcon:
        raise RuntimeError(f"取不到图标（Shell 返回 {ok}）")

    hdc_screen = _user32.GetDC(None)
    memdc = _gdi32.CreateCompatibleDC(hdc_screen)
    bmi = BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.biWidth = size
    bmi.biHeight = -size  # 负值表示自上而下
    bmi.biPlanes = 1
    bmi.biBitCount = 32
    bmi.biCompression = 0
    bits = ctypes.c_void_p()
    dib = _gdi32.CreateDIBSection(hdc_screen, ctypes.byref(bmi), DIB_RGB_COLORS, ctypes.byref(bits), None, 0)
    old = _gdi32.SelectObject(memdc, dib)
    _gdi32.PatBlt(memdc, 0, 0, size, size, 0x00FF0062)  # WHITENESS
    _user32.DrawIconEx(memdc, 0, 0, sfi.hIcon, size, size, 0, None, DI_NORMAL)

    buf = ctypes.string_at(bits, size * size * 4)
    img = Image.frombuffer("RGBA", (size, size), buf, "raw", "BGRA", size * 4, 1).copy()

    _gdi32.SelectObject(memdc, old)
    _gdi32.DeleteObject(dib)
    _gdi32.DeleteDC(memdc)
    _user32.ReleaseDC(None, hdc_screen)
    _user32.DestroyIcon(sfi.hIcon)
    return img


def dominant_color(img) -> tuple[int, int, int]:
    """忽略近白/透明像素后的平均颜色，用来判断图标是不是变成了目标色。"""
    px = img.convert("RGBA").resize((32, 32)).load()
    r = g = b = n = 0
    for y in range(32):
        for x in range(32):
            pr, pg, pb, pa = px[x, y]
            if pa < 40:
                continue
            if pr > 235 and pg > 235 and pb > 235:
                continue
            r += pr; g += pg; b += pb; n += 1
    if n == 0:
        return (0, 0, 0)
    return (r // n, g // n, b // n)


def describe(path: str | Path) -> str:
    img = get_icon_image(path, 48)
    c = dominant_color(img)
    return f"平均色 RGB{ c }  ({'红' if c[0] > c[1] + 40 else '偏黄/蓝' if c[2] > c[0] else '其它'})"
