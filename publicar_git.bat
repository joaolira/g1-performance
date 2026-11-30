@echo off
if not "%1"=="MAX" (
    start "" /max "%~f0" MAX
    exit /b
)
@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
echo ========================================
echo G1 PERFORMANCE - PUBLICACAO GIT
echo ========================================
git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 goto erro
for /f "delims=" %%B in ('git branch --show-current') do set "BRANCH=%%B"
if /i not "%BRANCH%"=="main" goto erro
git status --short
if errorlevel 1 goto erro
echo.
echo ATENCAO: todos os arquivos nao ignorados, inclusive exclusoes,
echo serao incluidos. O repositorio e publico.
echo Confira se nao ha senhas, tokens ou arquivos pessoais.
choice /c SN /n /m "Preparar todas as alteracoes? [S/N] "
if errorlevel 2 goto cancelar
git add -A
if errorlevel 1 goto erro
git diff --cached --stat
git diff --cached --name-status
if errorlevel 1 goto erro
git diff --cached --quiet
if errorlevel 2 goto erro
if not errorlevel 1 goto sincronizar
choice /c SN /n /m "Confirmar commit dos arquivos acima? [S/N] "
if errorlevel 2 goto cancelar
set "MSG="
set /p "MSG=Descricao da atualizacao: "
if not defined MSG set "MSG=Atualizacao geral G1 Performance"
setlocal EnableDelayedExpansion
git commit -m "!MSG!"
if errorlevel 1 goto erro
endlocal
:sincronizar
git pull --rebase origin main
if errorlevel 1 goto erro
git push origin main
if errorlevel 1 goto erro
echo.
echo SUCESSO - GitHub sincronizado.
pause
exit /b 0
:cancelar
echo Publicacao cancelada. Se houve git add, os arquivos continuam preparados.
pause
exit /b 0
:erro
echo ERRO - Publicacao interrompida. Confira git status.
echo Nenhuma sobrescrita forcada foi realizada.
pause
exit /b 1
