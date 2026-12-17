@echo off
chcp 65001 >nul
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

rem Usage:
rem   play-ascension.cmd 15
rem   play-ascension.cmd
rem Any arguments after the ascension are passed through to play.cmd.

set "INTERACTIVE="
set "ASC=%~1"
if not defined ASC (
    set "INTERACTIVE=1"
    set "ASC=20"
    set /p "ASC=请输入进阶等级（0-20，直接按回车默认 20）："
)
if not defined ASC set "ASC=20"

set "VALID="
for %%A in (0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20) do if "%ASC%"=="%%A" set "VALID=1"
if not defined VALID goto invalid

rem Remove the ascension argument and rebuild the remaining options with quotes.
set "EXTRA="
:next_arg
shift
if "%~1"=="" goto run
set "EXTRA=!EXTRA! "%~1""
goto next_arg

:run
echo Apotheosis 正在以进阶 %ASC% 启动（默认简体中文）...
call "%~dp0play.cmd" --ascension %ASC% !EXTRA!
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo.
    echo Apotheosis 已退出，错误码：%RC%
    if defined INTERACTIVE pause
)
exit /b %RC%

:invalid
echo.
echo 无效的进阶等级："%ASC%"
echo 请输入 0 到 20 的整数，例如：play-ascension.cmd 15
if defined INTERACTIVE pause
exit /b 2
