<div align="center">

<img src="docs/screenshots/app_preview.png" width="112" alt="Icon Studio 图标">

# 图标工坊 · Icon Studio

把任意图片变成程序 / 快捷方式的图标，也给文件夹换上颜色或贴图。

一个小巧的 Windows 桌面工具 · Python + PySide6 + Pillow

</div>

![程序图标页](docs/screenshots/live_program.png)

## 它能做什么

- **换程序图标**：拖进任意图片，一键写进快捷方式、exe 副本或原 exe
- **换文件夹外观**：纯色或图片，改完立即生效，随时一键还原
- **图片不用转格式**：PNG / JPG / BMP / GIF / WebP / TIFF / ICO / SVG / AVIF 直接拖进来
- **十档尺寸**：内部统一生成 16/20/24/32/40/48/64/96/128/256，任务栏、资源管理器、Alt+Tab 都不糊
- **完全可逆**：改之前先记台账，随时「还原默认图标 / 还原样式」

## 下载

到 [Releases](../../releases) 下载 `IconStudio-win64.zip`，解压后双击 `图标工坊.exe` 即可，
不需要安装 Python。**`图标工坊.exe` 必须和 `_internal` 文件夹放在同一目录**，不要单独拷走 exe。

## 界面

| 图片风格 | 文件夹贴图 |
| --- | --- |
| ![风格](docs/screenshots/live_program_mono.png) | ![文件夹](docs/screenshots/live_folder_image.png) |

应用图标各尺寸（≤32 px 走简化版，避免糊成一团）：

![图标尺寸](docs/screenshots/icon_sheet.png)

## 功能与实现方式

| 功能 | 实现 |
| --- | --- |
| 任意格式 → 多尺寸 ico | Pillow 解码；SVG 用 QtSvg 渲染；透明边自动裁剪、居中留白 |
| 快捷方式图标 | `WScript.Shell` COM 的 `IconLocation`，失败时回退 PowerShell |
| 图片风格 | `imageutil.stylize()`：原图 / 扁平化（量化到 10 色、关抖动）/ 白色描边（alpha 膨胀取环 + 白色 halo）/ 单色剪影（用主题色二值化）/ 圆角图片（整图铺满正方形后把四角裁成透明，不垫底色） |
| 还原默认图标 | 改之前把原始状态记进 `%LOCALAPPDATA%\IconStudio\restore.json`（快捷方式存原 `IconLocation`、直接改 exe 存备份路径、副本与新建快捷方式存路径）。「还原默认图标」按记录反向操作：原值是空串就清空 `IconLocation`、有备份就用备份覆盖、副本与本工具新建的快捷方式直接删除 |
| 清空选择 | 文件夹页与图片面板各有一个清空入口，只清本工具的选择与预览，不动磁盘上的文件夹 |
| 改 exe 副本 | 复制 `<原名>_新图标.exe` 到原目录，再改写副本的图标资源。改写时会先把 PE 之后追加的附加数据（PyInstaller 的 PKG 归档就在这里）整段存下，写完再原样补回文件末尾——否则副本启动会报 `Could not load PyInstaller's embedded PKG archive` |
| 直接改原 exe | `BeginUpdateResource` / `UpdateResource` / `EndUpdateResource` 替换 RT_ICON + RT_GROUP_ICON，改前自动备份，必要时重算 PE 校验和；同样保留追加数据 |
| 文件夹颜色 / 图片 | 用 Pillow 画出立体文件夹图标 → 写入 `desktop.ini` 的 `IconResource`，文件夹加只读属性使其生效；系统文件夹原有的旧格式 `IconFile`/`IconIndex` 会被清理并备份到 `[.IconStudioBackup]`，还原时原值回写。底色面板两种模式都可用：纯色模式填满整个文件夹；图片模式下决定标签页、边缘和图片透明处的颜色 |
| 立即生效 | 应用样式 / 还原默认后自动重启一次 `explorer.exe`（约 1.5 秒），界面上没有开关，按钮下方注明「改完会自动重启资源管理器」。重启前先改文件夹时间戳 + 发本文件夹的 `SHCNE_UPDATEITEM`(desktop.ini) / `SHCNE_ATTRIBUTES` / `SHCNE_UPDATEITEM` / `SHCNE_UPDATEDIR`（文件夹与上级），`SHCNF_FLUSH` 保证处理完，全程约 0.1 秒，不动系统级缓存。「刷新显示」是轻量路径，只做本文件夹通知 + `ie4uinit.exe -show` |
| 排查工具 | 「诊断」按钮输出 desktop.ini 全文、属性、写入权限、图标文件是否存在，写入 `%LOCALAPPDATA%\IconStudio\diagnose.txt` |
| 畸形 desktop.ini | Windows 会让 `[ViewState]` 段反复追加空行，desktop.ini 能涨到几百 MB（实测见过 384 MB），资源管理器每次渲染、拖拽经过该文件夹都要解析一遍。超过 64 KB 自动清空行、去重复键；超过 8 MB 先压缩备份再重置；写入前还有一道 512 KB 上限兜底 |

### 关于「文件夹底色」

Windows 资源管理器本身**不支持**给文件夹设置纯色底色或背景图片（那需要自己写 shell 扩展 DLL）。
本项目把颜色或图片渲染成「文件夹形状的图标」，视觉上等价于彩色 / 贴图的文件夹，而且完全可逆。
如果你要的是真正的背景图，只能在图标范围内做文章，程序界面上也写明了这层限制。

### 公共桌面需要管理员权限

桌面上的快捷方式分两类：`%USERPROFILE%\Desktop` 是当前用户的，随便写；
`C:\Users\Public\Desktop` 是「公共桌面」（对所有用户生效），ACL 只给了 `INTERACTIVE` 读 + 执行权限，
普通权限的进程写会抛 `UnauthorizedAccessException`。

程序的处理方式：添加目标时检查 `.lnk` 可写性；应用时把无权限的目标单独归类，失败弹窗里说明原因，
并给「以管理员身份重试」——用 `ShellExecuteW("runas")` 拉起自己，通过 `--resume` 把目标、图片、
风格、底色、写入方式的选择一起带过去。不想提权也可以改用「改 exe 副本 / 直接改原 exe」。

### 风险说明

- 「直接改原 exe」会破坏数字签名，个别杀毒软件可能报警；程序正在运行时写入会失败
- 每次直接改写前都会自动备份到 `%LOCALAPPDATA%\IconStudio\backups`
- 快捷方式方式最安全：不修改程序本体

## 从源码运行

需要 Python 3.13（3.10+ 应该也能跑）：

```powershell
pip install -r requirements.txt
python src/main.py
```

## 自检与打包

```powershell
python tests/selftest.py      # 17 项核心自检（不启动界面）
python tools/ui_itest.py      # 19 项界面端到端测试
python tools/exe_copy_e2e.py  # 改 exe 副本后能否正常启动（PyInstaller PKG 完整性）
powershell -ExecutionPolicy Bypass -File build.ps1
```

打包产物是 `dist/图标工坊/` 分目录版（约 107 MB，启动不解压、约 1.1 秒）。
早期做过单文件版（44 MB）：每次启动都要把自身解压到 `%TEMP%\_MEI*` 再加载 `python313.dll`，
遇到临时目录被清理、进程被强杀、杀软扫目录时就会弹 `Failed to load Python DLL ...` 打不开，
所以改成了分目录版。手动打包：

```powershell
python -m PyInstaller --noconfirm --clean --windowed --onedir --name 图标工坊 `
  --icon resources\app.ico --manifest resources\app.manifest `
  --add-data "resources\app.ico;resources" `
  --paths src --noupx --exclude-module tkinter src\main.py
```

`resources\app.manifest` 声明 PerMonitorV2 DPI 感知，避免高分屏下窗口被系统按位图拉伸、布局尺寸算错。

## 源码结构

```
src/
  main.py                 入口（--selftest / --resume 两个隐藏参数）
  core/
    paths.py              缓存 / 备份目录、资源定位
    imageutil.py          任意图片读取、多尺寸 ICO、文件夹图标渲染、风格化
    shortcut_helper.py    快捷方式图标、创建快捷方式、刷新外壳、权限预检
    exe_res.py            PE 图标资源枚举与改写（UpdateResource + 追加数据回补）
    restore.py            改动前状态台账（还原默认图标用）
    folder_style.py       desktop.ini 写入 / 合并 / 还原 / 膨胀清理
  ui/
    main_window.py        主窗口与三个页面
    widgets.py            卡片、拖放区、模式卡、色板、多尺寸预览
    theme.py              样式表
    qtimg.py              PIL ↔ Qt 图像转换
resources/app.ico         应用图标（由 tools/make_app_icon_vector.py 生成）
resources/app.manifest    PerMonitorV2 DPI 清单
tests/selftest.py         核心逻辑自检
tools/                    开发期脚本：图标生成、截图、集成测试、探针
```

## 欢迎一起改

- 提 Issue 说清复现步骤、Windows 版本、截图（`%LOCALAPPDATA%\IconStudio\crash.log`、`diagnose.txt` 有线索）
- 提 PR 前先跑 `python tests/selftest.py` 和 `python tools/ui_itest.py`，两个都要全绿
- 代码风格：4 空格缩进、中文注释、每个模块顶部写清楚它为什么不那么显然（比如为什么必须先补回 PE 追加数据）
- 暂不支持：真正的文件夹背景图（要 shell 扩展）、macOS / Linux

## License

[MIT](LICENSE)。用 MIT 是因为它的约束最少，改完、商用、再发布都可以，保留版权声明即可。

---

## English

Icon Studio is a small Windows utility that turns any image into an icon for programs, shortcuts and folders.
It writes multi-size ICOs (16–256 px), patches PE resources while preserving the appended PKG overlay,
and styles folders through `desktop.ini` — always reversible. Built with Python, PySide6 and Pillow.
Download the prebuilt build from Releases; source builds with `pip install -r requirements.txt && python src/main.py`. MIT licensed.
