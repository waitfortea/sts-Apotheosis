@echo off
setlocal
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  echo Administrator permission is needed. Requesting elevation...
  powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0launcher\fix_integrity.ps1"
set "rc=%errorlevel%"
echo.
if "%rc%"=="0" (
  echo Integrity labels fixed. Reopen launch-gui.cmd and start a run.
) else (
  echo Repair failed with exit code %rc%.
)
pause
exit /b %rc%
