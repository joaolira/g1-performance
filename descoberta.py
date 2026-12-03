"""Descoberta conservadora; não deduz calendário futuro de jogos realizados."""
import re, ssl, urllib.request
from collections import Counter
from urllib.parse import urlsplit, urlunsplit
from bs4 import BeautifulSoup
HOSTS={'FFSERJ':{'www.futsalrj.com.br','futsalrj.com.br'},'UFSERJ':{'www.ufserj.com.br','ufserj.com.br'}}
def clean(url):
    url=url.strip()
    m=re.fullmatch(r'\[([^\]]+)\]\(([^)]+)\)',url)
    if m and m[1]==m[2]: url=m[2]
    return url.strip()
def check(url,fed):
    url=clean(url)
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname not in HOSTS.get(fed,set()) or u.username or u.password or u.port not in (None,443): raise ValueError(f'URL não autorizada para {fed}: domínio {u.hostname or "ausente"}; protocolo {u.scheme or "ausente"}')
    return url
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def fetch(url,fed):
    url=check(url,fed)
    try:
        import truststore
        ctx=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError: ctx=ssl.create_default_context()
    op=urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=ctx),urllib.request.ProxyHandler({}))
    with op.open(urllib.request.Request(url,headers={'User-Agent':'G1Performance/2.7 (consulta estatistica publica)'}),timeout=15) as r:
        raw=r.read(5_000_001)
        if len(raw)>5_000_000: raise ValueError('Página excede limite de tamanho')
        return raw

def parse(fed,ranking,status):
    a,b=[BeautifulSoup(x,'html.parser') for x in (ranking,status)]
    title=(a.title or b.title); title=title.get_text(' ',strip=True) if title else ''
    d={}; notes=[]; teams=[]; groups=[]; phase='Classificatória'; end='TBD'
    if fed=='FFSERJ':
        m=re.search(r'(CARIOCA|ESTADUAL)\s+(20\d{2})\s*:\s*(SÉRIE\s+[^-]+)\s*-\s*(SUB-\d+)',title,re.I)
        if m: d.update(campeonato='Campeonato '+m[1].title()+' — '+m[3].strip().title(),temporada=int(m[2]),categoria=m[4].title()+' Masculino')
        groups=a.select('.ranking-cards-container'); teams=[x.select_one('.tc-name span').get_text(' ',strip=True) for x in a.select('.team-card') if x.select_one('.tc-name span')]
        cols=b.select('.playoff-coluna'); games=b.select('.playoff-coluna .jogo')
        if games:d['confrontos_esperados']=len(games)
        for col in cols:
            if col.select('.jogo-encerrado') and len(col.select('.jogo-encerrado'))==len(col.select('.jogo')):continue
            h=col.select_one('.fase-header')
            if h:phase=h.get_text(' ',strip=True).replace('🏆','').strip();break
        if b.select_one('.campeao-box'):
            phase='Final'; dates=re.findall(r'\b\d{2}/\d{2}/20\d{2}\b',cols[-1].get_text(' ',strip=True)) if cols else []
            if dates:end=dates[-1]
        # A fase eliminatória efetivamente iniciada confirma o fechamento da classificação.
        # Não inferir jogos futuros a partir da coluna J antes desse marco.
        counts=[]
        for card in a.select('.team-card'):
            vals={x.select_one('.tc-stat-label').get_text(strip=True):x.select_one('.tc-stat-val').get_text(strip=True) for x in card.select('.tc-stat-item') if x.select_one('.tc-stat-label') and x.select_one('.tc-stat-val')}
            counts.append(vals.get('J',''))
        if cols and cols[0].select('.jogo') and len(cols[0].select('.jogo-encerrado'))==len(cols[0].select('.jogo')) and counts and all(x.isdigit() for x in counts) and len(set(counts))==1 and int(counts[0])>0:
            d['jogos_classificacao_esperados']=int(counts[0])
            notes.append('Jogos classificatórios confirmados retrospectivamente: primeira fase eliminatória encerrada e total J uniforme.')
        else: notes.append('Jogos previstos pendentes: calendário classificatório completo não identificado nos links.')
    elif fed=='UFSERJ':
        title=b.title.get_text(' ',strip=True) if b.title else title
        m=re.search(r'([^–]+?)\s*-\s*(Masculino|Feminino)\s*-\s*(.*?)\s*\([^)]*Ano\s+(20\d{2})',title,re.I)
        if m:d.update(categoria=m[1]+' '+m[2],campeonato=m[3],temporada=int(m[4]))
        groups=[t for t in b.select('table') if t.select_one('thead .classificacao-equipe') and t.select_one('tbody td.team')]
        teams=[x.get_text(' ',strip=True) for t in groups for x in t.select('tbody td.team')]
        phases=b.select('.classificacao-fase .classificacao-fase-nmfase')
        if phases:phase=phases[-1].get_text(' ',strip=True)
        games=b.select('.classificacao-fase-chave')
        if games:notes.append(f'Confrontos eliminatórios publicados: {len(games)}; total futuro não confirmado.')
        counts=Counter()
        for match in b.select('.rodadas .partida-placar-equipes'):
            names=[x.get_text(' ',strip=True) for x in match.select('.partida-placar-equipes-nome')]
            if len(names)==2 and all(n in teams for n in names):counts.update(names)
        if counts and set(counts)==set(teams) and len(set(counts.values()))==1:
            d['jogos_classificacao_publicados_por_equipe']=next(iter(counts.values()))
            notes.append('Jogos classificatórios publicados por equipe: '+str(next(iter(counts.values())))+' (inclui jogos sem placar; total futuro não garantido).')
        notes.append('Encerramento e jogos previstos não confirmados automaticamente nesta versão.')
    else:raise ValueError('Toca e Sai: descoberta ainda não implementada')
    teams=list(dict.fromkeys(t for t in teams if t))
    if not teams:raise ValueError('Não foi possível reconhecer equipes nas páginas; confira os links.')
    d.update(equipes_esperadas=len(teams),grupos_esperados=len(groups),fase_detectada=phase,encerramento_detectado=end)
    notes.append('Confira os totais observados antes de salvar. A equipe selecionada será usada na coleta de homologação.')
    return {'campos':d,'equipes':teams,'avisos':notes}
def discover(fed,ranking,status):
    ranking=clean(ranking);status=clean(status)
    host=urlsplit(ranking).hostname
    detected=next((name for name,hosts in HOSTS.items() if host in hosts),None)
    if detected and fed!=detected:
        raise ValueError(f'Organizadora selecionada: {fed}. O link pertence a {detected}. Selecione {detected} e tente novamente.')
    ranking=check(ranking,fed);status=check(status,fed)
    if fed=='UFSERJ':
        r=urlsplit(ranking); v=urlsplit(status)
        m=re.fullmatch(r'(.+/categoria/[^/]+/\d+)/estatisticas/defesa/?',r.path)
        if m:
            category=m[1]; root=category.split('/categoria/',1)[0]
            if v.path.rstrip('/') not in (root,category):
                raise ValueError('Os links não correspondem à mesma categoria do campeonato.')
            status=urlunsplit((r.scheme,r.netloc,category,'',''))
    result=parse(fed,fetch(ranking,fed),fetch(status,fed))
    result['campos'].update(fonte=ranking,fonte_status=status)
    return result
