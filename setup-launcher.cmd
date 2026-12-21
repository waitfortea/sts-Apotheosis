@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo Installing PyQt6-Fluent-Widgets into launcher_libs ...
runtime\python\python.exe -m pip install --disable-pip-version-check --no-warn-script-location --upgrade --target "%~dp0launcher_libs" -r "%~dp0launcher-requirements.txt"
if errorlevel 1 (
    echo.
    echo Installation failed. Check the network / pip index and run this file again.
    pause
    exit /b 1
)
echo.
echo Done. Run launch-gui.cmd to open the launcher.
pause
exit /b 0
