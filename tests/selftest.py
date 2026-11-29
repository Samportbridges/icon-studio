"""核心模块自检：不启动 GUI，直接验证图标生成、exe 资源写入、快捷方式与文件夹样式。"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, fn) -> None:
    try:
        detail = fn() or ""
        results.append((name, True, str(detail)))
        print(f"[PASS] {name}  {detail}")
    except Exception as exc:  # noqa: BLE001
        results.append((name, False, repr(exc)))
        print(f"[FAIL] {name}  {exc!r}")


def make_sample(size=400) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((20, 20, size - 20, size - 20), fill=(240, 90, 60, 255))
    d.rectangle((60, size // 2 - 20, size - 60, size // 2 + 40), fill=(255, 240, 220, 255))
    return img


def main() -> int:
    app = QGuiApplication(sys.argv)  # noqa: F841  SVG 渲染需要 Qt 实例
    from core import exe_res, folder_style, imageutil, shortcut_helper

    tmp = Path(tempfile.mkdtemp(prefix="iconstudio_test_"))
    print("临时目录:", tmp)

    sample = make_sample()
    src_png = tmp / "sample.png"
    sample.save(src_png)

    def t_formats():
        img = imageutil.load_any_image(src_png)
        assert img.size == (400, 400) and img.mode == "RGBA"
        for ext, fmt in [(".jpg", "JPEG"), (".bmp", "BMP"), (".webp", "WEBP"), (".gif", "GIF"), (".tif", "TIFF")]:
            p = tmp / f"fmt{ext}"
            sample.convert("RGB").save(p, fmt)
            assert imageutil.load_any_image(p).mode == "RGBA", ext
        return "png/jpg/bmp/webp/gif/tiff 均可读取"

    def t_svg():
        svg = tmp / "star.svg"
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">'
            '<path d="M100 10 L123 78 L195 78 L137 121 L159 190 L100 148 L41 190 L63 121 L5 78 L77 78 Z" fill="#37b24d"/>'
            "</svg>",
            encoding="utf-8",
        )
        img = imageutil.load_any_image(svg)
        assert img.width > 0 and img.mode == "RGBA"
        return f"SVG 渲染为 {img.size}"

    def t_ico():
        out = tmp / "out.ico"
        imageutil.make_ico(src_png, out)
        entries = exe_res.read_ico_entries(out)
        assert len(entries) >= 6, entries
        ico = Image.open(out)
        assert (32, 32) in ico.info["sizes"] and (256, 256) in ico.info["sizes"], ico.info["sizes"]
        return f"{len(entries)} 个尺寸，文件 {out.stat().st_size // 1024} KB"

    def t_ico_nonsquare():
        wide = Image.new("RGBA", (800, 300), (30, 120, 220, 255))
        out = tmp / "wide.ico"
        imageutil.make_ico(wide, out)
        assert Image.open(out).size == (256, 256)
        return "非正方形图片自动居中留白"

    def t_folder_icon():
        p1 = tmp / "folder_blue.ico"
        imageutil.make_folder_ico(p1, color="#2F6BFF")
        p2 = tmp / "folder_img.ico"
        imageutil.make_folder_ico(p2, image_path=src_png)
        assert p1.stat().st_size > 1024 and p2.stat().st_size > 1024
        return f"纯色 {p1.stat().st_size // 1024}KB / 贴图 {p2.stat().st_size // 1024}KB"

    def t_exe():
        src_exe = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
        if not src_exe.is_file():
            src_exe = Path(os.environ["SystemRoot"]) / "System32" / "mspaint.exe"
        copy = tmp / "test_app.exe"
        shutil.copy2(src_exe, copy)
        before = exe_res.inspect(copy)
        assert before["pe"], before
        ico = tmp / "out.ico"
        res = exe_res.replace_icon(copy, ico, backup=True, backup_dir=tmp / "bk")
        after = exe_res.inspect(copy)
        assert res.groups >= 1
        return f"{src_exe.name} 图标组 {before['groups']}→{after['groups']}，签名={before['signed']}，备份={Path(res.backup).name}"

    def t_shortcut():
        lnk = tmp / "test.lnk"
        ico = tmp / "out.ico"
        exe = tmp / "test_app.exe"
        shortcut_helper.create_shortcut(lnk, exe, icon=ico)
        assert lnk.is_file()
        loc = shortcut_helper.read_shortcut_icon(lnk)
        assert "out.ico" in loc.lower(), loc
        shortcut_helper.set_shortcut_icon(lnk, ico)
        assert "out.ico" in shortcut_helper.read_shortcut_icon(lnk).lower()
        return f"IconLocation={shortcut_helper.read_shortcut_icon(lnk)}"

    def t_shortcut_default() -> str:
        """「还原默认」要把 IconLocation 指回目标程序自身（WScript 不接受空串）。"""
        lnk = tmp / "restore_me.lnk"
        target = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
        shortcut_helper.create_shortcut(lnk, target, icon=src_png)
        shortcut_helper.set_shortcut_icon(lnk, src_png)
        shortcut_helper.restore_shortcut_icon(lnk, "")  # 原值就是空串的情况
        loc = shortcut_helper.read_shortcut_icon(lnk)
        assert "notepad.exe" in loc.lower() and loc.endswith(",0"), loc
        shortcut_helper.restore_shortcut_icon(lnk, f"{src_png},0")  # 原值带路径的情况
        assert "sample.png" in shortcut_helper.read_shortcut_icon(lnk).lower()
        return "空串还原为目标程序图标，带路径按原值回写"

    def t_folder_style():
        folder = tmp / "styled_folder"
        folder.mkdir()
        ico = tmp / "folder_blue.ico"
        folder_style.apply_to_folder(folder, ico, tip="测试文件夹")
        ini = folder / "desktop.ini"
        assert ini.is_file()
        text = ini.read_text(encoding="utf-16")
        assert "IconResource" in text
        assert folder_style.has_custom_style(folder)
        attrs = int(folder_style._attrs(folder))
        assert attrs & 0x1, attrs
        assert folder_style.revert_folder(folder)
        assert not ini.exists(), "desktop.ini 未清理"
        return "写入 / 还原 desktop.ini 正常"

    def t_folder_style_merge():
        folder = tmp / "merge_folder"
        folder.mkdir()
        ini = folder / "desktop.ini"
        ini.write_text("[.ShellClassInfo]\r\nConfirmFileOp=0\r\nCLSID={test}\r\n", encoding="utf-16")
        ico = tmp / "folder_blue.ico"
        folder_style.apply_to_folder(folder, ico, tip="保留原内容")
        text = ini.read_text(encoding="utf-16")
        assert "ConfirmFileOp=0" in text and "IconResource" in text and "CLSID={test}" in text
        folder_style.revert_folder(folder)
        text = ini.read_text(encoding="utf-16")
        assert "IconResource" not in text and "ConfirmFileOp=0" in text
        return "已有 desktop.ini 的其它键未被破坏"

    def t_folder_style_preserve():
        """模拟系统文件夹：同时存在 IconResource / IconFile / IconIndex，应被替换并原样还原。"""
        folder = tmp / "syslike_folder"
        folder.mkdir()
        folder_style._set_attrs(folder, add=0x1)  # 系统文件夹本来就带只读
        ini = folder / "desktop.ini"
        original = (
            "[.ShellClassInfo]\r\n"
            "LocalizedResourceName=@%SystemRoot%\\system32\\shell32.dll,-21798\r\n"
            "IconResource=%SystemRoot%\\system32\\imageres.dll,-184\r\n"
            "IconFile=%SystemRoot%\\system32\\shell32.dll\r\n"
            "IconIndex=-235\r\n"
        )
        ini.write_text(original, encoding="utf-16")
        folder_style._set_attrs(ini, add=0x2 | 0x4)
        ico = tmp / "folder_blue.ico"
        style = folder_style.read_style(folder)

        folder_style.apply_to_folder(folder, ico, tip="系统文件夹测试")
        applied = folder_style.read_style(folder)
        assert "IconResource" in applied, applied
        assert "IconFile" not in applied, f"IconFile 未清除: {applied}"
        assert "IconIndex" not in applied, f"IconIndex 未清除: {applied}"
        assert "iconstudio" in applied["IconResource"].lower()

        folder_style.revert_folder(folder)
        restored = folder_style.read_style(folder)
        assert "shell32.dll" in restored.get("IconFile", ""), restored
        assert restored.get("IconIndex") == "-235", restored
        assert "imageres.dll" in restored.get("IconResource", ""), restored
        assert restored.get("InfoTip") is None, restored
        assert folder_style._attrs(folder) & 0x1, "原有只读属性被破坏"
        attrs = folder_style._attrs(ini)
        assert attrs & 0x2 and attrs & 0x4, "desktop.ini 的隐藏/系统属性被破坏"
        return "旧格式键已清理，还原后原值无损"

    def t_ini_bloat() -> str:
        """膨胀的 desktop.ini（[ViewState] 空行疯长）要被清理掉，且留备份。"""
        bloat = tmp / "ini_bloat"
        bloat.mkdir()
        ini = bloat / "desktop.ini"
        ini.write_text(
            "[ViewState]\r\nMode=\r\nVid=\r\n" + "\r\n" * (1024 * 1024 // 4),
            encoding="utf-16",
        )
        before = ini.stat().st_size
        assert before > 1024 * 1024, f"没造出膨胀文件：{before}"
        folder_style.apply_to_folder(bloat, tmp / "folder_blue.ico")
        after = ini.stat().st_size
        assert after < 4096, f"清理后仍然很大：{after}"
        assert "IconResource" in folder_style.read_style(bloat)
        from core.paths import data_dir

        backups = list((data_dir() / "backups").glob("ini_bloat*"))
        assert backups, "没有留下备份"
        return f"{before // 1024} KB → {after} 字节，已备份"

    def t_ini_huge() -> str:
        """超过 8 MB 的 desktop.ini 直接备份后重置，不做解析。"""
        huge = tmp / "ini_huge"
        huge.mkdir()
        ini = huge / "desktop.ini"
        ini.write_text("[.ShellClassInfo]\r\n" + "\r\n" * (10 * 1024 * 1024 // 4), encoding="utf-16")
        folder_style.apply_to_folder(huge, tmp / "folder_blue.ico")
        assert ini.stat().st_size < 4096, ini.stat().st_size
        folder_style.revert_folder(huge)
        assert not ini.exists(), "还原后 desktop.ini 应被删除"
        return "超限文件已重置并可还原"

    def t_shortcut_permission() -> str:
        """公共桌面这类只读位置：能识别、能去掉只读位、报错文案要说明原因。"""
        lnk = tmp / "readonly.lnk"
        shortcut_helper.create_shortcut(lnk, Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe")
        assert shortcut_helper.is_writable(lnk)
        lnk.chmod(0o444)
        try:
            assert not shortcut_helper.is_writable(lnk), "只读文件应判定为不可写"
            assert shortcut_helper.clear_readonly(lnk), "去只读位失败"
            assert shortcut_helper.is_writable(lnk), "去只读位后应可写"
            public = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop" / "x.lnk"
            msg = shortcut_helper.permission_message(public)
            assert "公共桌面" in msg and "管理员" in msg, msg
            assert "管理员" in shortcut_helper.permission_message(tmp / "y.lnk")
        finally:
            lnk.chmod(0o644)
        return "只读判定 / 去只读位 / 公共桌面提示文案正常"

    def t_styles() -> str:
        """五种风格都要产出同尺寸 RGBA；圆角图片只裁四角。"""
        for key, _name in imageutil.STYLES:
            styled = imageutil.stylize(sample, key, "#2F6BFF")
            assert styled.mode == "RGBA" and styled.size == sample.size, key
        flat = imageutil.stylize(sample, "flat")
        colors = len(flat.convert("RGB").getcolors(maxcolors=1 << 20) or [])
        colors_orig = len(sample.convert("RGB").getcolors(maxcolors=1 << 20) or [])
        assert colors <= 32, f"扁平化后颜色数仍然很多：{colors}"
        mono = imageutil.stylize(sample, "mono", "#2F6BFF")
        assert mono.getpixel((200, 200))[:3] != sample.getpixel((200, 200))[:3]

        opaque = sample.convert("RGB")  # 不透明图，才能看出四角是裁掉还是保留
        rounded = imageutil.stylize(opaque, "rounded")
        assert rounded.getpixel((1, 1))[3] == 0, "圆角图片的四角应该被裁掉"
        assert rounded.getpixel((200, 200))[3] == 255, "圆角图片的中间不该被裁"
        return f"5 种风格可用，扁平化颜色 {colors}（原图 {colors_orig}），圆角四角正确"

    def t_styled_folder() -> str:
        """风格化后的图片能贴进文件夹，且底色参数真的会改变成品。"""
        ico = tmp / "styled_folder.ico"
        imageutil.make_folder_ico(ico, color="#E5484D", image=imageutil.stylize(sample, "rounded", "#2F6BFF"))
        assert ico.stat().st_size > 4096
        other = tmp / "styled_folder2.ico"
        imageutil.make_folder_ico(other, color="#37B24D", image=imageutil.stylize(sample, "rounded", "#2F6BFF"))
        assert ico.read_bytes() != other.read_bytes(), "换底色后成品应当变化"
        return f"贴图+风格 文件夹图标 {ico.stat().st_size // 1024} KB，换底色有效"

    def t_restore_ledger() -> str:
        """还原台账能记住、查出、忘掉一条记录。"""
        from core import restore

        ledger = tmp / "fake.exe"
        ledger.write_bytes(b"MZ")
        restore.remember(ledger, "lnk", original_icon="C:\\x.ico,3")
        entry = restore.lookup(ledger)
        assert entry and entry["kind"] == "lnk" and entry["original_icon"] == "C:\\x.ico,3", entry
        assert any(e["target"] == str(ledger) for e in restore.entries())
        restore.remember(ledger, "lnk", original_icon="C:\\x.ico,3")
        restore.forget(ledger)
        assert restore.lookup(ledger) is None
        return "remember / lookup / forget 均正常"

    check("多格式读取", t_formats)
    check("SVG 渲染", t_svg)
    check("多尺寸 ICO", t_ico)
    check("非正方形图片", t_ico_nonsquare)
    check("文件夹图标渲染", t_folder_icon)
    check("exe 内嵌图标写入", t_exe)
    check("快捷方式图标", t_shortcut)
    check("快捷方式还原默认", t_shortcut_default)
    check("快捷方式权限识别", t_shortcut_permission)
    check("文件夹样式", t_folder_style)
    check("desktop.ini 合并", t_folder_style_merge)
    check("系统文件夹样式还原", t_folder_style_preserve)
    check("膨胀 desktop.ini 清理", t_ini_bloat)
    check("超大 desktop.ini 重置", t_ini_huge)
    check("图片风格", t_styles)
    check("风格化文件夹图标", t_styled_folder)
    check("还原台账", t_restore_ledger)

    failed = [r for r in results if not r[1]]
    print(f"\n结果: {len(results) - len(failed)}/{len(results)} 通过")
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
