$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Svc = Join-Path $Here "windows-service"
$Venv = Join-Path $Svc ".venv"
$Python = Join-Path $Venv "Scripts\python.exe"

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Install Python 3.11+ and enable the Python launcher."
}

# Recreate the environment so a previous partial installation cannot be reused.
if (Test-Path $Venv) { Remove-Item -Recurse -Force $Venv }
py -3 -m venv $Venv
if ($LASTEXITCODE -ne 0) { throw "Could not create the Python virtual environment." }

& $Python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Could not upgrade pip." }

& $Python -m pip install -r (Join-Path $Svc "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. The Windows service was NOT installed." }

Write-Host "Dependencies installed successfully. From the repository root, run .\start-windows.ps1"
