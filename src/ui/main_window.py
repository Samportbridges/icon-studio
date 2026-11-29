"""主窗口与三个功能区页面。"""
from __future__ import annotations

import ctypes
import shutil
import time
from pathlib import Path
from typing import Optional

from PIL import Image
from PySide6.QtCore import QFileInfo, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QFileDialog, QFileIconProvider, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressDialog, QPushButton, QScrollArea,
    QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from core import exe_res, folder_style, imageutil, restore, shortcut_helper
from core.paths import APP_NAME, ICON_SIZES, cache_path_for, icons_dir, resource_path

from .qtimg import pil_to_pixmap
from .theme import QSS


def _page_scroll(layout: QHBoxLayout) -> QScrollArea:
    """整页内容放进一个滚动容器：小屏 / 高缩放下窗口可能比布局的最小宽高更小，
    让滚动条出现，而不是把右侧或底部的卡片直接裁掉。"""
    host = QWidget()
    host.setLayout(layout)
    scroll = QScrollArea()
    scroll.setObjectName("ContentScroll")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    # 不让内容的最小尺寸顶住窗口：窗口窄/矮时由滚动条兜底，而不是把卡片裁掉
    scroll.setMinimumSize(0, 0)
    scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    scroll.setWidget(host)
    return scroll

from .widgets import Card, ChevronCombo, DropZone, ModeCard, StepCard, SwatchBar, icon_strip, muted

PRESET_COLORS = [
    "#2F6BFF", "#7C5CFF", "#C026D3", "#E5484D", "#F76808", "#F5B800",
    "#37B24D", "#0FA3A3", "#00A6F4", "#8A94A6", "#1B2430", "#8B5A2B",
]


def human_size(num: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024 or unit == "GB":
            return f"{num:.0f}{unit}" if unit == "B" else f"{num:.1f}{unit}"
        num /= 1024
    return f"{num:.1f}GB"


# ------------------------------------------------------------------ 程序图标页
class ProgramPage(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.targets: list[Path] = []
        self.image_path: Optional[Path] = None
        self.mode = "shortcut"
        self.style = "original"
        self.style_color = "#2F6BFF"
        self._provider = QFileIconProvider()
        self._build()

    # -- 构建界面 ------------------------------------------------------
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 20, 26, 18)
        root.setSpacing(14)

        head = QVBoxLayout()
        head.setSpacing(4)
        title = QLabel("程序图标")
        title.setObjectName("PageTitle")
        desc = QLabel("把任意图片换成程序或快捷方式的图标，PNG / JPG / WebP / GIF / SVG 都能直接用。")
        desc.setObjectName("PageDesc")
        head.addWidget(title)
        head.addWidget(desc)
        root.addLayout(head)

        content = QHBoxLayout()
        content.setSpacing(14)
        left_host = QWidget()
        left = QVBoxLayout(left_host)
        left.setContentsMargins(0, 0, 6, 0)
        left.setSpacing(12)
        right = QVBoxLayout()
        right.setSpacing(12)
        content.addWidget(left_host, 5)
        content.addLayout(right, 4)
        root.addWidget(_page_scroll(content), 1)
        card1 = StepCard(1, "选择要改图标的程序", "支持拖入 .exe 或桌面快捷方式（.lnk），可一次添加多个")
        self.drop_target = DropZone("把程序拖到这里", "或点击此区域选择文件", modes="file", icon="📦")
        self.drop_target.files_dropped.connect(self.add_targets)
        self.drop_target.clicked.connect(self.choose_targets)
        card1.body.addWidget(self.drop_target)

        self.target_list = QListWidget()
        self.target_list.setObjectName("TargetList")
        self.target_list.setMinimumHeight(88)
        self.target_list.setMaximumHeight(100)
        self.target_list.setToolTip("选中后可点删除")
        card1.body.addWidget(self.target_list)

        row = QHBoxLayout()
        row.setSpacing(8)
        btn_add = QPushButton("添加文件")
        btn_add.setObjectName("Ghost")
        btn_add.clicked.connect(self.choose_targets)
        btn_del = QPushButton("删除选中")
        btn_del.setObjectName("Ghost")
        btn_del.clicked.connect(self.remove_selected)
        btn_clear = QPushButton("清空")
        btn_clear.setObjectName("Ghost")
        btn_clear.clicked.connect(self.clear_targets)
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        row.addWidget(btn_clear)
        row.addStretch(1)
        card1.body.addLayout(row)
        left.addWidget(card1)

        # 2. 图片
        card2 = StepCard(2, "选择新图标图片", "自动裁掉透明边、居中并生成 10 种尺寸，小图标不再糊")
        self.drop_image = DropZone("拖入一张图片", "PNG / JPG / BMP / GIF / WebP / TIFF / SVG / AVIF", modes="file", icon="🖼")
        self.drop_image.files_dropped.connect(self.set_image_from_paths)
        self.drop_image.clicked.connect(self.choose_image)
        card2.body.addWidget(self.drop_image)

        preview_row = QHBoxLayout()
        preview_row.setSpacing(10)
        self.thumb = QLabel()
        self.thumb.setFixedSize(52, 52)
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setObjectName("PreviewCanvas")
        self.image_name = QLabel("尚未选择图片")
        self.image_name.setObjectName("Hint")
        self.image_name.setWordWrap(True)
        preview_row.addWidget(self.thumb)
        preview_row.addWidget(self.image_name, 1)
        card2.body.addLayout(preview_row)

        style_row = QHBoxLayout()
        style_row.setSpacing(8)
        style_label = QLabel("风格")
        style_label.setObjectName("Hint")
        self.style_combo = ChevronCombo()
        for key, name in imageutil.STYLES:
            self.style_combo.addItem(name, key)
        self.style_combo.setToolTip("在原图基础上做处理，例如扁平化会压掉渐变的中间层次")
        self.style_combo.currentIndexChanged.connect(self.on_style)
        self.style_color_btn = QPushButton("底色")
        self.style_color_btn.setObjectName("Ghost")
        self.style_color_btn.setMinimumWidth(84)
        self.style_color_btn.clicked.connect(self.pick_style_color)
        self.style_color_btn.setVisible(False)
        style_row.addWidget(style_label)
        style_row.addWidget(self.style_combo, 1)
        style_row.addWidget(self.style_color_btn)
        card2.body.addLayout(style_row)

        self.style_hint = QLabel(imageutil.STYLE_HINTS["original"])
        self.style_hint.setObjectName("Hint")
        self.style_hint.setWordWrap(True)
        card2.body.addWidget(self.style_hint)
        left.addWidget(card2)

        # 3. 应用方式
        card3 = StepCard(3, "选择应用方式", "")
        self.mode_cards: dict[str, ModeCard] = {}
        specs = [
            ("shortcut", "只改快捷方式", "只替换桌面快捷方式的图标，完全不动原程序，最安全", "推荐", False),
            ("copy", "改 exe 副本", "复制一份程序再改副本图标，原文件不动，适合想保留原版的人", "", False),
            ("inplace", "直接改原 exe", "写入程序本体，会破坏数字签名，部分杀软可能报警", "有风险", True),
        ]
        for key, name, desc, badge, danger in specs:
            mc = ModeCard(name, desc, badge=badge, danger=danger)
            mc.setMinimumHeight(46)
            mc.clicked.connect(lambda k=key: self.set_mode(k))
            card3.body.addWidget(mc)
            self.mode_cards[key] = mc

        self.chk_desktop = QCheckBox("改完副本后，在桌面创建一个指向新副本的快捷方式")
        self.chk_desktop.setChecked(True)
        card3.body.addWidget(self.chk_desktop)
        left.addWidget(card3)
        left.addStretch(1)

        # 右列：预览 / 执行 / 日志
        card_prev = Card("图标预览")
        self.big_preview = QLabel("选择图片后，这里显示成品图标")
        self.big_preview.setObjectName("PreviewCanvas")
        self.big_preview.setStyleSheet("color:#A6B0C0; font-size:12px;")
        self.big_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.big_preview.setMinimumHeight(104)
        card_prev.body.addWidget(self.big_preview)
        self.strip_preview = QLabel("生成后会显示 16 → 256 各尺寸的实际效果")
        self.strip_preview.setObjectName("Hint")
        self.strip_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.strip_preview.setWordWrap(True)
        card_prev.body.addWidget(self.strip_preview)
        right.addWidget(card_prev)

        card_run = Card("执行")
        self.btn_apply = QPushButton("开始更换图标")
        self.btn_apply.setObjectName("Primary")
        self.btn_apply.setMinimumHeight(40)
        self.btn_apply.clicked.connect(self.apply_all)
        card_run.body.addWidget(self.btn_apply)

        self.status = QLabel("先添加程序，再选择图片")
        self.status.setObjectName("StatusInfo")
        self.status.setWordWrap(True)
        card_run.body.addWidget(self.status)

        btn_refresh = QPushButton("图标没变？点我刷新图标缓存")
        btn_refresh.setObjectName("Ghost")
        btn_refresh.clicked.connect(self.force_refresh)
        card_run.body.addWidget(btn_refresh)

        self.btn_restore = QPushButton("还原默认图标")
        self.btn_restore.setObjectName("Ghost")
        self.btn_restore.setToolTip("把列表里的程序/快捷方式图标恢复成你改之前的样子")
        self.btn_restore.clicked.connect(self.restore_defaults)
        card_run.body.addWidget(self.btn_restore)
        right.addWidget(card_run)

        card_log = Card("处理记录")
        self.log = QPlainTextEdit()
        self.log.setObjectName("Log")
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(400)
        self.log.setMinimumHeight(140)
        card_log.body.addWidget(self.log)
        right.addWidget(card_log, 1)

        self.set_mode("shortcut")

    # -- 小工具 --------------------------------------------------------
    def _placeholder(self, size: int) -> QPixmap:
        pix = QPixmap(size, size)
        pix.fill(Qt.GlobalColor.transparent)
        return pix

    def _say(self, text: str, level: str = "info") -> None:
        names = {"info": "StatusInfo", "ok": "StatusOk", "err": "StatusErr"}
        self.status.setObjectName(names.get(level, "StatusInfo"))
        self.status.setText(text)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def _log(self, text: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self.log.appendPlainText(f"[{stamp}] {text}")

    def _refresh_list(self) -> None:
        self.target_list.clear()
        for path in self.targets:
            item = QListWidgetItem(f"{path.name}")
            item.setToolTip(str(path))
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setSizeHint(QSize(0, 34))
            try:
                icon = self._provider.icon(QFileInfo(str(path)))
                if not icon.isNull():
                    item.setIcon(icon)
            except Exception:
                pass
            self.target_list.addItem(item)
        count = len(self.targets)
        self.drop_target.title_label.setText("把程序拖到这里" if not count else f"已添加 {count} 个程序")
        if count:
            self._say(f"已添加 {count} 个目标，选择图片后即可执行", "info")

    # -- 目标管理 ------------------------------------------------------
    def choose_targets(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择程序或快捷方式", str(Path.home() / "Desktop"),
            "程序与快捷方式 (*.exe *.lnk);;所有文件 (*)",
        )
        if files:
            self.add_targets(files)

    def add_targets(self, paths: list[str]) -> None:
        accepted, rejected = 0, 0
        for raw in paths:
            p = Path(raw)
            if p.is_file() and p.suffix.lower() in {".exe", ".lnk"}:
                if p.resolve() not in [t.resolve() for t in self.targets]:
                    self.targets.append(p)
                    accepted += 1
                    if p.suffix.lower() == ".lnk" and not shortcut_helper.is_writable(p):
                        self._log(
                            f"⚠ {p.name}：在受保护位置（例如公共桌面），"
                            "普通权限改不了，需要「以管理员身份运行」本程序"
                        )
            else:
                rejected += 1
        if rejected:
            self._log(f"跳过 {rejected} 个不支持的文件（只支持 .exe / .lnk）")
        if accepted:
            self._refresh_list()

    def remove_selected(self) -> None:
        rows = [i.row() for i in self.target_list.selectedIndexes()]
        for row in sorted(rows, reverse=True):
            del self.targets[row]
        self._refresh_list()

    def clear_targets(self) -> None:
        self.targets.clear()
        self._refresh_list()

    # -- 图片 ----------------------------------------------------------
    def choose_image(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in sorted(imageutil.SUPPORTED_EXTS))
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择图标图片", str(Path.home() / "Pictures"),
            f"图片文件 ({patterns});;所有文件 (*)",
        )
        if files:
            self.set_image_from_paths(files[:1])

    def set_image_from_paths(self, paths: list[str]) -> None:
        for raw in paths:
            p = Path(raw)
            if p.is_file() and imageutil.is_supported(p):
                try:
                    img = imageutil.load_any_image(p)
                except Exception as exc:  # noqa: BLE001
                    self._say(f"图片读取失败：{exc}", "err")
                    return
                self.image_path = p
                self.thumb.setPixmap(pil_to_pixmap(imageutil.fit_square(img, 52)))
                self.image_name.setText(f"{p.name}   {img.width}×{img.height}")
                self.drop_image.title_label.setText("已选择图片，可继续拖入替换")
                self._render_preview()
                self._say("图片已就绪，点「开始更换图标」执行", "ok")
                return
        self._say("这个文件不是可识别的图片格式", "err")

    # -- 风格 ----------------------------------------------------------
    def on_style(self, _index: int = 0) -> None:
        self.style = self.style_combo.currentData() or "original"
        self.style_hint.setText(imageutil.STYLE_HINTS.get(self.style, ""))
        self.style_color_btn.setVisible(self.style in {"mono"})
        self._render_preview()

    def pick_style_color(self) -> None:
        color = QColorDialog.getColor(QColor(self.style_color), self, "选择风格底色")
        if color.isValid():
            self.style_color = color.name()
            self.style_color_btn.setText(f"底色 {self.style_color.upper()}")
            self._render_preview()

    def _styled_image(self):
        """读原图并按当前风格处理，供预览和生成共用。"""
        assert self.image_path
        base = imageutil.load_any_image(self.image_path)
        return imageutil.stylize(base, self.style, self.style_color)

    def _render_preview(self) -> None:
        if not self.image_path:
            return
        try:
            styled = self._styled_image()
        except Exception:  # noqa: BLE001
            return
        self.big_preview.setText("")
        self.big_preview.setPixmap(pil_to_pixmap(imageutil.fit_square(styled, 96), 96))
        images = [(size, imageutil.fit_square(styled, size)) for size in (16, 24, 32, 48, 64)]
        images.append((96, imageutil.fit_square(styled, 96)))
        self.strip_preview.setPixmap(icon_strip(images, height=64))
        self.strip_preview.setText("")


    # -- 模式 ----------------------------------------------------------
    def set_mode(self, key: str) -> None:
        self.mode = key
        for name, card in self.mode_cards.items():
            card.set_checked(name == key)
        self.chk_desktop.setVisible(key == "copy")

    # -- 执行 ----------------------------------------------------------
    def apply_all(self) -> None:
        if not self.targets:
            self._say("请先添加至少一个程序", "err")
            return
        if not self.image_path:
            self._say("请先选择一张图片", "err")
            return

        if self.mode == "inplace":
            unsigned_note = ""
            signed = [t for t in self.targets if t.suffix.lower() == ".exe" and exe_res.inspect(t)["signed"]]
            if signed:
                unsigned_note = f"\n\n注意：其中 {len(signed)} 个程序带数字签名，改完后签名会失效。"
            ok = QMessageBox.warning(
                self, "确认直接修改原程序？",
                "该方式会把新图标写进 exe 本体。\n\n"
                "· 会破坏程序原有的数字签名\n"
                "· 个别杀毒软件可能因此报警\n"
                "· 程序若正在运行会写入失败\n\n"
                "每次修改前都会自动备份原文件，可在「关于」里查看备份位置。"
                + unsigned_note,
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ok,
                QMessageBox.StandardButton.Cancel,
            )
            if ok != QMessageBox.StandardButton.Ok:
                self._say("已取消", "info")
                return

        ico = self._prepare_ico()
        if not ico:
            return

        ok_count, fail_count = 0, 0
        errors: list[str] = []
        denied: list[str] = []
        progress = QProgressDialog("正在处理…", "取消", 0, len(self.targets), self)
        progress.setWindowTitle("更换图标")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)

        for idx, target in enumerate(self.targets, start=1):
            progress.setValue(idx - 1)
            progress.setLabelText(f"{target.name}（{idx}/{len(self.targets)}）")
            QApplication.processEvents()
            if progress.wasCanceled():
                self._log("用户中止了批量处理")
                break
            try:
                message = self._apply_one(target, ico)
                ok_count += 1
                self._log(f"✓ {target.name}：{message}")
            except shortcut_helper.ShortcutPermissionError:
                fail_count += 1
                denied.append(target.name)
                self._log(f"✗ {target.name}：没有写入权限（需要管理员身份）")
            except Exception as exc:  # noqa: BLE001
                fail_count += 1
                errors.append(f"{target.name}：{exc}")
                self._log(f"✗ {target.name}：{exc}")
            QApplication.processEvents()

        progress.setValue(len(self.targets))
        shortcut_helper.refresh_shell(deep=True)

        if fail_count == 0:
            self._say(f"完成，{ok_count} 个目标全部处理成功", "ok")
        else:
            self._say(f"完成：成功 {ok_count} 个，失败 {fail_count} 个", "err")
            text = "\n".join(errors[:8])
            if denied:
                note = (
                    "下面这些快捷方式没有写入权限，没改成：\n  "
                    + "、".join(denied[:8])
                    + "\n\n它们通常位于「公共桌面」（对所有用户生效），普通权限只能读。\n"
                    "点「以管理员身份重试」会自动带着当前的选择重新打开；"
                    "也可以改用「改 exe 副本 / 直接改原 exe」。"
                )
                text = note + (("\n\n" + text) if text else "")
            if text:
                box = QMessageBox(self)
                box.setWindowTitle("部分目标处理失败")
                box.setIcon(QMessageBox.Icon.Warning)
                box.setText(text)
                btn_admin = None
                if denied:
                    btn_admin = box.addButton("以管理员身份重试", QMessageBox.ButtonRole.AcceptRole)
                box.addButton("知道了", QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if btn_admin is not None and box.clickedButton() is btn_admin:
                    # 提权重启是主窗口的事（要保存整窗状态），页面只负责发起
                    win = self.window()
                    if hasattr(win, "relaunch_as_admin"):
                        win.relaunch_as_admin()

    # -- 还原默认 ------------------------------------------------------
    def _related_entries(self, targets: list[Path]) -> list[dict]:
        wanted = set()
        for t in targets:
            for p in (t, t.with_name(f"{t.stem}_新图标{t.suffix}") if t.suffix.lower() == ".exe" else t):
                wanted.add(restore.key_of(p))
        out = []
        for entry in restore.entries():
            if restore.key_of(entry.get("target", "")) in wanted:
                out.append(entry)
        # 本工具当时新建的快捷方式：可能指向副本，也要一起清掉
        seen = {str(e.get("target")) for e in out}
        for entry in restore.entries():
            if entry.get("kind") != "created_lnk" or str(entry.get("target")) in seen:
                continue
            target = Path(entry.get("target", ""))
            if not target.is_file():
                continue
            real = shortcut_helper.shortcut_target(target)
            if real and str(Path(real).resolve()).lower() in wanted:
                out.append(entry)
        return out

    @staticmethod
    def _describe_entry(entry: dict) -> str:
        target = Path(entry.get("target", ""))
        kind = entry.get("kind")
        if kind == "lnk":
            return f"把 {target.name} 的图标恢复到改之前的状态"
        if kind == "created_lnk":
            return f"删除当时新建的快捷方式 {target.name}"
        if kind == "exe_copy":
            return f"删除生成的副本 {target.name}"
        if kind == "exe_direct":
            return f"用备份覆盖还原 {target.name}"
        return f"处理 {target.name}"

    def _restore_entry(self, entry: dict) -> str:
        target = Path(entry.get("target", ""))
        kind = entry.get("kind")
        if kind == "lnk":
            if not target.is_file():
                restore.forget(target)
                return f"{target.name} 已不存在，跳过"
            original = entry.get("original_icon", "") or ""
            head = original.rpartition(",")[0] if "," in original else original
            if head and Path(head).is_file():
                shortcut_helper.restore_shortcut_icon(target, original)
                note = "已恢复原来的图标"
            else:
                shortcut_helper.clear_shortcut_icon(target)
                note = "原图标文件已不在，已回到程序自带图标"
            restore.forget(target)
            return f"{target.name}：{note}"
        if kind == "created_lnk":
            if target.is_file():
                target.unlink()
            restore.forget(target)
            return f"已删除当时新建的 {target.name}"
        if kind == "exe_copy":
            if target.is_file():
                target.unlink()
            restore.forget(target)
            return f"已删除副本 {target.name}"
        if kind == "exe_direct":
            backup = entry.get("backup") or ""
            if not backup or not Path(backup).is_file():
                raise RuntimeError("找不到当时的备份文件，无法还原")
            exe_res.restore_from_backup(target, backup)
            restore.forget(target)
            return f"已用备份还原 {target.name}"
        restore.forget(target)
        return f"{target.name} 的记录已忽略"

    def restore_defaults(self) -> None:
        if not self.targets:
            self._say("请先把要还原的程序添加到列表", "err")
            return
        related = self._related_entries(self.targets)
        if not related:
            self._say("这些目标没有改过图标的记录，当前就是默认图标", "info")
            return

        plan = "\n".join(f"· {self._describe_entry(e)}" for e in related)
        ask = QMessageBox.question(
            self, "还原默认图标",
            f"将对 {len(related)} 项做以下还原：\n\n{plan}\n\n"
            "「删除」的动作会移除本工具生成的文件，不会动你原来的程序。",
            QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ok,
            QMessageBox.StandardButton.Ok,
        )
        if ask != QMessageBox.StandardButton.Ok:
            self._say("已取消还原", "info")
            return

        ok_count, fails = 0, []
        for entry in related:
            try:
                self._log(f"↺ {self._restore_entry(entry)}")
                ok_count += 1
            except Exception as exc:  # noqa: BLE001
                fails.append(f"{Path(entry.get('target', '')).name}：{exc}")
                self._log(f"✗ 还原失败：{exc}")
        shortcut_helper.refresh_shell(deep=True)
        if fails:
            self._say(f"还原完成 {ok_count} 项，失败 {len(fails)} 项", "err")
            QMessageBox.warning(self, "部分项目还原失败", "\n".join(fails[:8]))
        else:
            self._say(f"已全部还原为默认图标（{ok_count} 项）", "ok")

    def _prepare_ico(self) -> Optional[Path]:
        assert self.image_path
        stamp = (
            f"{self.image_path.resolve()}|{self.image_path.stat().st_mtime_ns}"
            f"|{self.style}|{self.style_color}"
        )
        out = cache_path_for(stamp, "ico")
        try:
            imageutil.make_ico(self._styled_image(), out)
        except Exception as exc:  # noqa: BLE001
            self._say(f"生成图标失败：{exc}", "err")
            return None
        self._render_preview()
        return out

    def _apply_one(self, target: Path, ico: Path) -> str:
        suffix = target.suffix.lower()
        if suffix == ".lnk":
            original = shortcut_helper.read_shortcut_icon(target)
            shortcut_helper.set_shortcut_icon(target, ico)
            restore.remember(target, "lnk", original_icon=original)
            return "快捷方式图标已更新"
        if suffix != ".exe":
            raise ValueError("只能处理 .exe 或 .lnk")

        if self.mode == "shortcut":
            lnk = shortcut_helper.find_desktop_shortcut_for(target)
            if lnk:
                original = shortcut_helper.read_shortcut_icon(lnk)
                shortcut_helper.set_shortcut_icon(lnk, ico)
                restore.remember(lnk, "lnk", original_icon=original)
                return f"已更新桌面快捷方式 {lnk.name}"
            new_lnk = shortcut_helper.desktop_dir() / f"{target.stem}.lnk"
            if new_lnk.exists():
                new_lnk = shortcut_helper.desktop_dir() / f"{target.stem}（新图标）.lnk"
            shortcut_helper.create_shortcut(new_lnk, target, icon=ico)
            restore.remember(new_lnk, "created_lnk")
            return f"已创建桌面快捷方式 {new_lnk.name}"

        if self.mode == "copy":
            dest = target.with_name(f"{target.stem}_新图标{target.suffix}")
            shutil.copy2(target, dest)
            res = exe_res.replace_icon(dest, ico, backup=False)
            restore.remember(dest, "exe_copy", source=str(target))
            note = f"副本已生成：{dest.name}"
            if self.chk_desktop.isChecked():
                lnk = shortcut_helper.desktop_dir() / f"{target.stem}（新图标）.lnk"
                shortcut_helper.create_shortcut(lnk, dest, icon=ico)
                restore.remember(lnk, "created_lnk")
                note += "，已建桌面快捷方式"
            return note

        res = exe_res.replace_icon(target, ico, backup=True)
        restore.remember(target, "exe_direct", backup=res.backup or "")
        extra = "，签名会失效" if res.signed else ""
        return f"原程序图标已替换（已备份 {Path(res.backup).name if res.backup else '无'}）{extra}"

    def force_refresh(self) -> None:
        shortcut_helper.refresh_shell(deep=True)
        self._log("已通知资源管理器并重建图标缓存；若仍未变化，按一下 F5 或重启资源管理器")


# ------------------------------------------------------------------ 文件夹页
class FolderPage(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.folder: Optional[Path] = None
        self.mode = "color"
        self.color = PRESET_COLORS[0]
        self.image_path: Optional[Path] = None
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 20, 26, 18)
        root.setSpacing(14)

        head = QVBoxLayout()
        head.setSpacing(4)
        title = QLabel("文件夹样式")
        title.setObjectName("PageTitle")
        desc = QLabel("给文件夹套上颜色或图片。原理是把外观渲染成文件夹图标，写入 desktop.ini，随时可还原。")
        desc.setObjectName("PageDesc")
        head.addWidget(title)
        head.addWidget(desc)
        root.addLayout(head)

        content = QHBoxLayout()
        content.setSpacing(14)
        left_host = QWidget()
        left = QVBoxLayout(left_host)
        left.setContentsMargins(0, 0, 6, 0)
        left.setSpacing(12)
        right = QVBoxLayout()
        right.setSpacing(12)
        content.addWidget(left_host, 5)
        content.addLayout(right, 4)
        root.addWidget(_page_scroll(content), 1)

        card1 = StepCard(1, "选择文件夹", "拖入一个文件夹，或点击浏览")
        self.drop_folder = DropZone("把文件夹拖到这里", "支持任意本地文件夹", modes="folder", icon="📁")
        self.drop_folder.files_dropped.connect(self.set_folders)
        self.drop_folder.clicked.connect(self.choose_folder)
        card1.body.addWidget(self.drop_folder)

        path_row = QHBoxLayout()
        self.path_label = QLabel("未选择文件夹")
        self.path_label.setObjectName("Hint")
        self.path_label.setWordWrap(True)
        btn_pick = QPushButton("浏览")
        btn_pick.setObjectName("Ghost")
        btn_pick.clicked.connect(self.choose_folder)
        btn_clear = QPushButton("清空")
        btn_clear.setObjectName("Ghost")
        btn_clear.setToolTip("取消当前选中的文件夹，不会改动文件夹本身")
        btn_clear.clicked.connect(self.clear_folder)
        path_row.addWidget(self.path_label, 1)
        path_row.addWidget(btn_pick)
        path_row.addWidget(btn_clear)
        card1.body.addLayout(path_row)
        left.addWidget(card1)

        card2 = StepCard(2, "选择外观", "颜色会渲染成立体文件夹；图片会铺满文件夹正面")
        mode_row = QHBoxLayout()
        mode_row.setSpacing(10)
        self.mode_cards: dict[str, ModeCard] = {}
        for key, name, d in [
            ("color", "纯色", "选一个颜色生成同色文件夹"),
            ("image", "图片", "把图片铺进文件夹正面"),
        ]:
            mc = ModeCard(name, d)
            mc.setMinimumHeight(50)
            mc.clicked.connect(lambda k=key: self.set_mode(k))
            mode_row.addWidget(mc)
            self.mode_cards[key] = mc
        card2.body.addLayout(mode_row)

        # 图片面板（放在底色之前：先选图，再调文件夹底色）
        self.image_panel = QWidget()
        ip = QVBoxLayout(self.image_panel)
        ip.setContentsMargins(0, 6, 0, 0)
        ip.setSpacing(8)
        self.drop_img = DropZone("拖入一张图片", "PNG / JPG / WebP / SVG…", modes="file", icon="🖼")
        self.drop_img.files_dropped.connect(self.set_image_from_paths)
        self.drop_img.clicked.connect(self.choose_image)
        ip.addWidget(self.drop_img)
        self.img_name = QLabel("尚未选择图片")
        self.img_name.setObjectName("Hint")
        ip.addWidget(self.img_name)

        img_style_row = QHBoxLayout()
        img_style_row.setSpacing(8)
        img_style_label = QLabel("风格")
        img_style_label.setObjectName("Hint")
        self.img_style_combo = ChevronCombo()
        for key, name in imageutil.STYLES:
            self.img_style_combo.addItem(name, key)
        self.img_style_combo.currentIndexChanged.connect(lambda _: self.update_preview())
        self.img_style_btn = QPushButton("移除图片")
        self.img_style_btn.setObjectName("Ghost")
        self.img_style_btn.setToolTip("清空已选图片，回到纯色模式")
        self.img_style_btn.clicked.connect(self.clear_image)
        img_style_row.addWidget(img_style_label)
        img_style_row.addWidget(self.img_style_combo, 1)
        img_style_row.addWidget(self.img_style_btn)
        ip.addLayout(img_style_row)
        card2.body.addWidget(self.image_panel)

        # 底色面板：纯色模式是文件夹本体颜色；图片模式下决定标签页、边缘和图片透明处的颜色
        self.color_panel = QWidget()
        cp = QVBoxLayout(self.color_panel)
        cp.setContentsMargins(0, 6, 0, 0)
        cp.setSpacing(8)
        self.color_caption = muted("文件夹底色：图片模式下决定标签页、边缘和图片透明处的颜色")
        cp.addWidget(self.color_caption)
        self.swatches = SwatchBar(PRESET_COLORS)
        self.swatches.color_selected.connect(self.on_color)
        cp.addWidget(self.swatches)
        crow = QHBoxLayout()
        self.hex_label = QLabel(self.color.upper())
        self.hex_label.setObjectName("Hint")
        btn_custom = QPushButton("自定义颜色…")
        btn_custom.setObjectName("Ghost")
        btn_custom.clicked.connect(self.pick_custom_color)
        crow.addWidget(self.hex_label, 1)
        crow.addWidget(btn_custom)
        cp.addLayout(crow)
        card2.body.addWidget(self.color_panel)

        tip_row = QHBoxLayout()
        tip_row.setSpacing(8)
        tip_label = QLabel("鼠标悬停提示")
        tip_label.setObjectName("Hint")
        self.tip_edit = QLineEdit()
        self.tip_edit.setPlaceholderText("可选，例如：项目资料（留空则不设置）")
        self.tip_edit.textChanged.connect(lambda _: self.update_preview())
        tip_row.addWidget(tip_label)
        tip_row.addWidget(self.tip_edit, 1)
        card2.body.addLayout(tip_row)
        left.addWidget(card2)
        left.addStretch(1)

        card_prev = Card("效果预览")
        self.folder_preview = QLabel()
        self.folder_preview.setObjectName("PreviewCanvas")
        self.folder_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.folder_preview.setMinimumHeight(200)
        card_prev.body.addWidget(self.folder_preview)
        self.small_strip = QLabel()
        self.small_strip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_prev.body.addWidget(self.small_strip)
        note = muted("资源管理器里实际显示的大小会略有差异，小尺寸下会自动简化细节。")
        card_prev.body.addWidget(note)
        right.addWidget(card_prev)

        card_run = Card("应用到文件夹")
        self.btn_apply = QPushButton("应用样式")
        self.btn_apply.setObjectName("Primary")
        self.btn_apply.setMinimumHeight(40)
        self.btn_apply.clicked.connect(self.apply_style)
        card_run.body.addWidget(self.btn_apply)

        row = QHBoxLayout()
        btn_revert = QPushButton("还原默认")
        btn_revert.setObjectName("Danger")
        btn_revert.clicked.connect(self.revert_style)
        btn_refresh = QPushButton("刷新显示")
        btn_refresh.setObjectName("Ghost")
        btn_refresh.clicked.connect(self.refresh_display)
        btn_diag = QPushButton("诊断")
        btn_diag.setObjectName("Ghost")
        btn_diag.setToolTip("检查该文件夹的 desktop.ini、属性与图标文件，写出诊断报告")
        btn_diag.clicked.connect(self.diagnose)
        row.addWidget(btn_revert)
        row.addWidget(btn_refresh)
        row.addWidget(btn_diag)
        row.addStretch(1)
        card_run.body.addLayout(row)

        # 不加勾选框：应用样式后一律自动重启资源管理器，确保图标立刻生效
        self.restart_after_apply = True  # 仅供自动化测试关掉，界面不暴露
        restart_note = muted(
            "改完会自动重启资源管理器（约 1.5 秒），确保图标立刻生效；"
            "期间屏幕会闪一下、已打开的文件夹窗口会重新打开，属正常现象。"
        )
        card_run.body.addWidget(restart_note)

        self.status = QLabel("先选择一个文件夹")
        self.status.setObjectName("StatusInfo")
        self.status.setWordWrap(True)
        card_run.body.addWidget(self.status)

        tip = muted(
            "说明：Windows 资源管理器本身不允许给文件夹设置底色或背景图，"
            "本工具是用「文件夹形状的图标」来实现彩色 / 贴图效果；"
            "desktop.ini 会被隐藏，点「还原默认」即可彻底恢复。"
        )
        card_run.body.addWidget(tip)
        right.addWidget(card_run)
        right.addStretch(1)

        self.set_mode("color")
        self.update_preview()

    # -- 选择 ----------------------------------------------------------
    def choose_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择文件夹", str(Path.home()))
        if path:
            self.set_folders([path])

    def set_folders(self, paths: list[str]) -> None:
        for raw in paths:
            p = Path(raw)
            if p.is_dir():
                self.folder = p
                self.path_label.setText(str(p))
                self.drop_folder.title_label.setText("已选择文件夹")
                self._say("文件夹已就绪", "ok")
                self.update_preview()
                return
        self._say("请拖入一个文件夹", "err")

    def clear_folder(self) -> None:
        """清空已选文件夹，只影响本工具的选择状态。"""
        self.folder = None
        self.path_label.setText("未选择文件夹")
        self.drop_folder.title_label.setText("把文件夹拖到这里")
        self._say("已清空选择的文件夹", "info")
        self.update_preview()

    def clear_image(self) -> None:
        self.image_path = None
        self.img_name.setText("尚未选择图片")
        self.set_mode("color")
        self._say("已移除图片，回到纯色模式", "info")

    def choose_image(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in sorted(imageutil.SUPPORTED_EXTS))
        path, _ = QFileDialog.getOpenFileName(
            self, "选择图片", str(Path.home() / "Pictures"), f"图片文件 ({patterns});;所有文件 (*)"
        )
        if path:
            self.set_image_from_paths([path])

    def set_image_from_paths(self, paths: list[str]) -> None:
        for raw in paths:
            p = Path(raw)
            if p.is_file() and imageutil.is_supported(p):
                self.image_path = p
                self.img_name.setText(p.name)
                self.set_mode("image")
                self.update_preview()
                return
        self._say("这不是可识别的图片", "err")

    def pick_custom_color(self) -> None:
        color = QColorDialog.getColor(QColor(self.color), self, "选择文件夹颜色")
        if color.isValid():
            self.on_color(color.name())

    def on_color(self, hexcolor: str) -> None:
        self.color = hexcolor
        self.hex_label.setText(hexcolor.upper())
        self.update_preview()

    def set_mode(self, key: str) -> None:
        self.mode = key
        for name, card in self.mode_cards.items():
            card.set_checked(name == key)
        # 底色两种模式都用：图片模式下它是文件夹边缘与透明处的颜色
        self.color_panel.setVisible(True)
        self.image_panel.setVisible(key == "image")
        self.update_preview()

    # -- 预览 ----------------------------------------------------------
    def img_style(self) -> str:
        return self.img_style_combo.currentData() or "original"

    def _styled_folder_image(self):
        """把图片按当前风格处理一次，预览与生成共用。"""
        assert self.image_path
        base = imageutil.load_any_image(self.image_path)
        return imageutil.stylize(base, self.img_style(), self.color)

    def _current_master(self):
        if self.mode == "image" and self.image_path:
            try:
                img = self._styled_folder_image()
            except Exception:  # noqa: BLE001
                return imageutil.render_folder_icon(256, color=self.color)
            return imageutil.render_folder_icon(256, color=self.color, image=img)
        return imageutil.render_folder_icon(256, color=self.color)

    def update_preview(self) -> None:
        master = self._current_master()
        self.folder_preview.setPixmap(pil_to_pixmap(master, 176))
        styled = None
        if self.mode == "image" and self.image_path:
            try:
                styled = self._styled_folder_image()
            except Exception:  # noqa: BLE001
                styled = None
        images = []
        for size in (16, 24, 32, 48, 64):
            small = imageutil.render_folder_icon(size, color=self.color, image=styled)
            images.append((size, small))
        self.small_strip.setPixmap(icon_strip(images, height=56))

    # -- 执行 ----------------------------------------------------------
    def apply_style(self) -> None:
        if not self.folder:
            self._say("请先选择一个文件夹", "err")
            return
        if self.mode == "image" and not self.image_path:
            self._say("请先选择图片", "err")
            return
        label = f"{self.folder}|{self.mode}|{self.color}|{self.image_path}|{self.img_style()}"
        ico = cache_path_for(label, "ico")
        try:
            if self.mode == "image" and self.image_path:
                imageutil.make_folder_ico(ico, color=self.color, image=self._styled_folder_image())
            else:
                imageutil.make_folder_ico(ico, color=self.color)
            folder_style.apply_to_folder(self.folder, ico, tip=self.tip_edit.text().strip() or None)
            self._publish_change("样式已应用")
        except Exception as exc:  # noqa: BLE001
            self._say(f"应用失败：{exc}", "err")

    def _publish_change(self, done: str = "已改好", allow_restart: bool = True, deep: bool = False) -> None:
        """刷新分两条路径，各自只做必要的工作：

        · 重启路径（应用样式/还原时固定走这条）：只改时间戳 + 发本文件夹的条目通知，然后重启一次资源管理器。
          explorer 启动时会重读 desktop.ini，因此不需要 ie4uinit，也不需要让全局图标缓存失效
          （那两步会把整机图标全部重建一遍，期间拖拽、右键都会明显变卡）。
        · 轻量路径（「刷新显示」用）：本文件夹通知 + ie4uinit，不重启、不碰全局缓存。
        """
        if not self.folder:
            return
        shortcut_helper.touch_folder(self.folder)
        shortcut_helper.refresh_folder(self.folder)

        if allow_restart and self.restart_after_apply:
            self._say(f"{done}，正在重启资源管理器…（屏幕会闪一下）", "info")
            QApplication.processEvents()
            if shortcut_helper.restart_explorer():
                self._say(f"{done}，图标已立即生效，重新打开文件夹就能看到", "ok")
            else:
                self._say(f"{done}，但自动重启资源管理器没成功，请手动结束并重启 explorer.exe", "err")
            return

        if deep:
            QApplication.processEvents()
            shortcut_helper.rebuild_icon_cache(wait=0.15)
            shortcut_helper.refresh_folder(self.folder)
            self._say(f"{done}，图标缓存已重建", "ok")
            return

        self._say(f"{done}；若 3 秒内还没变，点「刷新显示」", "ok")

    def revert_style(self) -> None:
        if not self.folder:
            self._say("请先选择一个文件夹", "err")
            return
        try:
            changed = folder_style.revert_folder(self.folder)
        except Exception as exc:  # noqa: BLE001
            self._say(f"还原失败：{exc}", "err")
            return
        if not changed:
            self._say("这个文件夹没有本工具写入的样式", "err")
            return
        self._publish_change("已还原为默认外观")

    def refresh_display(self) -> None:
        if not self.folder:
            shortcut_helper.refresh_shell()
            self._say("已通知资源管理器刷新", "ok")
            return
        self._publish_change("已重新读取 desktop.ini", allow_restart=False, deep=True)

    def diagnose(self) -> None:
        if not self.folder:
            self._say("请先选择一个文件夹", "err")
            return
        from core import diagnostics

        try:
            report = diagnostics.folder_report(self.folder)
            path = diagnostics.save_report(self.folder)
        except Exception as exc:  # noqa: BLE001
            self._say(f"诊断失败：{exc}", "err")
            return
        box = QMessageBox(self)
        box.setWindowTitle("文件夹样式诊断")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"报告已保存到：\n{path}")
        box.setDetailedText(report)
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.exec()
        self._say("诊断报告已生成，把里面的内容发我就能定位", "info")

    def _say(self, text: str, level: str = "info") -> None:
        names = {"info": "StatusInfo", "ok": "StatusOk", "err": "StatusErr"}
        self.status.setObjectName(names.get(level, "StatusInfo"))
        self.status.setText(text)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)


# ------------------------------------------------------------------ 关于页
class AboutPage(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 20, 26, 18)
        root.setSpacing(14)

        title = QLabel("关于与风险说明")
        title.setObjectName("PageTitle")
        root.addWidget(title)

        card = Card("三种改图标方式的差别")
        for line in [
            "① 只改快捷方式：只动 .lnk 里的图标路径，原程序一个字节都不改，随时可以把快捷方式删掉重来。",
            "② 改 exe 副本：先复制一份 <原名>_新图标.exe，再改写副本的图标资源，原文件保持原样，适合想保留原版的情况。",
            "③ 直接改原 exe：用系统 UpdateResource 接口替换 exe 内的图标资源，会破坏原有数字签名，个别杀软可能报警，程序正在运行时无法写入。",
        ]:
            label = QLabel(line)
            label.setWordWrap(True)
            label.setStyleSheet("color:#4A5568; font-size:12px;")
            card.body.addWidget(label)
        root.addWidget(card)

        card2 = Card("数据都存放在哪里")
        paths = [
            ("生成的 ico 图标", icons_dir()),
            ("原程序自动备份", icons_dir().parent / "backups"),
        ]
        for name, p in paths:
            row = QHBoxLayout()
            k = QLabel(name)
            k.setStyleSheet("color:#33415C; font-size:12px;")
            v = QLabel(str(p))
            v.setObjectName("Hint")
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            row.addWidget(k)
            row.addWidget(v, 1)
            card2.body.addLayout(row)
        hint = muted("备份只在「直接改原 exe」时生成；确认新图标没问题后可以自行删除备份文件夹。")
        card2.body.addWidget(hint)
        root.addWidget(card2)

        card3 = Card("技术栈")
        stack = muted(
            "Python 3.13 + PySide6（Qt 6）+ Pillow。图片统一转成 16/20/24/32/40/48/64/96/128/256 十种尺寸的 ICO；"
            "SVG 走 QtSvg 渲染；exe 图标通过 kernel32 的 BeginUpdateResource / UpdateResource / EndUpdateResource 写入；"
            "快捷方式通过 WScript.Shell COM 接口修改 IconLocation；文件夹样式通过 desktop.ini 的 IconResource。"
        )
        card3.body.addWidget(stack)
        root.addWidget(card3)

        card4 = Card("版本")
        card4.body.addWidget(muted("图标工坊 1.0 · 本地单机运行，不联网、不上传任何文件。"))
        root.addWidget(card4)
        root.addStretch(1)


# ------------------------------------------------------------------ 主窗口
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} · 图标与文件夹样式工具")
        self._fit_to_screen()
        self._build()
        self._apply_app_icon()

    def _fit_to_screen(self) -> None:
        """按屏幕可用区域自适应，避免高 DPI 下窗口超出屏幕。"""
        default_w, default_h = 1160, 880
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        if avail is not None and avail.width() > 0:
            w = min(default_w, int(avail.width() * 0.94))
            h = min(default_h, int(avail.height() * 0.92))
            self.resize(w, h)
            self.setMinimumSize(min(760, w), min(560, h))
            frame_center = self.rect().center()
            self.move(
                avail.center().x() - frame_center.x(),
                avail.center().y() - frame_center.y(),
            )
        else:
            self.resize(default_w, default_h)
            self.setMinimumSize(760, 560)

    def _apply_app_icon(self) -> None:
        for rel in ("resources/app.ico", "app.ico"):
            p = resource_path(rel)
            if p.is_file():
                self.setWindowIcon(QIcon(str(p)))
                return

    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(210)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(16, 20, 16, 16)
        sb.setSpacing(6)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = QLabel("🎨")
        logo.setFixedSize(34, 34)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("background:#E9F0FF; border-radius:9px; font-size:18px;")
        brand.addWidget(logo)
        bt = QVBoxLayout()
        bt.setSpacing(0)
        name = QLabel(APP_NAME)
        name.setObjectName("BrandTitle")
        sub = QLabel("Icon Studio")
        sub.setObjectName("BrandSub")
        bt.addWidget(name)
        bt.addWidget(sub)
        brand.addLayout(bt, 1)
        sb.addLayout(brand)
        sb.addSpacing(18)

        self.nav_buttons: list[QPushButton] = []
        for idx, (label, icon) in enumerate([("程序图标", "🚀"), ("文件夹样式", "📁"), ("关于", "ⓘ")]):
            btn = QPushButton(f"  {icon}   {label}")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self.switch_page(i))
            sb.addWidget(btn)
            self.nav_buttons.append(btn)
        sb.addStretch(1)

        version = QLabel("v1.0 · 本地运行")
        version.setObjectName("Version")
        sb.addWidget(version)
        layout.addWidget(sidebar)

        self.stack = QStackedWidget()
        self.pages = [ProgramPage(), FolderPage(), AboutPage()]
        for page in self.pages:
            self.stack.addWidget(page)
        layout.addWidget(self.stack, 1)

        self.switch_page(0)

    def switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)

    # -- 提权 / 状态恢复 -------------------------------------------------
    def load_state(self, path: str | Path) -> None:
        """以管理员身份重启后，把上次的选择装回来。"""
        import json

        page = self.pages[0]
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            return
        try:
            targets = [t for t in data.get("targets", []) if Path(t).is_file()]
            style = data.get("style") or ""
            idx = page.style_combo.findData(style)
            if idx >= 0:
                page.style_combo.setCurrentIndex(idx)
            color = data.get("style_color") or ""
            if color:
                page.style_color = color
                page.style_color_btn.setText(f"底色 {color.upper()}")
            image = data.get("image") or ""
            if image and Path(image).is_file():
                page.set_image_from_paths([image])
            if targets:
                page.add_targets(targets)
            mode = data.get("mode") or ""
            if mode in {"shortcut", "copy", "inplace"}:
                page.set_mode(mode)
            page.chk_desktop.setChecked(bool(data.get("desktop", page.chk_desktop.isChecked())))
            page._say("已以管理员身份重新打开，选择都还在，可以直接执行", "ok")
        finally:
            try:
                Path(path).unlink()
            except Exception:
                pass

    def relaunch_as_admin(self) -> None:
        """保存当前选择，用 ShellExecute 的 runas 重新拉起自身。"""
        import json
        import sys
        import tempfile

        page = self.pages[0]
        state = {
            "targets": [str(t) for t in page.targets],
            "image": str(page.image_path) if page.image_path else "",
            "style": page.style,
            "style_color": page.style_color,
            "mode": page.mode,
            "desktop": page.chk_desktop.isChecked(),
        }
        path = Path(tempfile.gettempdir()) / "iconstudio_resume.json"
        try:
            path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            page._say(f"保存当前选择失败：{exc}", "err")
            return

        exe = Path(sys.executable)
        try:
            ret = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", str(exe), f'--resume="{path}"', str(exe.parent), 1
            )
        except Exception as exc:  # noqa: BLE001
            page._say(f"提权失败：{exc}", "err")
            return
        if int(ret or 0) <= 32:
            page._say("已取消提权，程序继续以普通权限运行", "err")
            return
        QApplication.quit()
