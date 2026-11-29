"""直接改写 exe 内嵌图标（PE 资源），基于 Windows 官方 UpdateResource API。

只修改 RT_GROUP_ICON / RT_ICON 资源，不触碰代码段；写入前由调用方备份。
"""
from __future__ import annotations

import ctypes
import shutil
import struct
from ctypes import wintypes as wt
from pathlib import Path
from typing import List, Tuple

RT_ICON = 3
RT_GROUP_ICON = 14
LOAD_LIBRARY_AS_DATAFILE = 0x00000002
LOAD_LIBRARY_AS_IMAGE_RESOURCE = 0x00000020

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)

_k32.LoadLibraryExW.argtypes = [wt.LPCWSTR, wt.HANDLE, wt.DWORD]
_k32.LoadLibraryExW.restype = wt.HMODULE
_k32.FreeLibrary.argtypes = [wt.HMODULE]
_k32.BeginUpdateResourceW.argtypes = [wt.LPCWSTR, wt.BOOL]
_k32.BeginUpdateResourceW.restype = wt.HANDLE
_k32.UpdateResourceW.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wt.WORD, ctypes.c_void_p, wt.DWORD]
_k32.UpdateResourceW.restype = wt.BOOL
_k32.EndUpdateResourceW.argtypes = [wt.HANDLE, wt.BOOL]
_k32.EndUpdateResourceW.restype = wt.BOOL

_ENUMNAME = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p, wt.LPARAM)
_ENUMLANG = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p, wt.WORD, wt.LPARAM)
_k32.EnumResourceNamesW.argtypes = [wt.HMODULE, ctypes.c_void_p, _ENUMNAME, wt.LPARAM]
_k32.EnumResourceLanguagesW.argtypes = [wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p, _ENUMLANG, wt.LPARAM]

_ERROR_TEXT = {
    2: "文件不存在",
    5: "没有写入权限（可能需要管理员身份，或文件被系统保护）",
    32: "文件正被其他程序占用（请先关闭该程序）",
    87: "参数无效",
    110: "文件不是可执行文件，或资源格式异常",
}


def _decode_res_id(value) -> int | str:
    v = int(value or 0)
    if v < 0x10000:
        return v
    try:
        return ctypes.cast(v, ctypes.c_wchar_p).value or ""
    except Exception:
        return v


def _res_name(value: int | str):
    if isinstance(value, int):
        return ctypes.c_void_p(value)
    return ctypes.cast(ctypes.c_wchar_p(value), ctypes.c_void_p)


def _raise_last(action: str) -> None:
    err = ctypes.get_last_error()
    raise OSError(err, f"{action}失败：{_ERROR_TEXT.get(err, '系统错误')}（code {err}）")


def read_ico_entries(ico_path: str | Path) -> List[Tuple[int, int, int, int, bytes]]:
    """解析 ICO 文件，返回 [(w, h, planes, bpp, image_bytes)]。"""
    data = Path(ico_path).read_bytes()
    if len(data) < 6:
        raise ValueError("ICO 文件内容不完整")
    reserved, ico_type, count = struct.unpack_from("<HHH", data, 0)
    if reserved != 0 or ico_type != 1:
        raise ValueError("不是有效的 ICO 文件")
    entries = []
    for i in range(count):
        off = 6 + i * 16
        w, h, _colors, _r, planes, bpp, size, img_off = struct.unpack_from("<BBBBHHII", data, off)
        w = w or 256
        h = h or 256
        blob = data[img_off : img_off + size]
        if len(blob) != size:
            raise ValueError("ICO 图像数据损坏")
        entries.append((w, h, planes, bpp, blob))
    return entries


def _build_group_dir(entries: List[Tuple[int, int, int, int, bytes]]) -> bytes:
    out = struct.pack("<HHH", 0, 1, len(entries))
    for idx, (w, h, planes, bpp, blob) in enumerate(entries, start=1):
        out += struct.pack(
            "<BBBBHHIH",
            0 if w >= 256 else w,
            0 if h >= 256 else h,
            0,
            0,
            planes,
            bpp,
            len(blob),
            idx,
        )
    return out


def _enumerate(hmod: wt.HMODULE, rtype: int) -> List[int | str]:
    names: List[int | str] = []

    @_ENUMNAME
    def cb(h, t, name, lp):
        names.append(_decode_res_id(name))
        return True

    _k32.EnumResourceNamesW(hmod, ctypes.c_void_p(rtype), cb, 0)
    return names


def _languages(hmod: wt.HMODULE, rtype: int, name: int | str) -> List[int]:
    langs: List[int] = []

    @_ENUMLANG
    def cb(h, t, n, lang, lp):
        langs.append(int(lang))
        return True

    _k32.EnumResourceLanguagesW(hmod, ctypes.c_void_p(rtype), _res_name(name), cb, 0)
    return langs


def inspect(path: str | Path) -> dict:
    """检查目标文件的图标资源情况，用于 UI 预检。"""
    p = Path(path)
    info = {"groups": 0, "icons": 0, "signed": False, "pe": False, "error": ""}
    try:
        hmod = _k32.LoadLibraryExW(str(p), None, LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE)
        if not hmod:
            err = ctypes.get_last_error()
            info["error"] = _ERROR_TEXT.get(err, f"无法读取（code {err}）")
            return info
        try:
            info["pe"] = True
            info["groups"] = len(_enumerate(hmod, RT_GROUP_ICON))
            info["icons"] = len(_enumerate(hmod, RT_ICON))
        finally:
            _k32.FreeLibrary(hmod)
    except Exception as exc:  # noqa: BLE001
        info["error"] = str(exc)
        return info
    info["signed"] = _has_signature(p)
    return info


def _has_signature(path: Path) -> bool:
    try:
        data = path.read_bytes()[:1024]
        if data[:2] != b"MZ":
            return False
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off : pe_off + 4] != b"PE\0\0":
            return False
        opt = pe_off + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        dd_off = opt + (112 if magic == 0x20B else 96)
        sec_rva, sec_size = struct.unpack_from("<II", data, dd_off + 4 * 8)
        return sec_size > 0
    except Exception:
        return False


def _fix_checksum(path: Path) -> None:
    """UpdateResource 不维护 PE 校验和，对非零校验和的文件重算。"""
    try:
        data = bytearray(path.read_bytes())
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off : pe_off + 4] != b"PE\0\0":
            return
        opt = pe_off + 24
        chk_off = opt + 64
        old = struct.unpack_from("<I", data, chk_off)[0]
        if old == 0:
            return  # 多数 exe 不维护校验和，保持 0 即可
        struct.pack_into("<I", data, chk_off, 0)
        total = 0
        length = len(data)
        for i in range(0, length - (length % 2), 2):
            total = (total + struct.unpack_from("<H", data, i)[0]) & 0xFFFFFFFF
            total = (total & 0xFFFF) + (total >> 16)
        if length % 2:
            total = (total + data[-1]) & 0xFFFFFFFF
            total = (total & 0xFFFF) + (total >> 16)
        total = (total & 0xFFFF) + (total >> 16)
        struct.pack_into("<I", data, chk_off, (total + length) & 0xFFFFFFFF)
        path.write_bytes(bytes(data))
    except Exception:
        pass


def _image_end(data: bytes) -> int:
    """PE 映像的末尾（最后一个节的原始数据结束处）；之后的数据是附加数据（overlay）。

    PyInstaller 打包的 exe 会把 PKG 归档直接追加在 PE 之后，一旦这段被丢掉，
    程序启动就会报 “Could not load PyInstaller's embedded PKG archive”。
    """
    if len(data) < 0x40 or data[:2] != b"MZ":
        return 0
    try:
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off : pe_off + 4] != b"PE\0\0":
            return 0
        coff = pe_off + 4
        num_sec = struct.unpack_from("<H", data, coff + 2)[0]
        opt_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = pe_off + 24
        end = opt + opt_size
        table = opt + opt_size
        for i in range(num_sec):
            off = table + i * 40
            if off + 40 > len(data):
                break
            raw_size, raw_ptr = struct.unpack_from("<II", data, off + 16)
            end = max(end, raw_ptr + raw_size)
    except Exception:
        return 0
    return end if 0 < end <= len(data) else 0


def _overlay_of(path: Path) -> bytes:
    data = path.read_bytes()
    cut = _image_end(data)
    return data[cut:] if cut and cut < len(data) else b""


def _restore_overlay(path: Path, overlay: bytes) -> None:
    """把 PE 之后的附加数据原样补回文件末尾。"""
    if not overlay:
        return
    data = path.read_bytes()
    cut = _image_end(data)
    if not cut:
        return
    path.write_bytes(data[:cut] + overlay)


class ExeIconResult:
    def __init__(self, path: Path, groups: int, backup: Path | None, signed: bool):
        self.path = path
        self.groups = groups
        self.backup = backup
        self.signed = signed


def restore_from_backup(target: str | Path, backup: str | Path) -> None:
    """用备份文件覆盖目标 exe，恢复原始图标。"""
    target = Path(target)
    backup = Path(backup)
    if not backup.is_file():
        raise FileNotFoundError(f"备份文件不存在：{backup}")
    if not target.parent.is_dir():
        raise FileNotFoundError(f"目标目录不存在：{target.parent}")
    import shutil

    shutil.copy2(backup, target)


def replace_icon(
    target: str | Path,
    ico_path: str | Path,
    backup: bool = True,
    backup_dir: str | Path | None = None,
) -> ExeIconResult:
    """把 ico 写入 exe 的全部图标组。写入前默认备份原文件。"""
    target = Path(target)
    if not target.is_file():
        raise FileNotFoundError(f"文件不存在：{target}")

    entries = read_ico_entries(ico_path)
    if not entries:
        raise ValueError("ICO 中没有任何图像")

    # 预检：确认是 PE 且存在图标组
    hmod = _k32.LoadLibraryExW(str(target), None, LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE)
    if not hmod:
        _raise_last("读取目标文件")
    try:
        groups = _enumerate(hmod, RT_GROUP_ICON)
        targets: List[Tuple[int | str, int]] = []
        if groups:
            for name in groups:
                for lang in _languages(hmod, RT_GROUP_ICON, name) or [0]:
                    targets.append((name, lang))
        else:
            targets.append((1, 0))  # 没有图标组时新建一个
    finally:
        _k32.FreeLibrary(hmod)

    signed = _has_signature(target)
    # 先记住 PE 之后追加的数据（PyInstaller 的 PKG 归档等），UpdateResource 会把它们丢掉
    overlay = _overlay_of(target)

    backup_path = None
    if backup:
        from .paths import backups_dir
        import time

        bdir = Path(backup_dir) if backup_dir else backups_dir()
        bdir.mkdir(parents=True, exist_ok=True)
        backup_path = bdir / f"{target.stem}_{time.strftime('%Y%m%d_%H%M%S')}{target.suffix}.bak"
        shutil.copy2(target, backup_path)

    handle = _k32.BeginUpdateResourceW(str(target), False)
    if not handle:
        _raise_last("打开文件以写入资源")

    try:
        group_blob = _build_group_dir(entries)
        for name, lang in targets:
            for idx, (_w, _h, _planes, _bpp, blob) in enumerate(entries, start=1):
                buf = ctypes.create_string_buffer(blob, len(blob))
                if not _k32.UpdateResourceW(handle, ctypes.c_void_p(RT_ICON), ctypes.c_void_p(idx), lang, buf, len(blob)):
                    ctypes.set_last_error(0)
                    raise OSError(f"写入第 {idx} 号图标失败（资源可能被保护）")
            gbuf = ctypes.create_string_buffer(group_blob, len(group_blob))
            if not _k32.UpdateResourceW(handle, ctypes.c_void_p(RT_GROUP_ICON), _res_name(name), lang, gbuf, len(group_blob)):
                raise OSError("写入图标组失败")
    except Exception:
        _k32.EndUpdateResourceW(handle, True)  # 放弃修改
        raise
    else:
        if not _k32.EndUpdateResourceW(handle, False):
            _raise_last("提交资源修改")

    _restore_overlay(target, overlay)
    if overlay:
        now = target.read_bytes()
        if not now.endswith(overlay):
            raise OSError("附加数据（如 PyInstaller 的 PKG）补回失败，已放弃写入")
    _fix_checksum(target)
    return ExeIconResult(target, len(targets), backup_path, signed)
