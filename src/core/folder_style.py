"""文件夹样式：通过 desktop.ini 把文件夹显示成自定义颜色 / 图片外观。

为什么要同时清理 IconFile / IconIndex：
Windows 的文件夹图标有两套写法，新的 `IconResource=xxx.ico,0` 和旧的
`IconFile=xxx.dll` + `IconIndex=-123`。系统文件夹（下载/文档/图片/桌面）的
desktop.ini 里往往两套都写着，而且旧的一套优先生效，只写 IconResource 会看不到变化。
所以这里会删掉旧键，并把原始值记在 [.IconStudioBackup] 里，还原时原样写回。

注意：Windows 资源管理器本身不支持给文件夹设置底色或背景图，
本工具是把颜色或图片渲染成「文件夹形状图标」再写入 desktop.ini。
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes as wt
from pathlib import Path
from typing import Optional

FILE_ATTRIBUTE_READONLY = 0x1
FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.GetFileAttributesW.argtypes = [wt.LPCWSTR]
_k32.GetFileAttributesW.restype = wt.DWORD
_k32.SetFileAttributesW.argtypes = [wt.LPCWSTR, wt.DWORD]
_k32.SetFileAttributesW.restype = wt.BOOL

INI_NAME = "desktop.ini"
SECTION = "[.ShellClassInfo]"
BACKUP = "[.IconStudioBackup]"
MANAGED_KEYS = ("IconResource", "IconFile", "IconIndex", "InfoTip")
ABSENT = "<absent>"

# desktop.ini 正常只有几百字节。超过下面这个尺寸基本就是损坏（Windows 的
# [ViewState] 段在某些情况下会被反复追加空行，见过涨到几百 MB 的），
# 这种文件读一次就要几百 MB 内存，而且资源管理器每次画这个文件夹、拖拽经过它
# 都要解析一遍，表现就是桌面/拖拽卡顿。所以超过阈值一律先备份再重置。
SUSPICIOUS_INI_BYTES = 64 * 1024
MAX_INI_BYTES = 8 * 1024 * 1024
MAX_WRITE_BYTES = 512 * 1024


def _attrs(path: Path) -> int:
    return int(_k32.GetFileAttributesW(str(path)))


def _set_attrs(path: Path, add: int = 0, remove: int = 0) -> None:
    current = _attrs(path)
    if current == 0xFFFFFFFF:
        return
    new = (current | add) & ~remove
    if new != current:
        _k32.SetFileAttributesW(str(path), new)


def _read_ini(p: Path) -> str:
    if not p.is_file():
        return ""
    # 隐藏/系统属性在部分环境下会让读取失败，读完要恢复原状
    original = _attrs(p)
    _set_attrs(p, remove=FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)
    try:
        for enc in ("utf-8-sig", "utf-16", "gbk"):
            try:
                return p.read_text(encoding=enc)
            except (UnicodeError, UnicodeDecodeError):
                continue
        return p.read_text(encoding="utf-8", errors="ignore")
    finally:
        if original != 0xFFFFFFFF:
            _k32.SetFileAttributesW(str(p), original)


def _write_ini(p: Path, text: str) -> None:
    # 兜底：任何情况下都不写出巨型 desktop.ini
    if len(text) > MAX_WRITE_BYTES:
        text = "\r\n".join(line for line in text.splitlines() if line.strip()) + "\r\n"
    _set_attrs(p, remove=FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM | FILE_ATTRIBUTE_READONLY)
    p.write_text(text, encoding="utf-16")
    _set_attrs(p, add=FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)


def backup_ini(ini: Path) -> Optional[Path]:
    """把现有 desktop.ini 压缩备份到数据目录，出事可回退。"""
    import gzip
    import shutil
    import time

    from .paths import data_dir

    if not ini.is_file():
        return None
    bak_dir = data_dir() / "backups"
    bak_dir.mkdir(parents=True, exist_ok=True)
    dst = bak_dir / f"{ini.parent.name}_desktop.ini.{time.strftime('%Y%m%d-%H%M%S')}.gz"
    try:
        with open(ini, "rb") as fin, gzip.open(dst, "wb", compresslevel=9) as fout:
            shutil.copyfileobj(fin, fout, 4 * 1024 * 1024)
        return dst
    except Exception:
        return None


def load_document(ini: Path) -> "_Ini":
    """读取 desktop.ini；损坏的超大文件先备份再丢弃，避免读进几百 MB。"""
    size = ini.stat().st_size if ini.is_file() else 0
    if size > MAX_INI_BYTES:
        backup_ini(ini)
        _set_attrs(ini, remove=FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM | FILE_ATTRIBUTE_READONLY)
        try:
            ini.unlink()
        except Exception:
            return _Ini("")
        return _Ini("")
    if not size:
        return _Ini("")
    doc = _Ini(_read_ini(ini))
    if doc.sanitize() and size > SUSPICIOUS_INI_BYTES:
        backup_ini(ini)  # 清理前留一份，万一里面有我们没识别的设置
    return doc


class _Ini:
    """够用的 INI 文本模型：保留未知节和未知键，只改我们关心的几条。"""

    def __init__(self, text: str):
        self.pre: list[str] = []
        self.sections: list[list] = []  # [[header, [lines]], ...]
        current = None
        for raw in text.replace("\r\n", "\n").split("\n"):
            line = raw.rstrip()
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                current = [stripped, []]
                self.sections.append(current)
            elif current is None:
                self.pre.append(line)
            else:
                current[1].append(line)
        while self.pre and not self.pre[-1].strip():
            self.pre.pop()
        for sec in self.sections:
            while sec[1] and not sec[1][-1].strip():
                sec[1].pop()

    def section(self, name: str) -> Optional[list]:
        for sec in self.sections:
            if sec[0].lower() == name.lower():
                return sec
        return None

    def ensure(self, name: str) -> list:
        sec = self.section(name)
        if sec is None:
            sec = [name, []]
            self.sections.append(sec)
        return sec

    def get(self, name: str, key: str) -> Optional[str]:
        sec = self.section(name)
        if sec is None:
            return None
        for line in sec[1]:
            if "=" in line and line.split("=", 1)[0].strip().lower() == key.lower():
                return line.split("=", 1)[1].strip()
        return None

    def set(self, name: str, key: str, value: str) -> None:
        sec = self.ensure(name)
        for i, line in enumerate(sec[1]):
            if "=" in line and line.split("=", 1)[0].strip().lower() == key.lower():
                sec[1][i] = f"{key}={value}"
                return
        sec[1].append(f"{key}={value}")

    def remove(self, name: str, key: str) -> bool:
        sec = self.section(name)
        if sec is None:
            return False
        for i, line in enumerate(sec[1]):
            if "=" in line and line.split("=", 1)[0].strip().lower() == key.lower():
                del sec[1][i]
                return True
        return False

    def drop_section(self, name: str) -> bool:
        for i, sec in enumerate(self.sections):
            if sec[0].lower() == name.lower():
                del self.sections[i]
                return True
        return False

    def serialize(self) -> str:
        parts: list[str] = []
        if self.pre:
            parts.append("\n".join(self.pre))
        for header, lines in self.sections:
            block = header + ("\n" + "\n".join(lines) if lines else "")
            parts.append(block)
        return "\r\n".join(parts).strip() + "\r\n"

    def sanitize(self) -> bool:
        """清理损坏痕迹：空行、重复键、内容为空的 [ViewState]。返回是否有改动。

        Windows 有时会往 [ViewState] 里反复追加空行，desktop.ini 会一路涨到几百 MB，
        之后资源管理器每次渲染该文件夹都要解析一遍，卡顿就是这么来的。
        这些空行不含任何信息，删掉是安全的；空的 ViewState 也会在下次改视图时被重建。
        """
        changed = False
        for sec in list(self.sections):
            if sec[0].lower() == "[viewstate]":
                keys = [line for line in sec[1] if line.strip()]
                has_empty = any(
                    line.split("=", 1)[1].strip() == "" for line in keys if "=" in line
                )
                if not keys or has_empty:
                    self.sections.remove(sec)
                    changed = True
                continue
            kept: list[str] = []
            seen: dict[str, int] = {}
            for line in sec[1]:
                if not line.strip():
                    changed = True
                    continue
                key = line.split("=", 1)[0].strip().lower() if "=" in line else None
                if key is not None and key in seen:
                    kept[seen[key]] = line  # 重复键保留最后一条
                    changed = True
                    continue
                if key is not None:
                    seen[key] = len(kept)
                kept.append(line)
            sec[1] = kept
        return changed

    def is_empty_of_content(self) -> bool:
        """除空节标题外没有任何内容。"""
        if any(line.strip() for line in self.pre):
            return False
        return not any(line.strip() for _, lines in self.sections for line in lines)


def apply_to_folder(
    folder: str | Path,
    ico_path: str | Path,
    tip: Optional[str] = None,
    icon_index: int = 0,
) -> None:
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"不是一个文件夹：{folder}")
    ico = Path(ico_path).resolve()
    if not ico.is_file():
        raise FileNotFoundError(f"图标文件不存在：{ico}")

    ini = folder / INI_NAME
    doc = load_document(ini)
    doc.ensure(SECTION)

    # 第一次改动时记录原始值，之后重复应用不覆盖备份
    if not doc.section(BACKUP):
        doc.ensure(BACKUP)
        for key in MANAGED_KEYS:
            original = doc.get(SECTION, key)
            doc.set(BACKUP, f"Original{key}", original if original is not None else ABSENT)
        doc.set(BACKUP, "OriginalFolderReadOnly", "1" if _attrs(folder) & FILE_ATTRIBUTE_READONLY else "0")

    doc.set(SECTION, "IconResource", f"{ico},{icon_index}")
    doc.remove(SECTION, "IconFile")
    doc.remove(SECTION, "IconIndex")
    if tip:
        doc.set(SECTION, "InfoTip", tip)
    else:
        doc.remove(SECTION, "InfoTip")

    _write_ini(ini, doc.serialize())
    _set_attrs(folder, add=FILE_ATTRIBUTE_READONLY)


def revert_folder(folder: str | Path) -> bool:
    """撤销本工具写入的样式，并把原始键值原样还原。返回是否做过修改。"""
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"不是一个文件夹：{folder}")
    ini = folder / INI_NAME
    changed = False

    if ini.is_file():
        doc = load_document(ini)
        had_backup = doc.section(BACKUP) is not None

        if had_backup:
            for key in MANAGED_KEYS:
                original = doc.get(BACKUP, f"Original{key}")
                if original is None or original == ABSENT:
                    doc.remove(SECTION, key)
                else:
                    doc.set(SECTION, key, original)
            want_readonly = doc.get(BACKUP, "OriginalFolderReadOnly")
            doc.drop_section(BACKUP)
            if want_readonly is not None:
                if want_readonly.strip() == "1":
                    _set_attrs(folder, add=FILE_ATTRIBUTE_READONLY)
                else:
                    _set_attrs(folder, remove=FILE_ATTRIBUTE_READONLY)
        else:
            # 老版本留下的样式：只清理确实指向本工具的键，避免误删用户自己的设置
            icon = doc.get(SECTION, "IconResource") or ""
            if "iconstudio" not in icon.lower():
                return False
            doc.remove(SECTION, "IconResource")
            doc.remove(SECTION, "InfoTip")
            _set_attrs(folder, remove=FILE_ATTRIBUTE_READONLY)

        if doc.is_empty_of_content():
            _set_attrs(ini, remove=FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM | FILE_ATTRIBUTE_READONLY)
            ini.unlink(missing_ok=True)
        else:
            _write_ini(ini, doc.serialize())
        changed = True

    return changed


def has_custom_style(folder: str | Path) -> bool:
    ini = Path(folder) / INI_NAME
    if not ini.is_file() or ini.stat().st_size > MAX_INI_BYTES:
        return False
    text = _read_ini(ini).lower()
    return "iconstudio" in text


def read_style(folder: str | Path) -> dict[str, str]:
    """读回 desktop.ini 的关键信息，供界面诊断使用。"""
    ini = Path(folder) / INI_NAME
    if not ini.is_file():
        return {}
    doc = load_document(ini)
    result = {}
    for key in MANAGED_KEYS:
        value = doc.get(SECTION, key)
        if value is not None:
            result[key] = value
    result["_backup"] = "1" if doc.section(BACKUP) else "0"
    return result
