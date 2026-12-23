@echo off
REM Installs the latest FLINT Studio release. Run from Command Prompt:  install.cmd
setlocal
set "REPO=Sil0vgg/FLINT-STUDIO"
set "URL=https://github.com/%REPO%/releases/latest/download/FLINTInstaller.exe"
set "OUT=%TEMP%\FLINTInstaller.exe"
echo Downloading FLINT...
curl -L --fail -o "%OUT%" "%URL%" || goto :fail
echo Installing FLINT (adds it to PATH and associates .FLINT files)...
"%OUT%" /SILENT /TASKS="addtopath,assoc,desktopicon" || goto :fail
echo.
echo Done! Open a NEW terminal and type:  flint version
exit /b 0
:fail
echo.
echo Install failed. Download the installer manually from:
echo   https://github.com/%REPO%/releases/latest
exit /b 1
