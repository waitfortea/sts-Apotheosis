@echo off
chcp 65001 >nul
setlocal
rem play [options]: start a run of the real game (README.md "Playing"; play --help lists the options).
rem This folder carries its own Python runtime; no host Python, uv or virtualenv is used.
rem (-X utf8: the run's table and logs are UTF-8; one Python process, so Ctrl+C closes the game cleanly.)
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PY=%~dp0runtime\python\python.exe"
if not exist "%PY%" goto no_runtime
"%PY%" -I -X utf8 -m sts_bridge.play %*
exit /b %ERRORLEVEL%

:no_runtime
echo [Apotheosis] Bundled Python runtime not found: %PY%
echo Copy the whole project folder, including the runtime folder.
exit /b 1
