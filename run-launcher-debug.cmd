@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo Starting Apotheosis launcher in debug mode; this console shows Python errors.
runtime\python\python.exe -X utf8 -m launcher %*
set "RC=%ERRORLEVEL%"
echo Launcher exited with code %RC%.
pause
exit /b %RC%
