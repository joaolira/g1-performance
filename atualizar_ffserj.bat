 @echo off
setlocal
cd /d "%~dp0"

if not exist "%LOCALAPPDATA%\G1Performance" mkdir "%LOCALAPPDATA%\G1Performance"

call :atualizar >> "%LOCALAPPDATA%\G1Performance\ffserj.log" 2>&1
set "RESULTADO=%ERRORLEVEL%"
exit /b %RESULTADO%

:atualizar
echo ========================================
echo Inicio: %date% %time%
echo ========================================

set GIT_TERMINAL_PROMPT=0
set GCM_INTERACTIVE=never

echo Sincronizando repositorio...
git pull --rebase origin main
if errorlevel 1 goto erro

echo Executando coletor FFSERJ...
python coletor_ffserj.py
if errorlevel 1 goto erro

echo Preparando arquivos...
git add dados/ffserj.json dados/historico/ffserj/
if errorlevel 1 goto erro

git diff --cached --quiet
if not errorlevel 1 goto publicar

git commit -m "Atualizacao automatica FFSERJ"
if errorlevel 1 goto erro

:publicar
git pull --rebase origin main
if errorlevel 1 goto erro

git push origin main
if errorlevel 1 goto erro

echo SUCESSO: %date% %time%
exit /b 0

:erro
echo ERRO NA ATUALIZACAO: %date% %time%
exit /b 1