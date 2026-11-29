"""端到端验证「改 exe 副本」：改写图标后副本必须还能正常启动。

PyInstaller 的 exe 把 PKG 归档追加在 PE 末尾，改写资源时若不把这段补回去，
启动就会报 “Could not load PyInstaller's embedded PKG archive”。
本脚本就在真实产物上验证这一点。
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core import exe_res  # noqa: E402

DEPLOYED = ROOT.parent / "图标工坊（免解压版）" / "图标工坊.exe"


def main() -> int:
    if not DEPLOYED.is_file():
        print(f"找不到交付版 exe：{DEPLOYED}")
        return 2

    # 副本必须和 _internal 同目录，否则 onedir 版找不到依赖
    copy = DEPLOYED.with_name("图标工坊_副本自检.exe")
    copy.write_bytes(DEPLOYED.read_bytes())

    before = copy.stat().st_size
    overlay = len(exe_res._overlay_of(copy))
    try:
        exe_res.replace_icon(copy, ROOT / "resources" / "app.ico", backup=False)
        after = copy.stat().st_size

        log = Path(tempfile.mkdtemp()) / "selftest.txt"
        proc = subprocess.run([str(copy), "--selftest", str(log)], timeout=120)
        text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
        ok = proc.returncode == 0 and "SELFTEST_RESULT=PASS" in text
        print(f"体积 {before} → {after}（附加数据 {overlay} 字节已保留）")
        print(f"副本启动 {'PASS' if ok else 'FAIL'}（退出码 {proc.returncode}）")
        return 0 if ok else 1
    finally:
        copy.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
