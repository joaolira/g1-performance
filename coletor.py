from ciclo import parse_status
import truststore
truststore.inject_into_ssl()
import json, re, sys, os
from pathlib import Path
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parent
import unicodedata
from fractions import Fraction

def club(name):
    n=unicodedata.normalize('NFKD',name.casefold())
    n=''.join(c for c in n if not unicodedata.combining(c))
    if 'boqueirao' in n: return 'Boqueirão'
    if re.search(r'(?<![a-z0-9])2\s*k(?![a-z0-9])',n): return '2K Sports'
    return None

def score(r, config):
    return r['gols_sofridos'] if config.get('criterio')=='gc' else Fraction(r['gols_sofridos'],r['jogos'])

def tracked(rows, config):
    best=min(score(r,config) for r in rows)
    chosen=config.get('equipe_acompanhada','').strip()
    if chosen:
        matches=[r for r in rows if r['equipe'].strip().casefold()==chosen.casefold()]
        return [dict(r,clube=club(r['equipe']) or r['equipe'],melhor_defesa=score(r,config)==best) for r in matches]
    return [dict(r,clube=club(r['equipe']),melhor_defesa=score(r,config)==best) for r in rows if club(r['equipe'])]

def parse_ffserj(html, config):
    soup=BeautifulSoup(html,'html.parser')
    groups=soup.select('.ranking-group-container')
    if len(groups)!=config['grupos_esperados']: raise ValueError('Quantidade de chaves inesperada')
    rows=[]
    for group in groups:
        title=group.find_previous('h3',class_='division-title')
        if not title or not re.fullmatch(r'CHAVE [A-Z]',title.get_text(strip=True),re.I): raise ValueError('Chave classificatória não identificada')
        for card in group.select('.team-card'):
            name=card.select_one('.tc-name span').get_text(strip=True)
            stats={x.select_one('.tc-stat-label').get_text(strip=True):x.select_one('.tc-stat-val').get_text(strip=True) for x in card.select('.tc-stat-item')}
            j,gc=int(stats['J']),int(stats['GC'])
            if j<=0 or gc<0 or not name: raise ValueError('Registro inválido: '+name)
            rows.append(dict(equipe=name,jogos=j,gols_sofridos=gc,media=round(gc/j,4),grupo=title.get_text(strip=True)))
    if len(rows)!=config['equipes_esperadas'] or len({r['equipe'] for r in rows})!=len(rows): raise ValueError('Ranking incompleto ou duplicado')
    rows.sort(key=lambda r:(r['gols_sofridos'],r['equipe']))
    for i,r in enumerate(rows): r['posicao']=next(k+1 for k,x in enumerate(rows) if x['gols_sofridos']==r['gols_sofridos'])
    return dict(config,total_equipes=len(rows),equipes=tracked(rows,config),ranking=rows)

def parse(html, config):
    if config['federacao']=='FFSERJ': return parse_ffserj(html,config)
    soup=BeautifulSoup(html,'html.parser')
    for table in soup.find_all('table'):
        if 'Melhor Defesa' not in table.get_text(' ',strip=True): continue
        rows=[]
        for tr in table.select('tr'):
            cells=tr.find_all('td')
            if len(cells)!=2: continue
            name=cells[0].get_text(' ',strip=True)
            m=re.search(r'([\d.,]+)\s*\(\s*(\d+)\s*/\s*(\d+)\s*\)',cells[1].get_text(' ',strip=True))
            if not m: raise ValueError('Linha inválida: '+name)
            gc,j=map(int,m.groups()[1:]); avg=float(m[1].replace(',','.'))
            if j<=0 or abs(gc/j-avg)>0.00011: raise ValueError('Média inconsistente: '+name)
            rows.append(dict(equipe=name,jogos=j,gols_sofridos=gc,media=round(gc/j,4),posicao=len(rows)+1))
        if len(rows)<2 or len({r['equipe'] for r in rows})!=len(rows) or any(a['media']>b['media'] for a,b in zip(rows,rows[1:])): raise ValueError('Ranking inválido')
        return dict(config,total_equipes=len(rows),equipes=tracked(rows,config),ranking=rows)
    raise ValueError('Tabela de defesa não encontrada')
def diagnostico_ufserj(html, ranking):
    soup=BeautifulSoup(html,'html.parser')
    groups=[t for t in soup.select('table') if t.select_one('thead .classificacao-equipe') and t.select_one('tbody td.team')]
    def norm(n): return ' '.join(n.lstrip().lstrip('*').split()).casefold()
    inscritos={norm(x.get_text(' ',strip=True)):x.get_text(' ',strip=True) for t in groups for x in t.select('tbody td.team')}
    classificados={norm(r['equipe']):r['equipe'] for r in ranking}
    if not inscritos: return None
    return dict(equipes_classificacao=len(inscritos),equipes_ranking=len(classificados),ausentes_no_ranking=[inscritos[k] for k in sorted(inscritos.keys()-classificados.keys())],somente_no_ranking=[classificados[k] for k in sorted(classificados.keys()-inscritos.keys())])

def save(path,obj):
    temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(temp,path)
def deve_coletar(config, anterior, agora, forcar=False):
    if forcar or not anterior or any(anterior.get(k)!=v for k,v in config.items()): return True
    if not anterior.get('ranking') or any(anterior.get(k)!='ok' for k in ('status','status_consulta_campeonato')): return True
    if anterior.get('status_campeonato')!='encerrado' or anterior.get('status_indicadores')!='consolidado': return True
    try:
        fim=datetime.fromisoformat(anterior['encerrado_em']).date()
        idade=(agora.date()-fim).days
        ultima=min(datetime.fromisoformat(anterior[k]) for k in ('consultado_em','ultima_verificacao_status'))
        horas=(agora-ultima).total_seconds()/3600
        if idade<0 or horas<0: return True
        return idade<=7 and horas>=24
    except (ValueError, TypeError, KeyError): return True

def main():
    configs=json.loads((ROOT/('competicoes.rascunho.json' if '--rascunho' in sys.argv and (ROOT/'competicoes.rascunho.json').exists() else 'competicoes.json')).read_text(encoding='utf-8'))
    from manutencao import validate, KEYS
    validate(configs)
    federacao='FFSERJ' if '--ffserj' in sys.argv else 'UFSERJ'
    configs=[c for c in configs if c['federacao']==federacao]
    test='--teste' in sys.argv
    if test:
        print(json.dumps(parse((ROOT/'amostra.html').read_text(encoding='utf-8'),next(c for c in configs if c['federacao']=='UFSERJ')),ensure_ascii=False,indent=2)); return
    folder=ROOT/'dados'; folder.mkdir(exist_ok=True)
    path=folder/(federacao.lower()+'.json')
    fallback=path if path.exists() else folder/'atual.json'
    previous=json.loads(fallback.read_text(encoding='utf-8')) if fallback.exists() else []
    if isinstance(previous,dict): previous=[previous]
    previous={d['fonte']:d for d in previous}
    results=[]; fresh=[]; tentadas=0
    for config in configs:
        agora=datetime.now(timezone.utc)
        anterior=previous.get(config['fonte'])
        if config.get('ativo') is False or (federacao=='FFSERJ' and any(k not in config for k in KEYS)):
            print('PENDENTE OU INATIVO:',config['campeonato'])
            if anterior: results.append(anterior)
            continue
        if not deve_coletar(config, anterior, agora, '--forcar' in sys.argv):
            results.append(anterior)
            print('PULADO:',config['campeonato'],'encerrado; dados preservados')
            continue
        tentadas+=1
        now=agora.isoformat()
        try:
            response=requests.get(config['fonte'],timeout=(10,40),headers={'User-Agent':'G1Performance/2.0 (consulta estatistica publica)'})
            response.raise_for_status()
            d=parse(response.text,config); d.update(consultado_em=now,modo='online',status='ok'); fresh.append(d)
            print(config['campeonato'],len(d['ranking']),[r['equipe'] for r in d['equipes']])
        except Exception as e:
            d=dict(previous.get(config['fonte'],config)); d.update(status='desatualizado' if d.get('ranking') else 'indisponivel',tentativa_em=now)
            if d.get('ranking'): d['equipes']=tracked(d['ranking'],config)
            print('AVISO:',config['campeonato'],str(e),file=sys.stderr)
        d.update(config)
        try:
            response=requests.get(config['fonte_status'],timeout=(10,40),headers={'User-Agent':'G1Performance/2.0 (consulta estatistica publica)'})
            response.raise_for_status()
            lifecycle=parse_status(response.text,config)
            d.update(lifecycle,ultima_verificacao_status=now,status_consulta_campeonato='ok')
            if federacao=='UFSERJ' and d.get('status')=='ok':
                d.pop('diagnostico_ranking',None)
                diag=diagnostico_ufserj(response.text,d['ranking'])
                if diag:
                    d['diagnostico_ranking']=diag
                    if diag['ausentes_no_ranking'] or diag['somente_no_ranking']:
                        print('DIAGNOSTICO:',config['campeonato'],json.dumps(diag,ensure_ascii=False))

        except Exception as e:
            d.update(status_campeonato='indeterminado',fase_atual=None,encerrado_em=None,campeao=None,vice_campeao=None,finais=[],status_consulta_campeonato='indisponivel',tentativa_status_em=now)
            print('AVISO STATUS:',config['campeonato'],str(e),file=sys.stderr)
        d['status_indicadores']='indeterminado'
        if d.get('status')=='ok':
            if config['federacao']=='FFSERJ':
                if d.get('ranking') and all(r['jogos']==config['jogos_classificacao_esperados'] for r in d['ranking']): d['status_indicadores']='consolidado'
                else: d['status_indicadores']='provisorio'
            elif d['status_campeonato']=='encerrado': d['status_indicadores']='consolidado'
            elif d['status_campeonato']=='em_andamento': d['status_indicadores']='provisorio'
        print('STATUS:',config['campeonato'],d['status_campeonato'],d['status_indicadores'])
        results.append(d)
    if not tentadas:
        print("Nenhuma coleta necessaria; dados preservados")
        return
    if not fresh: raise RuntimeError('Todas as consultas falharam; dados preservados')
    # Preserva competições removidas do cadastro nesta homologação.
    results.extend(d for key,d in previous.items() if key not in {r['fonte'] for r in results})
    save(path,results)
    hist=folder/'historico'/federacao.lower(); hist.mkdir(parents=True,exist_ok=True)
    save(hist/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json'),fresh)
if __name__=='__main__':
    try: main()
    except Exception as e: print('Falha:',e,file=sys.stderr); sys.exit(1)
