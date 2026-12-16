"""Local GamerPower feed and reminders. No credentials or library uploads."""
import json, time, threading, re
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
import alerts
LOCK=threading.Lock()
CACHE={'at':0,'rows':[]}
SHOPS={'Steam':'https://store.steampowered.com/','Epic Games':'https://store.epicgames.com/','GOG':'https://www.gog.com/','Instant Gaming':'https://www.instant-gaming.com/es/','Eneba':'https://www.eneba.com/es/','Humble Bundle':'https://www.humblebundle.com/','Fanatical':'https://www.fanatical.com/','GG.deals':'https://gg.deals/','Green Man Gaming':'https://www.greenmangaming.com/'}
def https(s):
    try:
        u=urlsplit(str(s)); return str(s) if u.scheme=='https' and u.hostname and not u.username and not u.password else ''
    except ValueError: return ''
def expiry(s):
    try: return int(datetime.strptime(s,'%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc).timestamp())
    except (ValueError,TypeError): return None
def parse(raw,now):
    if not isinstance(raw,list): raise ValueError('Respuesta de GamerPower no válida.')
    out=[]; seen=set()
    for r in raw:
        if not isinstance(r,dict) or str(r.get('status','')).lower()!='active': continue
        ident=str(r.get('id','')); title=str(r.get('title','')).strip(); end=expiry(r.get('end_date')); url=https(r.get('open_giveaway_url') or r.get('gamerpower_url'))
        if not ident.isdigit() or ident in seen or not title or not url or (end is not None and end<=now): continue
        seen.add(ident); kind=str(r.get('type','Other')); description=str(r.get('description',''))
        temporary=bool(re.search(r'free weekend|free to play|free-to-play|free trial|play for free|free access|trial period',title+' '+description,re.I))
        out.append(dict(id=ident,title=title,kind=kind,platforms=str(r.get('platforms','')),end=end,url=url,image=https(r.get('image')),description=description[:1500],temporary=temporary))
    return out

def feed(force=False):
    with LOCK:
        now=int(time.time())
        if CACHE['at'] and now-CACHE['at']< (60 if force else 900): return [r for r in CACHE['rows'] if not r['end'] or r['end']>now]
        with urlopen(Request('https://www.gamerpower.com/api/giveaways',headers={'User-Agent':'Ludium Launcher/0.26.4','Accept':'application/json'}),timeout=15) as response:
            raw=response.read(5_000_001)
            if len(raw)>5_000_000: raise ValueError('Respuesta demasiado grande.')
        rows=parse(json.loads(raw),now); CACHE.update(at=now,rows=rows); return rows

def norm(s):
    s=re.sub(r'\s*\([^)]*(?:giveaway|key|free)[^)]*\)\s*',' ',str(s),flags=re.I)
    s=re.sub(r'\s+(?:(?:steam|epic games|gog)\s+)?(?:key\s+)?giveaway\s*$','',s,flags=re.I)
    return re.sub(r'[^\w]+','',s.casefold())
def local(c):
    owned={norm(r[0]) for r in c.execute("SELECT name FROM games WHERE ownership='own'")}
    wishes={norm(json.loads(r[0]).get('name','')) for r in c.execute('SELECT payload FROM wishlist')}
    claimed=set(alerts.get(c,'gift_claimed',[])); return owned,wishes,claimed

def rows_for(c,rows):
    owned,wishes,claimed=local(c)
    return [dict(r,owned=norm(r['title']) in owned,wish=norm(r['title']) in wishes,claimed=r['id'] in claimed) for r in rows]

def check(c,now):
    p=alerts.get(c,'prefs',{}); count=0
    if not p.get('gifts',True): return 0
    for r in rows_for(c,feed()):
        if r['kind'].lower()!='game' or r['temporary'] or r['claimed'] or r['owned']: continue
        ident='gift:'+r['id']; title=r['title']
        count+=alerts.add(c,ident,'gift','new',title+': juego gratuito anunciado'+(' · en tus deseos' if r['wish'] else '')+'. Consulta condiciones.',now)
        if p.get('gift_expiry',True) and r['end'] and 0<r['end']-now<=86400:
            count+=alerts.add(c,ident,'gift_expiry',r['end'],title+': la promoción termina en menos de 24 horas.',now)
    return count

def action(c,path,a):
    if path=='/api/gifts': return {'rows':rows_for(c,feed(bool(a.get('force')))),'shops':SHOPS}
    if path=='/api/gift_claim':
        ident=str(a['id']);
        if not ident.isdigit(): raise ValueError('ID no válido.')
        claimed=set(alerts.get(c,'gift_claimed',[])); claimed.add(ident) if a.get('claimed') else claimed.discard(ident); alerts.put(c,'gift_claimed',sorted(claimed)); return {}
    raise ValueError('Operación no válida.')
