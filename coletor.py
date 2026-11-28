import truststore
truststore.inject_into_ssl()
import json, re, sys, os
from pathlib import Path
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parent
URL='https://www.ufserj.com.br/futsal/campeonato-carioca-de-futsal-de-base/1-edicao-ano-2026/5641/categoria/sub-11-masculino/21056/estatisticas/defesa'
def parse(html):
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
        team=next(r for r in rows if r['equipe'].casefold()=='boqueirão do passeio')
        return dict(federacao='UFSERJ',campeonato='Campeonato Carioca de Futsal de Base',temporada=2026,categoria='Sub-11 Masculino',fonte=URL,total_equipes=len(rows),boqueirao={**team,'melhor_defesa':team['media']==rows[0]['media']},ranking=rows)
    raise ValueError('Tabela de defesa não encontrada')
def save(path,obj):
    temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(temp,path)
def main():
    test='--teste' in sys.argv
    if test: html=(ROOT/'amostra.html').read_text(encoding='utf-8')
    else:
        response=requests.get(URL,timeout=(10,40),headers={'User-Agent':'G1Performance/1.0 (consulta estatistica publica)' }); response.raise_for_status(); html=response.text
    data=parse(html); data['consultado_em']=datetime.now(timezone.utc).isoformat(); data['modo']='amostra' if test else 'online'
    if test: print(json.dumps(data,ensure_ascii=False,indent=2)); return
    folder=ROOT/'dados'; folder.mkdir(exist_ok=True)
    save(folder/'atual.json',data)
    hist=folder/'historico'; hist.mkdir(exist_ok=True); save(hist/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json'),data)
    print('Coleta concluída:',data['boqueirao'])
if __name__=='__main__':
    try: main()
    except Exception as e: print('Falha na coleta; dados anteriores preservados:',e,file=sys.stderr); sys.exit(1)
