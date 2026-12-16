"""Local library enhancements and optional documented metadata providers."""
import json, re, time, unicodedata, sqlite3, os
from datetime import datetime, timezone
from urllib.request import Request,urlopen
from urllib.parse import urlencode,quote
from pathlib import Path
from contextlib import closing
import credentials
import alerts
import local_covers

def schema(c):
    alerts.schema(c)
    c.execute('CREATE TABLE IF NOT EXISTS game_meta(id TEXT PRIMARY KEY, payload TEXT NOT NULL, rating INTEGER, favorite INTEGER DEFAULT 0)')
    c.execute('CREATE TABLE IF NOT EXISTS wishlist(id TEXT PRIMARY KEY, payload TEXT NOT NULL, target REAL)')
    c.execute('CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY, game_id TEXT NOT NULL, started TEXT NOT NULL, ended TEXT, seconds INTEGER)')

def norm(s):
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',s.replace('™','').replace('®','')).casefold()))

def backup(c,data):
    folder=data/'backups'; folder.mkdir(exist_ok=True)
    dest=folder/(datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')+'.sqlite3')
    with closing(sqlite3.connect(dest)) as out, out: c.backup(out)
    for p in sorted(folder.glob('*.sqlite3'),reverse=True)[10:]: p.unlink()
    return dest.name

def config(data):
    p=data/'providers.dpapi'
    cfg=json.loads(credentials.crypt(p.read_bytes(),False)) if p.exists() else {}
    return {k:v for k,v in cfg.items() if k in ('igdb_id','igdb_secret','sgdb','itad')}

def configure(data,a):
    old=config(data)
    for k in ('igdb_id','igdb_secret','sgdb','itad'):
        if a.get(k): old[k]=str(a[k]).strip()
    p=data/'providers.dpapi'; tmp=p.with_suffix('.tmp'); tmp.write_bytes(credentials.crypt(json.dumps(old).encode(),True)); os.replace(tmp,p)

def request(url,headers=None,body=None):
    try:
        with urlopen(Request(url,data=body,headers={'User-Agent':'GameVault/0.23',**(headers or {})}),timeout=25) as r: return json.load(r)
    except Exception as e: raise ValueError('El proveedor no respondió correctamente ('+type(e).__name__+'). Revisa las claves y conexión.') from None

FIELDS='id,name,summary,first_release_date,cover.image_id,genres.name,involved_companies.company.name,involved_companies.developer,involved_companies.publisher,rating,hypes,similar_games,platforms.name,url,videos.name,videos.video_id,screenshots.image_id'
TOKEN_CACHE={}
def igdb(cfg,query):
    client=cfg.get('igdb_id'); secret=cfg.get('igdb_secret')
    if not client or not secret: raise ValueError('Configura Client ID y Client Secret de IGDB primero.')
    key=(client,secret); cached=TOKEN_CACHE.get(key)
    if not cached or cached[1]<time.time():
        token=request('https://id.twitch.tv/oauth2/token',{'Content-Type':'application/x-www-form-urlencoded'},urlencode({'client_id':client,'client_secret':secret,'grant_type':'client_credentials'}).encode()); cached=(token['access_token'],time.time()+int(token.get('expires_in',3600))-60); TOKEN_CACHE[key]=cached
    return request('https://api.igdb.com/v4/games',{'Client-ID':client,'Authorization':'Bearer '+cached[0]},query.encode())

def provider_available(cfg,name):
    local=(cfg.get('igdb_id') and cfg.get('igdb_secret')) if name=='igdb' else cfg.get(name)
    return bool(local)

def catalog(cfg,a):
    mode=a.get('mode','search'); q=str(a.get('q',''))[:150]
    prefix='fields '+FIELDS+'; '
    if mode=='detail':
        ident=int(a['id'])
        if ident<=0: raise ValueError('Identificador no válido.')
        query=prefix+f'where id = {ident}; limit 1;'
    elif mode=='upcoming':
        days=a.get('days',365)
        if days not in (90,180,365): raise ValueError('Selecciona 3, 6 o 12 meses.')
        now=int(time.time())
        query=prefix+f'where first_release_date > {now} & first_release_date <= {now+days*86400} & hypes > 0 & game_type = (0,8,9) & version_parent = null; sort hypes desc; limit 50;'
    elif mode=='similar':
        ids=[int(x) for x in a.get('ids',[])[:50]]
        if not ids:return []
        query=prefix+'where id = ('+','.join(map(str,ids))+'); limit 50;'
    elif mode=='popular': query=prefix+'where rating_count > 100; sort rating desc; limit 50;'
    else:
        if not q.strip(): return []
        query=prefix+'search '+json.dumps(q,ensure_ascii=False)+'; limit 25;'
    return igdb(cfg,query)

def grids(cfg,name):
    key=cfg.get('sgdb')
    if not key: raise ValueError('Configura la clave de SteamGridDB primero.')
    h={'Authorization':'Bearer '+key}; base='https://www.steamgriddb.com/api/v2/'
    rows=request(base+'search/autocomplete/'+quote(name,safe=''),h).get('data',[])
    result=[]
    for g in rows[:4]:
        arts=request(base+'grids/game/'+str(int(g['id']))+'?dimensions=600x900,660x930',h).get('data',[])
        result.extend({'name':g['name'],'url':x['url'],'thumb':x.get('thumb',x['url'])} for x in arts[:12] if x.get('url'))
    return result

def prices(cfg,title):
    key=cfg.get('itad')
    if not key: raise ValueError('Configura una clave de IsThereAnyDeal primero.')
    h={'ITAD-API-Key':key}; base='https://api.isthereanydeal.com/'
    return request(base+'games/search/v1?'+urlencode({'title':title,'results':10}),h)

def price_details(cfg,ident):
    import uuid
    ident=str(uuid.UUID(ident)); key=cfg.get('itad')
    if not key: raise ValueError('Configura IsThereAnyDeal.')
    return request('https://api.isthereanydeal.com/games/overview/v2?country=ES',{'ITAD-API-Key':key,'Content-Type':'application/json'},json.dumps([ident]).encode())

def action(c,data,path,a):
    if path in ('smart_deals','smart_card_price'): return deal_action(c,data,path,a)
    if path.startswith("smart_alert_"): return alerts.action(c,data,path,a)
    if path=='smart_cover':
        import hashlib
        from urllib.parse import urlsplit
        u=urlsplit(a['url'])
        if u.scheme!='https' or u.hostname!='cdn.steamgriddb.com' or u.username or u.password: raise ValueError('Imagen fuera del CDN permitido.')
        with urlopen(Request(a['url'],headers={'User-Agent':'GameVault/0.23'}),timeout=20) as r:
            if urlsplit(r.geturl()).hostname!='cdn.steamgriddb.com': raise ValueError('Redirección no permitida.')
            raw=r.read(15_000_001)
        if len(raw)>15_000_000: raise ValueError('Imagen demasiado grande.')
        ext='png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'jpg' if raw.startswith(b'\xff\xd8\xff') else 'webp' if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP' else None
        if not ext: raise ValueError('Formato de imagen no admitido.')
        folder=data/'covers'; folder.mkdir(exist_ok=True); name=hashlib.sha256(raw).hexdigest()+'.'+ext; (folder/name).write_bytes(raw)
        c.execute('UPDATE games SET custom_cover=? WHERE id=?',(name,a['id'])); return {}
    if path=='smart_config': configure(data,a); return {}
    if path=='smart_auto_cover': return local_covers.fetch_cover(c,data,a['id'])
    if path=='smart_status': return {k:bool(v) for k,v in config(data).items()}
    if path=='smart_backup': return {'file':backup(c,data)}
    if path=='smart_meta':
        ident=a['id']; payload=a.get('payload'); rating=a.get('rating'); favorite=a.get('favorite')
        c.execute('INSERT OR IGNORE INTO game_meta(id,payload) VALUES(?,?)',(ident,'{}'))
        if payload is not None: c.execute('UPDATE game_meta SET payload=? WHERE id=?',(json.dumps(payload),ident))
        if rating is not None:
            if not 0<=int(rating)<=10: raise ValueError('Valoración de 0 a 10.')
            c.execute('UPDATE game_meta SET rating=? WHERE id=?',(int(rating),ident))
        if favorite is not None: c.execute('UPDATE game_meta SET favorite=? WHERE id=?',(int(bool(favorite)),ident))
        return {}
    if path=='smart_wish':
        if a.get('delete'):
            c.execute('DELETE FROM wishlist WHERE id=?',(str(a['id']),))
            c.execute('DELETE FROM wish_alerts WHERE id=?',(str(a['id']),))
        else:
            target=a.get('target'); target=float(target) if target not in ('',None) else None
            if target is not None and not 0<=target<=100000: raise ValueError('Precio no válido.')
            c.execute('INSERT INTO wishlist VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,target=excluded.target',(str(a['id']),json.dumps(a['payload']),target))
        return {}
    if path=='smart_data': return {'meta':{r['id']:{**json.loads(r['payload']),'personal_rating':r['rating'],'favorite':r['favorite']} for r in c.execute('SELECT * FROM game_meta')},'wishlist':[{'id':r['id'],'game':json.loads(r['payload']),'target':r['target']} for r in c.execute('SELECT * FROM wishlist')],'sessions':[dict(r) for r in c.execute('SELECT * FROM sessions ORDER BY started DESC LIMIT 1000')]}
    if path=='smart_session':
        ident=a['id']; now=datetime.now(timezone.utc).isoformat(); row=c.execute('SELECT * FROM sessions WHERE game_id=? AND ended IS NULL ORDER BY id DESC LIMIT 1',(ident,)).fetchone()
        if a.get('stop'):
            if not row: raise ValueError('No hay sesión iniciada.')
            seconds=max(0,int((datetime.fromisoformat(now)-datetime.fromisoformat(row['started'])).total_seconds())); c.execute('UPDATE sessions SET ended=?,seconds=? WHERE id=?',(now,seconds,row['id']))
        elif not row: c.execute('INSERT INTO sessions(game_id,started) VALUES(?,?)',(ident,now))
        return {}
    cfg=config(data)
    if path=='smart_catalog':return catalog(cfg,a)
    if path=='smart_grids':return grids(cfg,a['name'])
    if path=='smart_prices':return prices(cfg,a['name'])
    if path=='smart_price_details':return price_details(cfg,a['id'])
    raise ValueError('Operación desconocida.')


def track_process(c,data,ident,process):
    """Record only the lifetime of a directly spawned executable, not URI launchers."""
    import threading
    if c.execute('SELECT 1 FROM sessions WHERE game_id=? AND ended IS NULL',(ident,)).fetchone(): return
    started=datetime.now(timezone.utc).isoformat(); clock=time.monotonic()
    session=c.execute('INSERT INTO sessions(game_id,started) VALUES(?,?)',(ident,started)).lastrowid
    c.commit()
    def wait():
        try:
            process.wait(); elapsed=max(0,int(time.monotonic()-clock))
            with closing(sqlite3.connect(data/'library.sqlite3',timeout=15)) as conn, conn:
                conn.execute('UPDATE sessions SET ended=?,seconds=? WHERE id=? AND ended IS NULL',(datetime.now(timezone.utc).isoformat(),elapsed,session))
        except Exception: pass
    threading.Thread(target=wait,daemon=True).start()

# Public PC deals, and exact-title price matching for local catalog cards.
def deal_list(cfg):
    if not cfg.get('itad'): raise ValueError('Configura IsThereAnyDeal en Servicios API.')
    raw=request('https://api.isthereanydeal.com/deals/v2?country=ES&limit=100&sort=-cut',{'ITAD-API-Key':cfg['itad']})
    if not isinstance(raw,dict) or not isinstance(raw.get('list'),list): raise ValueError('Formato de ofertas no reconocido.')
    return raw['list']

PRICE_CACHE={}
def card_price(cfg,name,ident=None,force=False):
    import uuid
    key=(cfg.get('itad'),name,ident)
    cached=PRICE_CACHE.get(key)
    if cached and not force and time.time()-cached[0]<1800: return cached[1]
    if not ident:
        matches=[r for r in prices(cfg,name) if norm(r.get('title',r.get('name','')))==norm(name)]
        if len(matches)!=1: return {'status':'unmatched'}
        ident=matches[0]['id']
    ident=str(uuid.UUID(str(ident)))
    item=alerts.overview(price_details(cfg,ident),ident)
    result={'status':'ok' if alerts.amount(item.get('current')) is not None else 'unavailable','current':item.get('current'),'lowest':item.get('lowest'),'checked':int(time.time()),'id':ident}
    if len(PRICE_CACHE)>=500: PRICE_CACHE.clear()
    PRICE_CACHE[key]=(time.time(),result)
    return result

def deal_action(c,data,path,a):
    cfg=config(data)
    if path=='smart_deals': return deal_list(cfg)
    if path=='smart_card_price':
        name=str(a.get('name','')).strip()[:200]
        if not name: raise ValueError('Falta título.')
        ident=None
        if a.get('wish_id') is not None:
            row=c.execute('SELECT payload FROM wishlist WHERE id=?',(str(a['wish_id']),)).fetchone()
            if row and json.loads(row[0]).get('name')==name: ident=alerts.prefs(c,str(a['wish_id']))[0].get('itad_id')
        return card_price(cfg,name,ident,bool(a.get('force')))
    raise ValueError('Operación desconocida.')
