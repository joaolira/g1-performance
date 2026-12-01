@echo off
setlocal DisableDelayedExpansion
if /i not "%~1"=="MAX" (
    start "G1 Performance" /max "%~f0" MAX
    exit /b
)
cd /d "%~dp0" || exit /b 1
python "%~dp0g1_guard.py" publicador
exit /b %ERRORLEVEL%
