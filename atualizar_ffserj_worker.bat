@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
python "%~dp0g1_guard.py" --check || exit /b 2

if not exist "%G1_LOGDIR%" exit /b 1
call :atualizar >> "%G1_LOGDIR%\ffserj.log" 2>&1
exit /b %ERRORLEVEL%
:atualizar
echo Inicio: %date% %time%
set GIT_TERMINAL_PROMPT=0
set GCM_INTERACTIVE=never
set "ETAPA=Validacao do repositorio"
git rev-parse --verify HEAD || goto erro
set "GITDIR="
for /f "delims=" %%G in ('git rev-parse --absolute-git-dir') do set "GITDIR=%%G"
if not defined GITDIR goto erro
for %%F in (rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD sequencer index.lock) do if exist "%GITDIR%\%%F" goto bloqueado
set "BRANCH="
for /f "delims=" %%B in ('git branch --show-current') do set "BRANCH=%%B"
if not "%BRANCH%"=="main" goto bloqueado
set "ETAPA=Validacao de arquivos locais"
powershell -NoProfile -Command "$s=git status --porcelain --untracked-files=all; if($LASTEXITCODE -ne 0){exit 1}; if($s){$s; exit 2}; exit 0"
if errorlevel 2 goto bloqueado
if errorlevel 1 goto erro
set "ETAPA=Sincronizacao inicial"
git fetch origin || goto erro
git merge-base --is-ancestor HEAD origin/main
if errorlevel 2 goto erro
if errorlevel 1 goto bloqueado
git merge --ff-only origin/main || goto erro
set "ETAPA=Coleta FFSERJ"
python coletor_ffserj.py || goto erro
set "ETAPA=Validacao dos arquivos gerados"
powershell -NoProfile -Command "$s=git status --porcelain --untracked-files=all --no-renames; if($LASTEXITCODE -ne 0){exit 1}; foreach($l in $s){if($l -notmatch '^( M|\?\?) dados/(ffserj\.json|historico/ffserj/[0-9TZ]+\.json)$'){Write-Output $l; exit 2}}; exit 0"
if errorlevel 2 goto bloqueado
if errorlevel 1 goto erro
git add -- dados/ffserj.json dados/historico/ffserj/ || goto erro
git diff --cached --quiet
if errorlevel 2 goto erro
if not errorlevel 1 goto sucesso
set "ETAPA=Commit FFSERJ"
git commit -m "Atualizacao automatica FFSERJ" -- dados/ffserj.json dados/historico/ffserj/ || goto erro
set "ETAPA=Sincronizacao final"
git fetch origin || goto erro
git -c rebase.autoStash=false rebase origin/main || goto erro
set "ETAPA=Publicacao"
git push origin main || goto erro
git fetch origin || goto erro
git merge-base --is-ancestor HEAD origin/main || goto erro
:sucesso
echo SUCESSO: %date% %time%
exit /b 0
:bloqueado
echo BLOQUEADO - Estado local inseguro. Etapa: %ETAPA%
git status --short
exit /b 2
:erro
echo ERRO - Etapa: %ETAPA% - %date% %time%
git status
exit /b 1
