"""Optional public Steam artwork provider. No credentials, no account data."""
import hashlib,json,re,unicodedata,time
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,urlopen
from pathlib import Path

HOSTS={'shared.fastly.steamstatic.com','shared.akamai.steamstatic.com','cdn.cloudflare.steamstatic.com','cdn.akamai.steamstatic.com','steamcdn-a.akamaihd.net'}

def norm(s):
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',s.replace('™','').replace('®','')).casefold()))

def get(url,hosts,limit):
    if urlsplit(url).scheme!='https' or urlsplit(url).hostname not in hosts: raise ValueError('Origen no permitido.')
    with urlopen(Request(url,headers={'User-Agent':'Ludium/0.25.1'}),timeout=10) as r:
        if urlsplit(r.geturl()).scheme!='https' or urlsplit(r.geturl()).hostname not in hosts: raise ValueError('Redirección no permitida.')
        data=r.read(limit+1)
    if len(data)>limit: raise ValueError('Respuesta demasiado grande.')
    return data

def candidates(game):
    name=game['name']; ident=game['id']
    if re.fullmatch(r'steam:\d+',ident): return [int(ident.split(':')[1])]
    # Never silently match a console/retro edition to a different PC release.
    if game['platform'] not in ('Epic Games','GOG','EA','Ubisoft','Xbox','Amazon Games','Battle.net','Riot Games','Otro'): return []
    if game['console_format']: return []
    url='https://store.steampowered.com/api/storesearch/?'+urlencode({'term':name,'cc':'ES','l':'english'})
    rows=json.loads(get(url,{'store.steampowered.com'},1_000_000)).get('items',[])
    ids={int(x['id']) for x in rows if x.get('type')=='app' and str(x.get('id','')).isdigit() and norm(x.get('name',''))==norm(name)}
    return sorted(ids) if len(ids)==1 else []

def fetch_cover(c,data,ident):
    g=c.execute('SELECT * FROM games WHERE id=?',(ident,)).fetchone()
    if not g: raise ValueError('Juego no encontrado.')
    if g['custom_cover']: return {'status':'personalizada'}
    if g['auto_cover'] and (data/'covers'/g['auto_cover']).is_file(): return {'status':'en caché'}
    ids=candidates(g)
    if not ids: return {'status':'sin coincidencia exacta'}
    appid=ids[0]
    for url in (f'https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{appid}/library_600x900.jpg',f'https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900.jpg',f'https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/library_600x900.jpg'):
        try: raw=get(url,HOSTS,15_000_000)
        except Exception: continue
        ext='jpg' if raw.startswith(b'\xff\xd8\xff') else 'png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'webp' if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP' else None
        if not ext: continue
        name=hashlib.sha256(raw).hexdigest()+'.'+ext
        folder=data/'covers';folder.mkdir(parents=True,exist_ok=True);(folder/name).write_bytes(raw)
        c.execute('UPDATE games SET auto_cover=? WHERE id=?',(name,ident))
        return {'status':'descargada','file':name}
    return {'status':'sin portada disponible'}
