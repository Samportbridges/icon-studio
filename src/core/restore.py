"""改动前状态记录，让「还原默认图标」知道该回到哪里。

每次改程序/快捷方式图标之前，先把原始状态记进
`%LOCALAPPDATA%\\IconStudio\\restore.json`：快捷方式存原来的 IconLocation，
直接改 exe 的存备份文件路径，改副本的存副本路径。还原时按记录反向操作。
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

from .paths import data_dir

LEDGER_NAME = "restore.json"


def _file() -> Path:
    return data_dir() / LEDGER_NAME


def key_of(path: str | Path) -> str:
    """统一的目标标识：解析成绝对路径并展开 8.3 短名，避免同一个文件两种写法。"""
    try:
        p = Path(path).resolve()
    except Exception:
        p = Path(path)
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetLongPathNameW(str(p), buf, len(buf)):
            p = Path(buf.value)
    except Exception:
        pass
    return str(p).lower()


_key = key_of


def _load() -> dict[str, dict]:
    p = _file()
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save(data: dict[str, dict]) -> None:
    p = _file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def remember(target: str | Path, kind: str, **fields) -> None:
    """记录一条改动前的状态；同一目标重复改只保留最早那条。"""
    data = _load()
    key = _key(target)
    if key in data and data[key].get("kind") == kind:
        data[key]["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        _save(data)
        return
    entry = {"target": str(target), "kind": kind, "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    entry.update({k: (str(v) if isinstance(v, Path) else v) for k, v in fields.items()})
    data[key] = entry
    _save(data)


def lookup(target: str | Path) -> Optional[dict]:
    return _load().get(_key(target))


def forget(target: str | Path) -> None:
    data = _load()
    if data.pop(_key(target), None) is not None:
        _save(data)


def entries() -> list[dict]:
    return list(_load().values())
