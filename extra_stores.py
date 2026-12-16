"""Read-only local and existing Galaxy integrations. No account secrets accessed."""
import os, re, json, sqlite3
from contextlib import closing
from pathlib import Path

PLATFORMS={'amazon':'Amazon Games','battlenet':'Battle.net','ubisoft':'Ubisoft'}
PREFIX={'amazon':('amazon','amazon_games','amazongames'),'battlenet':('battlenet','battle.net','blizzard'),'ubisoft':('uplay','ubisoft','ubisoftconnect')}
ID=re.compile(r'[A-Za-z0-9._-]{1,128}')
def row(store, ident, name, installed=False, cover=''):
    if not isinstance(ident,str) or not ID.fullmatch(ident) or not isinstance(name,str) or not name.strip(): return None
    if re.search(r'(?i)\b(?:discount code|trial|test server|public test realm)\b',name): return None
    if store=='ubisoft' and ident.isdigit(): target='uplay://'+('launch' if installed else 'install')+'/'+ident
    elif store=='amazon': target='amazon-games://'+('play' if installed else 'install')+'/'+ident
    elif store=='battlenet' and re.fullmatch(r'[A-Za-z0-9]{2,12}',ident): target='battlenet://'+ident.upper()
    else: target=''
    return dict(id=store+':'+ident.lower(),name=name.strip(),platform=PLATFORMS[store],installed=int(installed),target=target,cover=cover if isinstance(cover,str) and cover.startswith('https://') else '',source=store,hours=None)

def galaxy(cache,store):
    if not cache.is_file(): return []
    with closing(sqlite3.connect(cache.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)) as c:
        data=c.execute("SELECT DISTINCT p.releaseKey,t.type,p.value FROM ProductPurchaseDates d JOIN GamePieces p ON d.gameReleaseKey=p.releaseKey JOIN GamePieceTypes t ON t.id=p.gamePieceTypeId WHERE t.type IN ('title','originalTitle','originalImages')").fetchall()
    items={}
    for key,typ,val in data:
        prefix=next((x for x in PREFIX[store] if (key or '').lower().startswith(x+'_')),None)
        if not prefix: continue
        ident=key[len(prefix)+1:]
        try: v=json.loads(val)
        except (ValueError,TypeError): continue
        if isinstance(v,dict): items.setdefault(ident,{})[typ]=v
    result=[]
    for ident,v in items.items():
        name=(v.get('originalTitle') or v.get('title') or {}).get('title'); imgs=v.get('originalImages',{})
        g=row(store,ident,name,cover=imgs.get('verticalCover') or imgs.get('vertical') or '')
        if g: result.append(g)
    return result

def amazon_installed(path=None):
    path=Path(path) if path else Path(os.environ.get('LOCALAPPDATA',''))/'Amazon Games/Data/Games/Sql/GameInstallInfo.sqlite'
    if not path.is_file(): return []
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)) as c:
        data=c.execute('SELECT Id, ProductTitle, InstallDirectory FROM DbSet WHERE Installed=1').fetchall()
    return [g for i,n,p in data if p and Path(p).is_dir() and (g:=row('amazon',i,n,True))]

def battle_registry_code(key, command):
    m=re.search(r'(?i)--uid[= ]+["\']?([a-z0-9]{2,12})(?=["\'\s]|$)',command or '')
    if m and m[1].lower() not in ('battle','battlenet','agent'): return m[1]
    m=re.fullmatch(r'(?i)Battle\.net(?: Game)?[ _-]+([a-z0-9]{2,12})',key)
    return m[1] if m else None

def registry_installed(store):
    if os.name!='nt': return []
    import winreg as w
    found={}
    key=r'SOFTWARE\ubisoft\Launcher\Installs' if store=='ubisoft' else r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
    for hive in (w.HKEY_LOCAL_MACHINE,w.HKEY_CURRENT_USER):
        for view in (w.KEY_WOW64_32KEY,w.KEY_WOW64_64KEY):
            try:
                with w.OpenKey(hive,key,0,w.KEY_READ|view) as root:
                    for i in range(w.QueryInfoKey(root)[0]):
                        try:
                            ident=w.EnumKey(root,i)
                            with w.OpenKey(root,ident) as sub:
                                def get(n):
                                    try: return str(w.QueryValueEx(sub,n)[0])
                                    except OSError: return ''
                                if store=='ubisoft':
                                    p=get('InstallDir'); name=get('DisplayName') or Path(p.rstrip('/\\')).name
                                    if not ident.isdigit(): continue
                                else:
                                    command=get('UninstallString')
                                    code=battle_registry_code(ident,command) if ('battle.net' in command.lower() or 'blizzard' in command.lower() or ident.lower().startswith('battle.net')) else None
                                    if not code: continue
                                    ident=code; p=get('InstallLocation'); name=get('DisplayName')
                                    if name.lower() in ('battle.net','blizzard battle.net','battle.net app'): continue
                                if p and Path(p.strip('"')).is_dir() and (g:=row(store,ident,name,True)): found[g['id']]=g
                        except OSError: continue
            except OSError: continue
    return list(found.values())

def installed(store):
    return amazon_installed() if store=='amazon' else registry_installed(store)

def library(cache,store):
    if store not in PLATFORMS: raise ValueError('Plataforma no válida')
    local=installed(store); cached=galaxy(cache,store)
    rows={g['id']:g for g in cached}
    for g in local:
        old=rows.get(g['id'],{}); rows[g['id']]={**g,'name':old.get('name') or g['name'],'cover':old.get('cover') or g['cover']}
    if not rows: raise ValueError(PLATFORMS[store]+': no hay juegos instalados ni biblioteca vinculada en la caché de Galaxy. '+('Instala Amazon Games e inicia sesión si quieres detectar juegos instalados; las compras no instaladas requieren una integración de cuenta todavía pendiente. ' if store=='amazon' else 'La consulta directa de cuenta todavía no está disponible. ')+'No se modificó tu biblioteca.')
    return list(rows.values()),len(local),len(cached)

def launch(uri):
    if not re.fullmatch(r'(?:amazon-games://(?:play|install)/[A-Za-z0-9._-]{1,128}|uplay://(?:launch|install)/\d+|battlenet://[A-Za-z0-9]{2,12})',uri): raise ValueError('Identificador no válido.')
    if os.name!='nt': raise ValueError('El cliente requiere Windows.')
    try: os.startfile(uri)
    except OSError: raise ValueError('El cliente oficial no está instalado o su protocolo no está registrado.') from None
