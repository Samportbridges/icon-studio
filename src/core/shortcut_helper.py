"""快捷方式（.lnk）图标修改，以及资源管理器的图标刷新。

SHChangeNotify 的事件号必须用准确的值，用错不会报错但通知等于没发：
  SHCNE_ATTRIBUTES  0x0800
  SHCNE_UPDATEDIR   0x1000
  SHCNE_UPDATEITEM  0x2000
  SHCNE_ASSOCCHANGED 0x08000000
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import time
from ctypes import wintypes as wt
from pathlib import Path

SHCNE_ASSOCCHANGED = 0x08000000
SHCNE_UPDATEDIR = 0x00001000
SHCNE_UPDATEITEM = 0x00002000
SHCNE_ATTRIBUTES = 0x00000800
SHCNE_UPDATEIMAGE = 0x00008000

SHCNF_IDLIST = 0x0000
SHCNF_PATHW = 0x0005
SHCNF_ADDRESS = 0x0003
SHCNF_FLUSH = 0x1000
SHCNF_FLUSHNOWAIT = 0x3000

_shell32 = ctypes.WinDLL("shell32", use_last_error=True)
_shell32.SHChangeNotify.argtypes = [wt.LONG, wt.UINT, ctypes.c_wchar_p, ctypes.c_wchar_p]
_shell32.SHChangeNotify.restype = None
_shell32.SHGetFolderPathW.argtypes = [wt.HWND, ctypes.c_int, wt.HANDLE, wt.DWORD, wt.LPWSTR]


def _wsh():
    import comtypes.client

    return comtypes.client.CreateObject("WScript.Shell", dynamic=True)


def _notify(event: int, path: str | Path | None = None, wait: bool = True) -> None:
    """向外壳发一条变更通知，默认阻塞到外壳处理完（SHCNF_FLUSH）。"""
    flags = (SHCNF_FLUSH if wait else SHCNF_FLUSHNOWAIT)
    if path is not None:
        flags |= SHCNF_PATHW
    try:
        _shell32.SHChangeNotify(event, flags, str(path) if path is not None else None, None)
    except Exception:
        pass


def refresh_folder(path: str | Path) -> None:
    """让某个文件夹的图标立刻重读 desktop.ini。

    资源管理器对文件夹图标有独立缓存，单发一次 UPDATEDIR 经常不生效，
    所以这里按「desktop.ini → 文件夹属性 → 条目 → 目录」的顺序各发一次，
    并用 SHCNF_FLUSH 保证通知真正被处理完才返回。
    """
    p = Path(path)
    ini = p / "desktop.ini"
    if ini.is_file():
        _notify(SHCNE_UPDATEITEM, ini)
    _notify(SHCNE_ATTRIBUTES, p)
    _notify(SHCNE_UPDATEITEM, p)
    _notify(SHCNE_UPDATEDIR, p)
    if p.parent.exists():
        _notify(SHCNE_UPDATEDIR, p.parent)  # 上级目录里显示的就是这个文件夹


def touch_folder(path: str | Path) -> None:
    """改动文件夹的时间戳，促使资源管理器重新 stat 这个条目。"""
    try:
        os.utime(path, None)
    except Exception:
        pass


def notify_assoc_changed() -> None:
    """让整个外壳的图标缓存失效（Win11 的文件夹图标层只认这一条）。"""
    _notify(SHCNE_ASSOCCHANGED)


def rebuild_icon_cache(wait: float = 0.0) -> None:
    """调用系统自带的图标缓存重建（Win10/11 的 ie4uinit）。"""
    if wait:
        time.sleep(wait)
    if os.name != "nt":
        return
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "ie4uinit.exe"
    if not exe.is_file():
        return
    for arg in ("-show",):
        try:
            subprocess.run(
                [str(exe), arg],
                capture_output=True,
                timeout=25,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass


def refresh_shell(path: str | Path | None = None, deep: bool = False) -> None:
    """通用刷新入口。path 为空时通知全局，传入路径时只刷该文件夹。"""
    if path is None:
        _notify(SHCNE_ASSOCCHANGED)
    else:
        refresh_folder(path)
    if deep:
        rebuild_icon_cache(wait=0.15)


def restart_explorer() -> bool:
    """重启资源管理器进程，用于图标缓存怎么都刷不掉时的兜底。"""
    if os.name != "nt":
        return False
    try:
        subprocess.run(
            ["taskkill", "/f", "/im", "explorer.exe"],
            capture_output=True,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        pass
    time.sleep(1.2)
    try:
        subprocess.Popen(["explorer.exe"], close_fds=True)
    except Exception:
        return False
    return True


def clear_shortcut_icon(lnk_path: str | Path) -> None:
    """回到默认图标。

    WScript 的 IconLocation 不接受空串（会抛 "Value does not fall within the
    expected range"），所以这里指向「目标程序自身的 0 号图标」——效果与默认一致。
    """
    lnk = Path(lnk_path).resolve()
    if not lnk.is_file():
        raise FileNotFoundError(f"快捷方式不存在：{lnk}")
    target = shortcut_target(lnk)
    if target is None:
        raise OSError("读不到快捷方式的目标程序")
    set_shortcut_icon(lnk, target, 0)


def shortcut_target(lnk_path: str | Path) -> Path | None:
    """读快捷方式指向的目标程序。"""
    try:
        shell = _wsh()
        target = str(shell.CreateShortCut(str(lnk_path)).TargetPath or "").strip()
        return Path(target) if target else None
    except Exception:
        return None


def is_writable(path: str | Path) -> bool:
    """能不能写这个文件（只读属性也算不可写，ACL 拒绝则一定不可写）。"""
    p = Path(path)
    try:
        if not p.is_file():
            return False
        with open(p, "r+b"):
            return True
    except OSError:
        return False


def clear_readonly(path: str | Path) -> bool:
    """去掉只读属性；返回是否本来就没有只读。"""
    import stat as _stat

    p = Path(path)
    mode = p.stat().st_mode
    if not mode & _stat.S_IWRITE:
        p.chmod(mode | _stat.S_IWRITE)
        return True
    return False


class ShortcutPermissionError(OSError):
    """快捷方式所在位置不允许当前账户写入（典型：公共桌面、ProgramData）。"""


def permission_message(lnk: Path) -> str:
    public = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"
    try:
        in_public = lnk.parent.resolve() == public.resolve()
    except Exception:
        in_public = False
    where = (
        "它位于「公共桌面」，对所有用户生效，普通权限只能读、不能改"
        if in_public
        else "它所在的目录或文件本身不允许当前账户写入"
    )
    return (
        f"改不了这个快捷方式：{lnk.name}\n{where}。\n\n"
        "可以这样处理：\n"
        "① 右键「图标工坊」→「以管理员身份运行」，再改一次；\n"
        "② 或改用「改 exe 副本 / 直接改原 exe」，所有指向它的快捷方式会跟着变。"
    )


def set_shortcut_icon(lnk_path: str | Path, ico_path: str | Path, index: int = 0) -> None:
    """把 .lnk 的 IconLocation 指向指定的 ico。"""
    lnk = Path(lnk_path).resolve()
    ico = Path(ico_path).resolve()
    if not lnk.is_file():
        raise FileNotFoundError(f"快捷方式不存在：{lnk}")

    if not is_writable(lnk):
        clear_readonly(lnk)  # 只读属性可以顺手去掉，ACL 拒绝去不掉
        if not is_writable(lnk):
            raise ShortcutPermissionError(permission_message(lnk))

    try:
        shell = _wsh()
        shortcut = shell.CreateShortCut(str(lnk))
        shortcut.IconLocation = f"{ico},{index}"
        shortcut.Save()
        return
    except Exception:
        pass  # 回退到 PowerShell，保证功能可用

    import subprocess

    ps = (
        "$ErrorActionPreference='Stop';"
        "$s=New-Object -ComObject WScript.Shell;"
        f"$sc=$s.CreateShortCut('{str(lnk).replace(chr(39), chr(39) + chr(39))}');"
        f"$sc.IconLocation='{str(ico).replace(chr(39), chr(39) + chr(39))},{index}';"
        "$sc.Save()"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        err = (proc.stderr or "").strip()
        if "UnauthorizedAccess" in err or "拒绝访问" in err or "denied" in err.lower():
            raise ShortcutPermissionError(permission_message(lnk))
        raise OSError(f"修改快捷方式失败：{err or '未知错误'}")


def create_shortcut(
    lnk_path: str | Path,
    target: str | Path,
    icon: str | Path | None = None,
    working_dir: str | Path | None = None,
    description: str = "",
) -> Path:
    """在指定位置创建（或覆盖）一个指向 target 的快捷方式。"""
    lnk = Path(lnk_path)
    lnk.parent.mkdir(parents=True, exist_ok=True)
    target = Path(target).resolve()
    icon_loc = f"{Path(icon).resolve()},0" if icon else f"{target},0"
    work = str(Path(working_dir).resolve()) if working_dir else str(target.parent)

    try:
        shell = _wsh()
        sc = shell.CreateShortCut(str(lnk))
        sc.TargetPath = str(target)
        sc.WorkingDirectory = work
        sc.IconLocation = icon_loc
        if description:
            sc.Description = description
        sc.Save()
        return lnk
    except Exception:
        pass

    import subprocess

    def q(v: str) -> str:
        return "'" + str(v).replace("'", "''") + "'"

    ps = (
        "$ErrorActionPreference='Stop';"
        "$s=New-Object -ComObject WScript.Shell;"
        f"$sc=$s.CreateShortCut({q(str(lnk))});"
        f"$sc.TargetPath={q(str(target))};"
        f"$sc.WorkingDirectory={q(work)};"
        f"$sc.IconLocation={q(icon_loc)};"
        + (f"$sc.Description={q(description)};" if description else "")
        + "$sc.Save()"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
        capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        raise OSError(f"创建快捷方式失败：{proc.stderr.strip() or '未知错误'}")
    return lnk


def desktop_dir() -> Path:
    """获取当前用户的桌面路径（兼容 OneDrive 重定向）。"""
    try:
        import ctypes
        from ctypes import wintypes as wt

        buf = ctypes.create_unicode_buffer(260)
        _shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf)  # CSIDL_DESKTOPDIRECTORY
        if buf.value:
            return Path(buf.value)
    except Exception:
        pass
    return Path.home() / "Desktop"


def find_desktop_shortcut_for(exe_path: str | Path) -> Path | None:
    """在桌面找一个已指向该 exe 的快捷方式。"""
    target = str(Path(exe_path).resolve()).lower()
    desktop = desktop_dir()
    if not desktop.is_dir():
        return None
    for lnk in desktop.glob("*.lnk"):
        try:
            shell = _wsh()
            if str(Path(shell.CreateShortCut(str(lnk)).TargetPath).resolve()).lower() == target:
                return lnk
        except Exception:
            continue
    return None


def read_shortcut_icon(lnk_path: str | Path) -> str:
    try:
        shell = _wsh()
        return str(shell.CreateShortCut(str(lnk_path)).IconLocation)
    except Exception:
        return ""


def restore_shortcut_icon(lnk_path: str | Path, original: str) -> None:
    """按记录下来的 IconLocation 还原快捷方式；原来是空串就清空回默认图标。"""
    original = (original or "").strip()
    if not original:
        clear_shortcut_icon(lnk_path)
        return
    head, sep, tail = original.rpartition(",")
    if sep and tail.strip().lstrip("-").isdigit():
        set_shortcut_icon(lnk_path, head, int(tail.strip()))
    else:
        set_shortcut_icon(lnk_path, original, 0)


def is_shortcut(path: str | Path) -> bool:
    return Path(path).suffix.lower() == ".lnk"
