"""统一的工作目录与路径管理。"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

APP_NAME = "图标工坊"
APP_ID = "IconStudio"

ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def data_dir() -> Path:
    root = os.environ.get("LOCALAPPDATA") or str(Path.home())
    p = Path(root) / APP_ID
    p.mkdir(parents=True, exist_ok=True)
    return p


def icons_dir() -> Path:
    p = data_dir() / "icons"
    p.mkdir(parents=True, exist_ok=True)
    return p


def backups_dir() -> Path:
    p = data_dir() / "backups"
    p.mkdir(parents=True, exist_ok=True)
    return p


def cache_path_for(key: str, suffix: str) -> Path:
    """按来源标识生成稳定的缓存文件名，避免重复生成。"""
    digest = hashlib.sha1(key.encode("utf-8", "ignore")).hexdigest()[:16]
    return icons_dir() / f"{digest}.{suffix}"


def resource_path(rel: str) -> Path:
    """定位打包后（_MEIPASS）或源码运行时的资源文件。"""
    import sys

    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / rel
    return Path(__file__).resolve().parents[2] / rel
