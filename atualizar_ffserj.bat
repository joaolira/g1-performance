@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
python "%~dp0g1_guard.py" ffserj
exit /b %ERRORLEVEL%
