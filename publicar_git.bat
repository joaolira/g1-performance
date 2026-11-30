@echo off
setlocal DisableDelayedExpansion
if /i not "%~1"=="MAX" (
    start "G1 Performance" /max "%~f0" MAX
    exit /b
)
cd /d "%~dp0" || exit /b 1
set "LOGDIR=%LOCALAPPDATA%\G1Performance\logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%"
if not exist "%LOGDIR%" goto semlog
set "STAMP="
for /f %%T in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss_fff"') do set "STAMP=%%T"
if not defined STAMP goto semlog
set "LOG=%LOGDIR%\publicacao_%STAMP%.log"
>"%LOG%" echo Inicio: %date% %time%
if errorlevel 1 goto semlog
 echo ========================================
 echo G1 PERFORMANCE - PUBLICADOR GIT V2.6.2
 echo ========================================
set "ETAPA=Validacao do repositorio"
git rev-parse --is-inside-work-tree >>"%LOG%" 2>&1 || goto erro
for /f "delims=" %%G in ('git rev-parse --absolute-git-dir') do set "GITDIR=%%G"
if not defined GITDIR goto erro
set "ETAPA=Verificacao de operacoes pendentes"
for %%F in (rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD sequencer index.lock) do if exist "%GITDIR%\%%F" goto pendente
set "BRANCH="
for /f "delims=" %%B in ('git branch --show-current') do set "BRANCH=%%B"
if /i not "%BRANCH%"=="main" goto erro
set "ETAPA=Validacao do commit inicial"
git rev-parse --verify HEAD >>"%LOG%" 2>&1 || goto semcommit
set "ETAPA=Validacao da identidade Git"
git var GIT_AUTHOR_IDENT >nul 2>>"%LOG%" || goto semidentidade
git var GIT_COMMITTER_IDENT >nul 2>>"%LOG%" || goto semidentidade
set "ETAPA=Validacao do remoto origin"
git remote get-url origin >>"%LOG%" 2>&1 || goto semremoto
git remote get-url --push origin >>"%LOG%" 2>&1 || goto semremoto
set "AMBIENTE=OUTRO REMOTO - confira o destino"
for /f "usebackq" %%E in (`powershell -NoProfile -Command "$a=git remote get-url origin; $b=git remote get-url --push origin; $p=@('https://github.com/joaolira/g1-performance.git','https://github.com/joaolira/g1-performance','git@github.com:joaolira/g1-performance.git'); if(($p -contains $a) -and ($p -contains $b)){ 'PRODUCAO' } elseif((Test-Path -LiteralPath $a) -and (Test-Path -LiteralPath $b)){ 'HOMOLOGACAO' } else { 'OUTRO' }"`) do set "AMBIENTE=%%E"
echo Ambiente: %AMBIENTE%
>>"%LOG%" echo Ambiente: %AMBIENTE%
git remote -v
set "ETAPA=Consulta preventiva ao remoto"
git ls-remote --exit-code origin refs/heads/main >>"%LOG%" 2>&1 || goto sembranchremota
set "ETAPA=Inspecao dos arquivos"
git status --short || goto erro
git status --short >>"%LOG%" 2>&1 || goto erro
echo.
echo O repositorio pode ser publico. Confira senhas, tokens e arquivos pessoais.
echo Todos os arquivos nao ignorados, inclusive exclusoes, serao preparados.
choice /c SN /n /m "Preparar alteracoes? [S/N] "
if errorlevel 2 goto cancelar
git add -A >>"%LOG%" 2>&1 || goto erro
git diff --cached --stat || goto erro
git diff --cached --name-status || goto erro
git diff --cached --name-status >>"%LOG%" 2>&1 || goto erro
git diff --cached --quiet
if errorlevel 2 goto erro
if not errorlevel 1 goto seguranca
choice /c SN /n /m "Confirmar commit dos arquivos acima? [S/N] "
if errorlevel 2 goto cancelar
set "MSG="
set /p "MSG=Descricao da atualizacao: "
if not defined MSG set "MSG=Atualizacao geral G1 Performance"
set "ETAPA=Commit"
rem PowerShell passes the message as a single argument, without CMD expansion.
powershell -NoProfile -Command "git commit -m $env:MSG; exit $LASTEXITCODE" >>"%LOG%" 2>&1 || goto erro
:seguranca
set "ETAPA=Referencia de seguranca"
set "BACKUP=backup/publicacao-%STAMP%"
git branch "%BACKUP%" HEAD >>"%LOG%" 2>&1 || goto erro
echo Referencia local: %BACKUP%
>>"%LOG%" echo Referencia local: %BACKUP%
git rev-parse --verify "%BACKUP%" >>"%LOG%" 2>&1 || goto erro
set "ETAPA=Consulta ao remoto"
git fetch origin >>"%LOG%" 2>&1 || goto erro
git rev-parse --verify refs/remotes/origin/main >>"%LOG%" 2>&1 || goto sembranchremota
set "ETAPA=Sincronizacao"
git merge-base --is-ancestor origin/main HEAD
if errorlevel 2 goto erro
if not errorlevel 1 goto publicar
echo O repositorio remoto possui alteracoes adicionais.
echo A sincronizacao pode exigir resolucao manual de conflitos.
choice /c SN /n /m "Autorizar rebase? [S/N] "
if errorlevel 2 goto cancelar
git -c rebase.autoStash=false rebase origin/main >>"%LOG%" 2>&1 || goto erro
:publicar
set "ETAPA=Publicacao"
git push origin main >>"%LOG%" 2>&1 || goto erro
set "ETAPA=Validacao remota"
git fetch origin >>"%LOG%" 2>&1 || goto erro
git merge-base --is-ancestor HEAD origin/main >>"%LOG%" 2>&1 || goto erro
echo SUCESSO - Commit local confirmado no repositorio remoto.
>>"%LOG%" echo SUCESSO: %date% %time%
echo Log: "%LOG%"
pause
exit /b 0
:semcommit
echo Nenhum commit inicial encontrado. Inicialize o repositorio antes de publicar.
goto erro
:semidentidade
echo Identidade Git invalida. Confira git config user.name e git config user.email.
goto erro
:semremoto
echo Remoto origin ausente ou invalido. Confira git remote -v.
goto erro
:sembranchremota
echo Nao foi possivel confirmar main no remoto. Confira acesso e configuracao.
goto erro
:pendente
echo Existe uma operacao Git pendente. Nao sera iniciada outra.
goto erro
:cancelar
echo Publicacao cancelada. Arquivos preparados e commits locais foram preservados.
>>"%LOG%" echo CANCELADO: %date% %time%
echo Log: "%LOG%"
pause
exit /b 0
:erro
echo ERRO - Etapa: %ETAPA%
>>"%LOG%" echo ERRO - Etapa: %ETAPA%
git status >>"%LOG%" 2>&1
git status
echo Consulte o log: "%LOG%"
echo Nao execute novamente se houver rebase pendente.
echo Nenhuma sobrescrita forcada foi realizada pelo script.
pause
exit /b 1
:semlog
echo ERRO - Nao foi possivel inicializar o log.
pause
exit /b 1
