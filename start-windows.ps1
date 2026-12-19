$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Svc = Join-Path $Root "pc-service\windows-service"
$Py = Join-Path $Svc ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { throw "Run .\pc-service\install-windows.ps1 first." }
if (-not (Get-Command adb -ErrorAction SilentlyContinue)) { throw "Android Platform Tools (adb) are required." }
$devices = (& adb devices) -join [Environment]::NewLine
if ($devices -notmatch "\tdevice") { throw "Connect and authorize the phone; adb devices must show device." }
adb reverse tcp:5577 tcp:5577
& $Py (Join-Path $Svc "windows_service.py")
