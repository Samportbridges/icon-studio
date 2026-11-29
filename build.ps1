$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host '== 1. 检查依赖 =='
python -c "import PySide6, PIL, comtypes, PyInstaller" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host '缺少依赖，正在安装…'
    python -m pip install --disable-pip-version-check PySide6-Essentials Pillow comtypes pyinstaller
}

Write-Host '== 2. 生成应用图标 =='
python tools\make_app_icon.py

Write-Host '== 3. 核心自检 =='
python tests\selftest.py
if ($LASTEXITCODE -ne 0) { throw '核心自检未通过，已中止打包' }

Write-Host '== 4. 关闭正在运行的旧版本 =='
Get-Process -Name '图标工坊' -ErrorAction SilentlyContinue | Stop-Process -Force

Write-Host '== 5. PyInstaller 打包（分目录，启动不解压） =='
python -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name '图标工坊' `
    --icon 'resources\app.ico' `
    --manifest 'resources\app.manifest' `
    --add-data 'resources\app.ico;resources' `
    --paths src --noupx --exclude-module tkinter `
    src\main.py

if (-not (Test-Path 'dist\图标工坊\图标工坊.exe')) { throw '打包失败：未找到 dist\图标工坊\图标工坊.exe' }

Write-Host '== 6. 打包产物自检 =='
$log = Join-Path $env:TEMP 'iconstudio_pack_selftest.log'
if (Test-Path $log) { Remove-Item $log -Force }
& 'dist\图标工坊\图标工坊.exe' --selftest $log | Out-Null
$code = $LASTEXITCODE
Get-Content $log -ErrorAction SilentlyContinue | Select-Object -Last 3
if ($code -ne 0) { throw "打包产物自检失败（退出码 $code），日志：$log" }

$size = ((Get-ChildItem 'dist\图标工坊' -Recurse -File | Measure-Object Length -Sum).Sum) / 1MB
Write-Host ("打包完成：dist\图标工坊\  {0:N0} MB（整个文件夹一起搬，单拿 exe 打不开）" -f $size)
