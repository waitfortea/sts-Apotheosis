@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem Browse recent Ironclad run-history seeds and launch Apotheosis with a selected one.
rem   play-history-seed.cmd
rem   play-history-seed.cmd --list
rem   play-history-seed.cmd --choice 2 --ascension 15 -- --act1
rem Uses the Python runtime carried in this folder, not a host Python or the old virtualenv.
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PY=%~dp0runtime\python\python.exe"
if not exist "%PY%" goto no_runtime
"%PY%" -I -X utf8 -m sts_bridge.run_history %*
exit /b %ERRORLEVEL%

:no_runtime
echo [Apotheosis] Bundled Python runtime not found: %PY%
echo Copy the whole project folder, including the runtime folder.
exit /b 1
