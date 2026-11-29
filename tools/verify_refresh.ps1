# Real Explorer check: capture window content via PrintWindow before/after applying a folder style.
# ASCII-only on purpose so Windows PowerShell 5.1 parses it correctly.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = 'C:\Users\Administrator\AppData\Local\Programs\Python\Python313\python.exe'
$case = Join-Path $root 'build\foldertest'
$shots = Join-Path $root 'build\shots'
$target = Join-Path $case 'parent\target'

Add-Type -AssemblyName System.Drawing
$drawRef = [System.Drawing.Bitmap].Assembly.Location
Add-Type -ReferencedAssemblies $drawRef @"
using System;
using System.Drawing;
using System.Text;
using System.Runtime.InteropServices;
public class WinShot {
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }

  public static IntPtr Find(string titlePart, string cls) {
    IntPtr found = IntPtr.Zero;
    EnumWindows(delegate(IntPtr h, IntPtr l) {
      StringBuilder sb = new StringBuilder(512); GetWindowTextW(h, sb, 512);
      StringBuilder cn = new StringBuilder(256); GetClassNameW(h, cn, 256);
      if (cn.ToString() == cls && sb.ToString().ToLower().Contains(titlePart.ToLower())) { found = h; return false; }
      return true;
    }, IntPtr.Zero);
    return found;
  }
  public static string Capture(IntPtr h, string path) {
    RECT r; GetWindowRect(h, out r);
    int w = r.Right - r.Left, ht = r.Bottom - r.Top;
    if (w <= 0 || ht <= 0) return "empty";
    using (Bitmap bmp = new Bitmap(w, ht)) {
      using (Graphics g = Graphics.FromImage(bmp)) {
        IntPtr hdc = g.GetHdc();
        PrintWindow(h, hdc, 2);
        g.ReleaseHdc(hdc);
      }
      bmp.Save(path, System.Drawing.Imaging.ImageFormat.Png);
    }
    return w + "x" + ht;
  }
  public static void Foreground(IntPtr h) { SetForegroundWindow(h); }
  public static void Close(IntPtr h) { PostMessageW(h, 0x0010, IntPtr.Zero, IntPtr.Zero); }
}
"@

if (Test-Path $case) { cmd /c rmdir /s /q "$case" 2>$null | Out-Null }
New-Item -ItemType Directory -Force -Path $target | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $case 'parent\control') | Out-Null

Start-Process explorer.exe -ArgumentList (Join-Path $case 'parent')
Start-Sleep -Seconds 3
$hwnd = [WinShot]::Find('parent', 'CabinetWClass')
if ($hwnd -eq [IntPtr]::Zero) { throw 'explorer window not found' }

[WinShot]::Foreground($hwnd)
Start-Sleep -Milliseconds 700
$tmpShot = Join-Path $env:TEMP 'ex_before.png'
Write-Output ("before: " + [WinShot]::Capture($hwnd, $tmpShot))
Copy-Item $tmpShot (Join-Path $shots 'ex_before.png') -Force

& $py (Join-Path $root 'tools\apply_folder_style.py') $target '#E5484D'
Start-Sleep -Seconds 2
$tmpShot = Join-Path $env:TEMP 'ex_after2s.png'
Write-Output ("after 2s: " + [WinShot]::Capture($hwnd, $tmpShot))
Copy-Item $tmpShot (Join-Path $shots 'ex_after2s.png') -Force

Start-Sleep -Seconds 4
$tmpShot = Join-Path $env:TEMP 'ex_after6s.png'
Write-Output ("after 6s: " + [WinShot]::Capture($hwnd, $tmpShot))
Copy-Item $tmpShot (Join-Path $shots 'ex_after6s.png') -Force

& $py -c "import sys; sys.path.insert(0, r'$root\src'); from core import folder_style, shortcut_helper; f=r'$target'; folder_style.revert_folder(f); shortcut_helper.refresh_folder(f)"
[WinShot]::Close($hwnd)
Write-Output 'done'
