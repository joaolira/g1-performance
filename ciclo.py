import re
from datetime import datetime
from bs4 import BeautifulSoup

def txt(node):
    return node.get_text(' ',strip=True) if node else ''

def date(s):
    return datetime.strptime(s,'%d/%m/%Y').date().isoformat()

def parse_status(html,c):
    s=BeautifulSoup(html,'html.parser')
    out=dict(status_campeonato='indeterminado',fase_atual=None,encerrado_em=None,campeao=None,vice_campeao=None,finais=[])
    if c['federacao']=='FFSERJ':
        phases=s.select('.playoff-container .playoff-coluna')
        games=[g for p in phases for g in p.select('.jogo')]
        if len(games)!=c['confrontos_esperados']: return out
        finals=[p for p in phases if txt(p.select_one('.fase-header')).replace('🏆','').strip().upper()=='FINAL']
        if len(finals)!=1 or len(finals[0].select('.jogo'))!=1:return out
        g=finals[0].select_one('.jogo'); closed=[x for x in games if 'jogo-encerrado' in x.get('class',[])]
        out.update(confrontos_playoffs=len(games),confrontos_encerrados=len(closed))
        for p in phases:
            if any('jogo-encerrado' not in x.get('class',[]) for x in p.select('.jogo')):
                out.update(status_campeonato='em_andamento' if closed else 'indeterminado',fase_atual=txt(p.select_one('.fase-header')).replace('🏆','').strip()); return out
        champion=txt(g.select_one('.campeao-box strong'))
        loser=g.select_one('.perdedor'); vice=' '.join(loser.find_all(string=True,recursive=False)).strip() if loser else ''
        dates=[date(txt(x)) for x in g.select('.datas .link-partida')]
        if champion and vice and dates:
            out.update(status_campeonato='encerrado',fase_atual='Final',campeao=champion,vice_campeao=vice,encerrado_em=max(dates))
        return out
    phases=s.select('.classificacao-fase')
    if not phases:return out
    out['fase_atual']=txt(phases[-1].select_one('.classificacao-fase-nmfase'))
    finals=[p for p in phases if re.match(r'^Final\b',txt(p.select_one('.classificacao-fase-nmfase')),re.I)]
    if not finals:
        out['status_campeonato']='em_andamento';return out
    expected=c.get('finais_esperadas',[])
    if not expected:return out
    groups=[g for p in finals for g in p.select('.classificacao-fase-chave')]
    names=[txt(g.select_one('.classificacao-fase-nmgrupo')) for g in groups]
    if sorted(names)!=sorted(expected):return out
    for g,name in zip(groups,names):
        teams=g.select('.classificacao-fase-equipe'); scores=[txt(t.select_one('.classificacao-fase-equipe-resultado-unico')) for t in teams]
        clubs=[txt(t.select_one('.partida-placar-equipes-equipe')) for t in teams]
        if len(teams)!=2 or not all(re.fullmatch(r'\d+',v) for v in scores) or not all(clubs):
            out['status_campeonato']='em_andamento';return out
        a,b=map(int,scores)
        if a==b:return out
        day=date(txt(g.select_one('.partida-item-data')))
        w=0 if a>b else 1
        out['finais'].append(dict(serie=name,campeao=clubs[w],vice_campeao=clubs[1-w],data=day,placar=scores))
    out.update(status_campeonato='encerrado',encerrado_em=max(f['data'] for f in out['finais']))
    return out
