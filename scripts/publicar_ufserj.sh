#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
git config user.name 'G1 Collector'
git config user.email 'actions@users.noreply.github.com'
python - <<'PYCODE'
import subprocess,re
raw=subprocess.check_output(['git','status','--porcelain=v1','-z','--untracked-files=all','--no-renames']).decode()
for entry in raw.split('\0'):
    if entry and not re.fullmatch(r'( M|\?\?) dados/(ufserj\.json|historico/ufserj/[0-9TZ]+\.json)',entry):
        raise SystemExit('Alteracao inesperada: '+entry)
PYCODE
git add -- dados/ufserj.json dados/historico/ufserj/
if git diff --cached --quiet; then exit 0; fi
git commit -m 'Atualiza estatisticas UFSERJ'
git fetch origin main
git -c rebase.autoStash=false rebase origin/main
git push origin HEAD:main
git fetch origin main
git merge-base --is-ancestor HEAD origin/main
