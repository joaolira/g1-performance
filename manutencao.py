"""Servidor local de homologação, sem dependências externas."""
import hashlib, json, secrets, os, tempfile, webbrowser, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
BASE=ROOT/'competicoes.json'; DRAFT=ROOT/'competicoes.rascunho.json'
HOST='127.0.0.1:8765'; ORIGIN='http://'+HOST; TOKEN=secrets.token_urlsafe(32)
KEYS=('grupos_esperados','equipes_esperadas','confrontos_esperados','jogos_classificacao_esperados')
def current():
    raw=BASE.read_bytes()
    return json.loads(raw),hashlib.sha256(raw).hexdigest()
def validate(rows):
    if not isinstance(rows,list) or not rows or len(rows)>500: raise ValueError('Lista inválida')
    seen=set()
    for c in rows:
        f=c['federacao']; hosts={'FFSERJ':{'www.futsalrj.com.br','futsalrj.com.br'},'UFSERJ':{'www.ufserj.com.br','ufserj.com.br'},'Toca e Sai':None}
        if f not in hosts: raise ValueError('Organizadora inválida')
        for k in ('campeonato','categoria'):
            if not isinstance(c[k],str) or not c[k].strip(): raise ValueError('Campo obrigatório: '+k)
        if type(c['temporada']) is not int or not 1900<=c['temporada']<=2100: raise ValueError('Temporada inválida')
        for k in ('fonte','fonte_status'):
            if k=='fonte_status' and f=='Toca e Sai' and not c.get(k): continue
            u=urlsplit(c[k]); h=u.hostname
            if u.scheme!='https' or not h or u.username or u.password or u.port not in (None,443) or (hosts[f] and h not in hosts[f]): raise ValueError('URL HTTPS inválida para '+f)
        if c['fonte'] in seen: raise ValueError('Link de ranking duplicado')
        seen.add(c['fonte'])
        if f=='FFSERJ' and (c.get('criterio')!='gc' or any(type(c[k]) is not int or not 1<=c[k]<=10000 for k in KEYS if k in c)): raise ValueError('Parâmetros FFSERJ inválidos')
        if f=='UFSERJ' and c.get('criterio')!='media': raise ValueError('Critério UFSERJ inválido')
        if f=='Toca e Sai' and c.get('ativo') is not False: raise ValueError('Toca e Sai ainda não possui coletor')
def save(rows):
    validate(rows)
    old=BASE.read_bytes()
    backup=Path(os.environ['G1_LOGDIR']).parent/'backups'
    backup.mkdir(parents=True,exist_ok=True)
    name=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'-'+secrets.token_hex(4)+'.json'
    with (backup/name).open('xb') as out:
        out.write(old);out.flush();os.fsync(out.fileno())
    fd,p=tempfile.mkstemp(dir=ROOT,prefix='.g1-',suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as out: json.dump(rows,out,ensure_ascii=False,indent=2);out.write('\n');out.flush();os.fsync(out.fileno())
        os.replace(p,BASE)
    finally:
        if os.path.exists(p): os.unlink(p)
class Handler(BaseHTTPRequestHandler):
    def send(self,status,body,mime='application/json'):
        if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if self.headers.get('Host')!=HOST: return self.send(403,{'error':'Host inválido'})
        path=urlsplit(self.path).path
        if path=='/api/config':
            rows,rev=current();return self.send(200,{'config':rows,'rev':rev,'token':TOKEN})
        files={'/':'index.html','/index.html':'index.html','/manutencao':'manutencao.html','/dados/ffserj.json':'dados/ffserj.json','/dados/ufserj.json':'dados/ufserj.json'}
        if path not in files:return self.send(404,{'error':'Não encontrado'})
        p=ROOT/files[path];return self.send(200,p.read_bytes(),'text/html' if p.suffix=='.html' else 'application/json')
    def do_POST(self):
        if self.path not in ('/api/config','/api/descoberta') or self.headers.get('Host')!=HOST or self.headers.get('Origin')!=ORIGIN or not secrets.compare_digest(self.headers.get('X-G1-Token',''),TOKEN):return self.send(403,{'error':'Solicitação não autorizada'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=1000000:raise ValueError('Tamanho inválido')
            j=json.loads(self.rfile.read(n))
            if self.path=='/api/descoberta':
                from descoberta import discover
                return self.send(200,discover(j['federacao'],j['fonte'],j['fonte_status']))
            rows,rev=current()
            if j['rev']!=rev:return self.send(409,{'error':'Configuração alterada. Recarregue a página.'})
            validate(j['config']);save(j['config']);self.send(200,{'ok':True})
        except (ValueError,KeyError,TypeError,AttributeError) as e:self.send(400,{'error':str(e)})
        except (OSError,ImportError) as e:self.send(502,{'error':'Falha na consulta ou gravação: '+str(e)})
if __name__=='__main__':
    if subprocess.call([sys.executable,str(ROOT/'g1_guard.py'),'--check']) != 0: sys.exit('Inicie pelo BAT protegido.')
    with HTTPServer(('127.0.0.1',8765),Handler) as server:
        print('G1 Manutenção: '+ORIGIN+'/manutencao',flush=True);webbrowser.open(ORIGIN+'/manutencao');server.serve_forever()
