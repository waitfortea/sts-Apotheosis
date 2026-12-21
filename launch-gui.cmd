@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem Apotheosis Fluent Launcher. Use run-launcher-debug.cmd if this window does not open.
if not exist "runtime\python\pythonw.exe" (
    echo [Apotheosis] Bundled Python runtime not found: runtime\python\pythonw.exe
    echo Copy the whole project folder, including the runtime folder.
    pause
    exit /b 1
)
if not exist "launcher_libs\qfluentwidgets\__init__.py" (
    echo [Apotheosis] Fluent Widgets libraries are missing.
    echo Run setup-launcher.cmd once to install them.
    pause
    exit /b 1
)
start "" "runtime\python\pythonw.exe" -X utf8 -m launcher %*
exit /b 0
