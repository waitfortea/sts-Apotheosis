@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem Browse recent Ironclad run-history seeds and launch Apotheosis with a selected one.
rem   play-history-seed.cmd
rem   play-history-seed.cmd --list
rem   play-history-seed.cmd --choice 2 --ascension 15 -- --act1
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" goto use_uv
"%PY%" -X utf8 -m sts_bridge.run_history %*
exit /b %ERRORLEVEL%

:use_uv
uv run --project "%~dp0." python -X utf8 -m sts_bridge.run_history %*
exit /b %ERRORLEVEL%
