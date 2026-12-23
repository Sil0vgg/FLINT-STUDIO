# Installs the latest FLINT Studio release and verifies its checksum.
#   irm https://raw.githubusercontent.com/YOUR-GITHUB-USERNAME/FLINT-STUDIO/main/install.ps1 | iex
$ErrorActionPreference = "Stop"
$repo = "YOUR-GITHUB-USERNAME/FLINT-STUDIO"
$base = "https://github.com/$repo/releases/latest/download"
$tmp  = Join-Path $env:TEMP "FLINTInstaller.exe"

Write-Host "Downloading FLINT..." -ForegroundColor Cyan
Invoke-WebRequest "$base/FLINTInstaller.exe" -OutFile $tmp -UseBasicParsing

try   { $expected = ((Invoke-WebRequest "$base/FLINTInstaller.exe.sha256" -UseBasicParsing).Content.ToString().Trim() -split "\s+")[0] }
catch { $expected = $null }
if ($expected) {
    $actual = (Get-FileHash $tmp -Algorithm SHA256).Hash
    if ($actual -ne $expected) { Remove-Item $tmp -Force; throw "Checksum mismatch! Expected $expected but got $actual. Nothing was installed." }
    Write-Host "Checksum verified." -ForegroundColor Green
} else {
    Write-Warning "No checksum was published for this release; skipping verification."
}

Write-Host "Installing (adds FLINT to PATH and associates .FLINT files)..." -ForegroundColor Cyan
Start-Process $tmp -ArgumentList '/SILENT /TASKS="addtopath,assoc,desktopicon"' -Wait
Write-Host "Done! Open a NEW terminal and type: flint version" -ForegroundColor Green
