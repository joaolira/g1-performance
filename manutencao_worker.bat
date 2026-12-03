@echo off
cd /d "%~dp0" || exit /b 1
python g1_guard.py --check || exit /b 2
python manutencao.py
exit /b %ERRORLEVEL%
