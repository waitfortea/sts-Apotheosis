@echo off
setlocal
rem play [options]: the network plays a whole Ascension 20 run in the real game on a random seed (README.md "Playing";
rem play --help lists the options). Needs "uv run python setup_game.py" first.
rem (-X utf8: the run's table and logs are UTF-8; one Python process, so Ctrl+C closes the game cleanly.)
rem A prepared virtualenv is used directly, so this works on a machine without uv on PATH; uv is the fallback.
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" goto use_uv
"%PY%" -X utf8 -m sts_bridge.play %*
exit /b %ERRORLEVEL%

:use_uv
uv run --project "%~dp0." python -X utf8 -m sts_bridge.play %*
exit /b %ERRORLEVEL%
