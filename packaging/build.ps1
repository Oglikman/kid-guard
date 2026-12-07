# Builds dist\KinGate-Setup-test.exe. Needs Python with the "py" launcher and Inno Setup 6.
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$venv = Join-Path $root "build\venv"
if (-not (Test-Path "$venv\Scripts\python.exe")) { py -m venv $venv }
& "$venv\Scripts\python.exe" -m pip install --quiet pyinstaller opencv-python numpy
if ($LASTEXITCODE) { throw "pip failed" }
& "$venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --log-level WARN --distpath "$root\build\dist" --workpath "$root\build\work" "$PSScriptRoot\KinGate.spec"
if ($LASTEXITCODE) { throw "PyInstaller failed" }
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 not found" }
& $iscc /Q "$PSScriptRoot\KinGate.iss"
if ($LASTEXITCODE) { throw "Inno Setup failed" }
Get-Item "$root\dist\KinGate-Setup-test.exe" | Select-Object FullName, Length
