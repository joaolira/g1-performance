@echo off
cd /d "%~dp0" || exit /b 1
python g1_guard.py manutencao
exit /b %ERRORLEVEL%
