<#
Clean-Windows-profile / CI runner lifecycle verifier for Alfred (Gates 7.1, 7.4, 7.11).

Runs the full end-to-end installer lifecycle on a clean Windows profile or VM
where Alfred is not already installed and no user mailbox exists:
  install (/S) -> launch -> verify running & clean logs -> graceful quit (WM_CLOSE)
  -> uninstall (/S) -> verify zero leftover files, shortcuts, registry keys, or processes.

Refuses to run unless -AllowCleanProfileUninstall is explicitly passed and both
%LOCALAPPDATA%\Alfred and %LOCALAPPDATA%\AlfredData\alfred.sqlite3 are absent.
#>

[CmdletBinding()]
param(
  [switch]$AllowCleanProfileUninstall,
  [string]$InstallerPath
)

$ErrorActionPreference = 'Stop'

if (-not $AllowCleanProfileUninstall) {
  throw 'Refusing to run clean-profile install/uninstall test without -AllowCleanProfileUninstall.'
}

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$installVerifier = Join-Path $PSScriptRoot 'verify_windows_install.ps1'

if (-not $InstallerPath) {
  $tauriConfPath = Join-Path $repoRoot 'desktop\src-tauri\tauri.conf.json'
  $tauriConf = Get-Content -LiteralPath $tauriConfPath -Raw | ConvertFrom-Json
  $InstallerPath = Join-Path $repoRoot ("desktop\src-tauri\target\release\bundle\nsis\{0}_{1}_x64-setup.exe" -f $tauriConf.productName, $tauriConf.version)
}

if (-not (Test-Path -LiteralPath $InstallerPath)) {
  throw "Installer not found: $InstallerPath"
}

$localAppData = [Environment]::GetFolderPath('LocalApplicationData')
$appData = [Environment]::GetFolderPath('ApplicationData')
$installDir = Join-Path $localAppData 'Alfred'
$installedExe = Join-Path $installDir 'alfred-desktop.exe'
$dataDir = Join-Path $localAppData 'AlfredData'
$dbPath = Join-Path $dataDir 'alfred.sqlite3'
$desktopLog = Join-Path $dataDir 'logs\desktop.log'
$shortcutPath = Join-Path $appData 'Microsoft\Windows\Start Menu\Programs\Alfred.lnk'
$uninstallRegKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Alfred'

if ((Test-Path -LiteralPath $installDir) -or (Test-Path -LiteralPath $dbPath)) {
  throw "Refusing destructive clean-VM check: existing Alfred installation or mailbox already present under $localAppData."
}

$preDesktop = @(Get-Process -Name 'alfred-desktop' -ErrorAction SilentlyContinue)
$preBackend = @(Get-Process -Name 'alfred-backend' -ErrorAction SilentlyContinue)
if ($preDesktop.Count -ne 0 -or $preBackend.Count -ne 0) {
  throw "Expected 0 Alfred processes before starting (desktop=$($preDesktop.Count), backend=$($preBackend.Count))."
}

Add-Type @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public class AlfredWinInfo {
  public IntPtr Hwnd;
  public bool Visible;
  public string Title;
  public string ClassName;
}

public static class AlfredWin32Helper {
  public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

  [DllImport("user32.dll")]
  public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);

  [DllImport("user32.dll")]
  public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);

  [DllImport("user32.dll")]
  public static extern bool IsWindowVisible(IntPtr hWnd);

  [DllImport("user32.dll", CharSet = CharSet.Unicode)]
  public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);

  [DllImport("user32.dll", CharSet = CharSet.Unicode)]
  public static extern int GetClassName(IntPtr hWnd, StringBuilder lpClassName, int nMaxCount);

  [DllImport("user32.dll")]
  public static extern bool PostMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);

  public static List<AlfredWinInfo> GetWindowsForPid(uint targetPid) {
    var list = new List<AlfredWinInfo>();
    EnumWindows(delegate(IntPtr hwnd, IntPtr lParam) {
      uint pid;
      GetWindowThreadProcessId(hwnd, out pid);
      if (pid == targetPid) {
        var sbTitle = new StringBuilder(256);
        GetWindowText(hwnd, sbTitle, sbTitle.Capacity);
        var sbClass = new StringBuilder(256);
        GetClassName(hwnd, sbClass, sbClass.Capacity);
        var info = new AlfredWinInfo();
        info.Hwnd = hwnd;
        info.Visible = IsWindowVisible(hwnd);
        info.Title = sbTitle.ToString();
        info.ClassName = sbClass.ToString();
        list.Add(info);
      }
      return true;
    }, IntPtr.Zero);
    return list;
  }
}
"@

function Invoke-InstallVerifier {
  param([Parameter(Mandatory = $true)][ValidateSet('-ExpectStopped', '-ExpectRunning')][string]$Mode)
  if (Get-Command pwsh -ErrorAction SilentlyContinue) {
    & pwsh -NoProfile -File $installVerifier $Mode
  } else {
    & powershell -ExecutionPolicy Bypass -File $installVerifier $Mode
  }
  if ($LASTEXITCODE -ne 0) {
    throw "verify_windows_install.ps1 $Mode failed ($LASTEXITCODE)"
  }
}

Write-Output "=== 1. Clean Silent Install (/S) ==="
$instProc = Start-Process -FilePath $InstallerPath -ArgumentList '/S' -Wait -PassThru
if ($instProc.ExitCode -ne 0) {
  throw "Installer exited with code $($instProc.ExitCode)"
}
Invoke-InstallVerifier -Mode '-ExpectStopped'

Write-Output "=== 2. Launch Clean-Profile Alfred ==="
$logLinesBefore = if (Test-Path -LiteralPath $desktopLog) { (Get-Content -LiteralPath $desktopLog).Count } else { 0 }
$launched = Start-Process -FilePath $installedExe -PassThru

$mainHwnd = [IntPtr]::Zero
$readyObserved = $false
for ($i = 0; $i -lt 70; $i++) {
  Start-Sleep -Milliseconds 500
  $wins = [AlfredWin32Helper]::GetWindowsForPid([uint32]$launched.Id)
  $targetWin = $wins | Where-Object { $_.Title -eq 'Alfred' -or $_.ClassName -eq 'Tauri Window' } | Select-Object -First 1
  if (-not $targetWin) {
    $targetWin = $wins | Where-Object { $_.Visible -and $_.Title.Length -gt 0 } | Select-Object -First 1
  }
  $backs = @(Get-Process -Name 'alfred-backend' -ErrorAction SilentlyContinue)
  if ($targetWin -and $backs.Count -ge 1 -and (Test-Path -LiteralPath $desktopLog)) {
    $logSlice = (Get-Content -LiteralPath $desktopLog | Select-Object -Skip $logLinesBefore) -join "`n"
    if ($logSlice -match '"GET /health HTTP/1\.1" 200 OK' -and (Test-Path -LiteralPath $dbPath)) {
      $mainHwnd = $targetWin.Hwnd
      $readyObserved = $true
      break
    }
  }
}

if (-not $readyObserved -or $mainHwnd -eq [IntPtr]::Zero) {
  $diagDesktop = @(Get-Process -Name 'alfred-desktop' -ErrorAction SilentlyContinue).Count
  $diagBackend = @(Get-Process -Name 'alfred-backend' -ErrorAction SilentlyContinue).Count
  $diagDb = Test-Path -LiteralPath $dbPath
  Write-Host "Diagnostics: desktopProcs=$diagDesktop backendProcs=$diagBackend dbExists=$diagDb mainHwnd=$mainHwnd"
  if (Test-Path -LiteralPath $desktopLog) {
    Write-Host "=== Last 40 lines of desktop.log ==="
    Get-Content -LiteralPath $desktopLog | Select-Object -Last 40 | ForEach-Object { Write-Host $_ }
  } else {
    Write-Host "desktop.log does not exist at $desktopLog"
  }
  throw 'Launched Alfred did not reveal window and reach /health 200 on clean profile in time.'
}

Invoke-InstallVerifier -Mode '-ExpectRunning'

Write-Output "=== 3. Graceful Quit (WM_CLOSE) ==="
$posted = [AlfredWin32Helper]::PostMessage($mainHwnd, [uint32]0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
if (-not $posted) {
  throw 'Failed to post WM_CLOSE to Alfred window.'
}

$stoppedCleanly = $false
for ($i = 0; $i -lt 40; $i++) {
  Start-Sleep -Milliseconds 500
  $d = @(Get-Process -Name 'alfred-desktop' -ErrorAction SilentlyContinue).Count
  $b = @(Get-Process -Name 'alfred-backend' -ErrorAction SilentlyContinue).Count
  if ($d -eq 0 -and $b -eq 0) {
    $stoppedCleanly = $true
    break
  }
}

if (-not $stoppedCleanly) {
  throw 'Alfred desktop or backend processes did not exit cleanly after WM_CLOSE.'
}

Invoke-InstallVerifier -Mode '-ExpectStopped'

$newLogs = Get-Content -LiteralPath $desktopLog | Select-Object -Skip $logLinesBefore
$joinedLogs = $newLogs -join "`n"
if ($joinedLogs -notmatch '"POST /api/shutdown HTTP/1\.1" 200 OK' -or $joinedLogs -notmatch 'shutdown\.exited_cleanly') {
  throw 'Expected graceful sidecar shutdown records missing from desktop.log.'
}
$secretHits = @($newLogs | Where-Object { $_ -match 'GOCSPX-|token=[0-9a-f]{16,}' }).Count
if ($secretHits -gt 0) {
  throw "Found $secretHits unredacted secret lines in desktop.log."
}

Write-Output "=== 4. Real Uninstall (/S) & Zero-Leftover Verification ==="
$uninstaller = Join-Path $installDir 'uninstall.exe'
Start-Process -FilePath $uninstaller -ArgumentList '/S' | Out-Null

$removedCleanly = $false
for ($i = 0; $i -lt 50; $i++) {
  Start-Sleep -Milliseconds 500
  $dirExists = Test-Path -LiteralPath $installDir
  $lnkExists = Test-Path -LiteralPath $shortcutPath
  $regExists = Test-Path -LiteralPath $uninstallRegKey
  if (-not $dirExists -and -not $lnkExists -and -not $regExists) {
    $removedCleanly = $true
    break
  }
}

$postDesktop = @(Get-Process -Name 'alfred-desktop' -ErrorAction SilentlyContinue).Count
$postBackend = @(Get-Process -Name 'alfred-backend' -ErrorAction SilentlyContinue).Count
if (-not $removedCleanly -or $postDesktop -ne 0 -or $postBackend -ne 0) {
  throw "Uninstall left artifacts or processes behind (removed=$removedCleanly, desktop=$postDesktop, backend=$postBackend)."
}
if (-not (Test-Path -LiteralPath $dbPath)) {
  throw 'Silent uninstall unexpectedly removed user data directory without confirmation checkbox.'
}

Remove-Item -LiteralPath $dataDir -Recurse -Force -ErrorAction SilentlyContinue
Write-Output 'CLEAN_VM_LIFECYCLE_VERIFICATION_PASSED'
