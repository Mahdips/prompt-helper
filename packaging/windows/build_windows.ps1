# Build standalone Windows release for Prompt Helper (x64)
# Run in Windows PowerShell with Python 3.10+ installed.

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Resolve-Path (Join-Path $ScriptDir "..\..")
$Version = if ($env:APP_VERSION) { $env:APP_VERSION } else { "1.0.0" }

Set-Location $RootDir
Write-Host "==> Building Prompt Helper v$Version for Windows x64"

if (-not (Test-Path ".venv-build")) {
    py -m venv .venv-build
}
& .\.venv-build\Scripts\python.exe -m pip install --upgrade pip
& .\.venv-build\Scripts\pip.exe install -r requirements.txt pyinstaller

Remove-Item -Recurse -Force build\pyinstaller, dist\PromptHelper, dist\release-win -ErrorAction SilentlyContinue

& .\.venv-build\Scripts\pyinstaller.exe `
    --noconfirm `
    --clean `
    --distpath dist `
    --workpath build\pyinstaller `
    prompt_helper.spec

$StageDir = "dist\release-win\PromptHelper"
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null
Copy-Item -Recurse -Force dist\PromptHelper\* $StageDir
Copy-Item README.md, LICENSE -Destination $StageDir

$ZipPath = "dist\PromptHelper-windows-x64.zip"
Remove-Item -Force $ZipPath -ErrorAction SilentlyContinue
Compress-Archive -Path "dist\release-win\PromptHelper" -DestinationPath $ZipPath

# Optional Inno Setup installer compilation if ISCC.exe is installed on PATH
$iscc = Get-Command "iscc.exe" -ErrorAction SilentlyContinue
if ($iscc) {
    Write-Host "==> Building Windows installer with Inno Setup"
    & $iscc.Source "/DMyAppVersion=$Version" "packaging\windows\prompt_helper.iss"
}

Write-Host "==> Windows packaging complete: $ZipPath"
