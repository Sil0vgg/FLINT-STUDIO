@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================================
echo   FLINT build  (Studio + CLI + installer)
echo ============================================================

where python >nul 2>nul
if errorlevel 1 goto :nopython
python -c "import tkinter" >nul 2>nul
if errorlevel 1 goto :notk

echo.
echo [1/5] Installing build tools...
python -m pip install --quiet --upgrade pyinstaller pillow || goto :err
python tools\make_assets.py || goto :err
python tools\make_sounds.py || goto :err

echo.
echo [2/5] Running tests (includes live Windows API tests)...
if defined FLINT_SKIP_TESTS goto :build
python -m unittest discover -s tests
if errorlevel 1 goto :testsfailed
goto :build
:testsfailed
echo.
echo *** SOME TESTS FAILED - see the output above. The build continues so you can try the app. ***
echo *** Please send me that output so I can fix it. ***
echo.

:build
echo.
echo [3/5] Building flint.exe (command line)...
python -m PyInstaller --noconfirm --clean --onefile --name flint --icon flint\assets\flint.ico --paths . run_flint.py || goto :err

echo.
echo [4/5] Building FLINTStudio.exe (IDE)...
python -m PyInstaller --noconfirm --onedir --windowed --name FLINTStudio --icon flint\assets\flint.ico --paths . --add-data "flint\assets;flint\assets" --add-data "docs\guide;docs\guide" --add-data "docs\*.md;docs" run_studio.py || goto :err

if exist release rmdir /s /q release
mkdir release
xcopy /E /I /Q /Y dist\FLINTStudio release\FLINTStudio >nul
copy /Y dist\flint.exe release\FLINTStudio\ >nul

echo.
echo [5/5] Building the installer...
set "ISCC="
call :findiscc
if defined ISCC goto :haveiscc
echo Inno Setup not found. Trying to install it with winget...
winget install -e --id JRSoftware.InnoSetup --silent --accept-package-agreements --accept-source-agreements
call :findiscc
if defined ISCC goto :haveiscc
echo.
echo Could not find Inno Setup. Install it from https://jrsoftware.org/isdl.php and run this file again.
echo FLINT Studio itself was built: release\FLINTStudio\FLINTStudio.exe
goto :done

:haveiscc
"%ISCC%" installer\flint.iss || goto :err
echo.
echo SUCCESS
echo   Installer : release\FLINTInstaller.exe
echo   Portable  : release\FLINTStudio\FLINTStudio.exe
goto :done

:findiscc
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set "ISCC=%%~P"
exit /b 0

:nopython
echo Python 3.10 or newer is required. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
exit /b 1
:notk
echo This Python has no tkinter. Re-run the Python installer, choose Modify, and enable "tcl/tk and IDLE".
exit /b 1
:err
echo.
echo BUILD FAILED - see the messages above.
exit /b 1
:done
endlocal
