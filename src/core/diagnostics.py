"""文件夹样式的诊断报告：解释为什么某个文件夹改不动。"""
from __future__ import annotations

import time
from pathlib import Path

from . import folder_style


def _attr_text(value: int) -> str:
    bits = []
    for name, flag in (("只读", 0x1), ("隐藏", 0x2), ("系统", 0x4), ("目录", 0x10)):
        if value & flag:
            bits.append(name)
    return "/".join(bits) or "普通"


def folder_report(folder: str | Path) -> str:
    folder = Path(folder)
    lines: list[str] = [f"诊断时间：{time.strftime('%Y-%m-%d %H:%M:%S')}", f"目标文件夹：{folder}", ""]

    if not folder.is_dir():
        lines.append("✗ 路径不是一个存在的文件夹")
        return "\n".join(lines)

    attrs = folder_style._attrs(folder)
    lines.append(f"文件夹属性：{_attr_text(attrs)}（原始值 0x{attrs:X}）")
    if not attrs & folder_style.FILE_ATTRIBUTE_READONLY:
        lines.append("  · 没有只读属性：desktop.ini 有可能被资源管理器忽略（应用样式时会自动补上）")

    # 写权限
    probe = folder / ".iconstudio_write_test"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        lines.append("写入权限：正常")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"写入权限：失败（{exc}）——这个文件夹可能受保护，桌面式修改不会生效")

    ini = folder / folder_style.INI_NAME
    lines.append("")
    if not ini.is_file():
        lines.append("desktop.ini：不存在（说明还没应用过样式，或已被删除）")
    else:
        ini_attrs = folder_style._attrs(ini)
        lines.append(f"desktop.ini：存在，属性 {_attr_text(ini_attrs)}")
        try:
            size = ini.stat().st_size
            nlines = 0
            if size < 1024 * 1024:
                with open(ini, "rb") as fh:
                    for _ in fh:
                        nlines += 1
            lines.append(f"  文件大小 {size} 字节" + (f" / {nlines} 行" if nlines else ""))
            if size > folder_style.SUSPICIOUS_INI_BYTES:
                lines.append(
                    "  ⚠ 异常：这个 desktop.ini 明显偏大（正常只有几百字节）。"
                    "空行膨胀会让资源管理器每次渲染、拖拽经过该文件夹都很卡，"
                    "下次应用或还原时会自动清理并备份。"
                )
        except Exception:
            pass
        if ini.stat().st_size > folder_style.MAX_INI_BYTES:
            lines.append("  （文件过大，跳过内容显示，避免卡住）")
            return "\n".join(lines)
        try:
            content = folder_style._read_ini(ini)
            lines.append("  内容如下：")
            for line in content.replace("\r\n", "\n").split("\n"):
                if line.strip():
                    lines.append("    " + line)
        except Exception as exc:  # noqa: BLE001
            lines.append(f"  读取失败：{exc}")

        style = folder_style.read_style(folder)
        if style.get("IconFile") or style.get("IconIndex"):
            lines.append(
                "  ⚠ 仍存在旧格式键 IconFile/IconIndex，它们会抢在 IconResource 之前生效"
            )
        icon_value = style.get("IconResource", "")
        if icon_value:
            icon_path = icon_value.rsplit(",", 1)[0]
            p = Path(icon_path)
            exists = p.is_file()
            size = p.stat().st_size if exists else 0
            lines.append(f"  图标文件：{'存在' if exists else '缺失'}  {icon_path}  {size} 字节")
            if not exists:
                lines.append("  ⚠ 图标文件不存在，文件夹会回退成默认图标")
        if style.get("_backup") != "1":
            lines.append("  · 没有本工具的备份段（可能是旧版本写入的样式）")

    # 是否系统文件夹
    ini_text = folder_style._read_ini(ini) if ini.is_file() else ""
    lines.append("")
    if "localizedresourcename" in ini_text.lower():
        lines.append("文件夹类型：系统/已知文件夹（desktop.ini 带 LocalizedResourceName），缓存更重")
    else:
        lines.append("文件夹类型：普通文件夹")

    lines.append("")
    lines.append("建议：先点「刷新显示」；仍不变就再点一次「应用样式」（每次应用都会自动重启资源管理器）。")
    return "\n".join(lines)


def save_report(folder: str | Path) -> Path:
    from .paths import data_dir

    out = data_dir() / "diagnose.txt"
    out.write_text(folder_report(folder), encoding="utf-8")
    return out
