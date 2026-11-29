import os, sys, tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication
from core import shortcut_helper as sh, restore
from ui.main_window import MainWindow

app = QApplication(sys.argv)
win = MainWindow()
page = win.pages[0]

tmp = Path(tempfile.mkdtemp())
lnk = tmp / "demo_target.lnk"
target = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
img = (ROOT / "build" / "samples" / "demo.png").resolve()
sh.create_shortcut(lnk, target, icon=img)
original = sh.read_shortcut_icon(lnk)
print("原始:", original)

page.add_targets([str(lnk)])
page.set_image_from_paths([str(img)])
page.style_combo.setCurrentIndex(page.style_combo.findData("outline"))
page.apply_all()
app.processEvents()
after = sh.read_shortcut_icon(lnk)
print("改后:", after)
entry = restore.lookup(lnk)
print("台账:", entry)
page._restore_entry(entry)
restored = sh.read_shortcut_icon(lnk)
print("还原:", restored)
print("结果:", "PASS" if (after != original and restored == original) else "FAIL")
lnk.unlink()
