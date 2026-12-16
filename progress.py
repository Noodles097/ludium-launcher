import math, re, unicodedata, json
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree as ET
BUILTIN=['Sin clasificar','Pendiente','Jugando','Sin terminar','Completado','Abandonado','Sin estrenar']
RESERVED=['Amazon Luna','Colección de consolas','Biblioteca','Mis juegos','Instalados','Emulados','Steam familiar','PC Game Pass','Ocultos','Licencia sin confirmar','MI COLECCIÓN','MI PROGRESO','SUSCRIPCIONES','BIBLIOTECAS COMPARTIDAS']
def categories(c):
    return BUILTIN+[r[0] for r in c.execute('SELECT name FROM progress_categories ORDER BY rowid')]
def change(c, action, name, new=''):
    def valid(s):
        s=s.strip()
        if not s or len(s)>60 or any(ord(x)<32 for x in s): raise ValueError('Nombre de categoría no válido.')
        if s.casefold() in {x.casefold() for x in categories(c)+RESERVED}: raise ValueError('Ya existe una categoría con ese nombre.')
        return s
    if action=='add': c.execute('INSERT INTO progress_categories VALUES(?)',(valid(name),))
    elif action in ('rename','delete'):
        if not c.execute('SELECT 1 FROM progress_categories WHERE name=?',(name,)).fetchone(): raise ValueError('Solo puedes modificar categorías personalizadas.')
        target=valid(new) if action=='rename' else 'Sin clasificar'
        c.execute('UPDATE games SET status=? WHERE status=?',(target,name))
        if action=='rename': c.execute('UPDATE progress_categories SET name=? WHERE name=?',(target,name))
        else: c.execute('DELETE FROM progress_categories WHERE name=?',(name,))
    else: raise ValueError('Acción no válida.')
    return categories(c)
def number(v):
    if v in (None,''): return None
    n=float(v)
    if not math.isfinite(n) or not 0<=n<=100000: raise ValueError('Horas no válidas.')
    return n
def norm(s):
    return ''.join(x for x in unicodedata.normalize('NFKC',s or '').casefold() if x.isalnum())

def public_html(url):
    req=Request(url,headers={'User-Agent':'GameVault/0.13.1 (public game metadata)','Accept':'text/html, application/rss+xml, application/xml'})
    with urlopen(req,timeout=12) as response:
        return response.read(4000000).decode('utf-8','replace')

def public_game(page, ident, name):
    match=re.search(r'<script[^>]*id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',page,re.S|re.I)
    if not match: return None
    payload=json.loads(match.group(1))
    rows=payload.get('props',{}).get('pageProps',{}).get('game',{}).get('data',{}).get('game',[])
    for row in rows:
        if str(row.get('game_id'))!=str(ident) or not row.get('game_name'): continue
        def hours(k):
            raw=row.get(k); v=number(float(raw)/3600) if raw not in (None,'') else None; return round(v,2) if v else None
        return dict(id=str(ident),name=row['game_name'],main=hours('comp_main'),extra=hours('comp_plus'),complete=hours('comp_100'),exact=norm(name)==norm(row['game_name']))
    return None

def public_lookup(name):
    # Use indexed public game pages, not internal session endpoints.
    query=urlencode({'q':'site:howlongtobeat.com/game/ '+name,'format':'rss'})
    feed=ET.fromstring(public_html('https://www.bing.com/search?'+query))
    out=[]; seen=set()
    for item in feed.findall('.//item')[:8]:
        link=urlsplit(item.findtext('link') or '')
        match=re.fullmatch(r'/game/(\d{1,12})/?',link.path)
        if link.scheme!='https' or link.hostname not in ('howlongtobeat.com','www.howlongtobeat.com') or not match: continue
        ident=match[1]
        if ident in seen: continue
        seen.add(ident)
        try: row=public_game(public_html('https://howlongtobeat.com/game/'+ident),ident,name)
        except Exception: continue
        if row and row['exact']: out.append(row); break
        if row: out.append(row)
        if len(seen)>=3: break
    return out

def lookup(name):
    out=[]
    try:
        from howlongtobeatpy import HowLongToBeat
        results=HowLongToBeat().search(name,similarity_case_sensitive=False) or []
        for r in results[:15]:
            if not r.game_name or not str(r.game_id).isdigit(): continue
            out.append(dict(id=str(r.game_id),name=r.game_name,main=number(r.main_story) or None,extra=number(r.main_extra) or None,complete=number(r.completionist) or None,exact=norm(name)==norm(r.game_name)))
    except Exception:
        pass
    if out: return sorted(out,key=lambda r:not r['exact'])
    try: out=public_lookup(name)
    except Exception: out=[]
    if out: return sorted(out,key=lambda r:not r['exact'])
    raise ValueError('HowLongToBeat no devolvió datos utilizables. Puedes abrir su web y guardar las duraciones manualmente. No se han borrado los datos anteriores.')
