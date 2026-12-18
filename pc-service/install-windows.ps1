$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Svc = Join-Path $Here "windows-service"
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Install Python 3.10+ and enable the Python launcher." }
py -3 -m venv (Join-Path $Svc ".venv")
& (Join-Path $Svc ".venv\Scripts\python.exe") -m pip install --upgrade pip
& (Join-Path $Svc ".venv\Scripts\python.exe") -m pip install -r (Join-Path $Svc "requirements.txt")
Write-Host "Installed. From the repository root, run .\start-windows.ps1"
