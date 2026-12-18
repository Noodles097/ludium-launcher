import os, re, json, sqlite3, secrets, threading, webbrowser, subprocess, sys, uuid
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, quote, urlencode, parse_qs
import base64
import hashlib
import credentials
import backups
import image_cache
import onboarding
import stores
import ea_store
import extra_stores
import progress
import smart
import giveaways
import luna
import xbox_store
import gog_direct
from datetime import datetime, timezone
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'.local/share')))/'GameVault'
STATUSES=['Sin clasificar','Pendiente','Jugando','Sin terminar','Completado','Abandonado']
PLATFORMS=['Steam','Epic Games','GOG','Xbox','EA','Ubisoft','Amazon Games','Battle.net','Riot Games','Emulación','Otro','PS5','PS4','Nintendo Switch','Xbox Series','Xbox One','Nintendo Switch 2','Otra consola']

def vdf(text):
    tokens=re.findall(r'"(?:\\.|[^"\\])*"|[{}]|//[^\n]*',text)
    tokens=[t for t in tokens if not t.startswith('//')]
    def val(t): return t[1:-1].replace('\\\\','\\').replace('\\"','"')
    def parse(i):
        d={}
        while i<len(tokens):
            if tokens[i]=='}': return d,i+1
            k=val(tokens[i]); i+=1
            if i>=len(tokens): raise ValueError('VDF incompleto')
            if tokens[i]=='{': x,i=parse(i+1)
            else: x=val(tokens[i]); i+=1
            d[k]=x
        return d,i
    return parse(0)[0]

def steam_roots():
    roots=[]
    if os.name=='nt':
        import winreg
        for hive,key in [(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam'),(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\WOW6432Node\Valve\Steam')]:
            try:
                with winreg.OpenKey(hive,key) as k:
                    for field in ('SteamPath','InstallPath'):
                        try: roots.append(Path(winreg.QueryValueEx(k,field)[0]))
                        except OSError: pass
            except OSError: pass
    roots += [Path(os.environ.get('PROGRAMFILES(X86)',r'C:\Program Files (x86)'))/'Steam',Path.home()/'.local/share/Steam',Path.home()/'.steam/steam']
    return list(dict.fromkeys(p.resolve() for p in roots if p.is_dir()))

def steam_scan(roots):
    libraries=set(roots); games={}
    for root in roots:
        f=root/'steamapps/libraryfolders.vdf'
        try:
            entries=vdf(f.read_text(encoding='utf-8-sig'))
            for k,x in next(iter(entries.values())).items():
                if k.isdigit():
                    p=x.get('path') if isinstance(x,dict) else x
                    if p: libraries.add(Path(p))
        except (OSError,ValueError,AttributeError,StopIteration): pass
    for lib in libraries:
        for f in (lib/'steamapps').glob('appmanifest_*.acf'):
            try:
                a=vdf(f.read_text(encoding='utf-8-sig'))['AppState']; i=a['appid']; name=a['name']
                if not i.isdigit() or i=='228980': continue
                loc=lib/'steamapps/common'/a['installdir']
                if not loc.is_dir() or not (int(a.get('StateFlags','0')) & 4): continue
                games[i]=dict(id='steam:'+i,name=name,platform='Steam',installed=1,target='steam://rungameid/'+i,cover=f'https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{i}/library_600x900.jpg',source='steam',hours=None)
            except (OSError,ValueError,KeyError): continue
    return list(games.values())

def epic_scan(folder):
    games=[]
    for f in folder.glob('*.item'):
        try:
            a=json.loads(f.read_text(encoding='utf-8-sig')); i=a['AppName']; name=a['DisplayName']; loc=Path(a['InstallLocation'])
            if not i or not name or not loc.is_dir() or a.get('bIsIncompleteInstall') or a.get('bIsExecutable') is False: continue
            if a.get('MainGameAppName') not in (None,'',i): continue
            if 'games' not in a.get('AppCategories',[]) and 'games' not in a.get('TechnicalType','').split(','): continue
            ns=a.get('CatalogNamespace'); item=a.get('CatalogItemId'); artifact=f'{ns}:{item}:{i}' if ns and item else i
            games.append(dict(id='epic:'+i,name=name,platform='Epic Games',installed=1,target='com.epicgames.launcher://apps/'+quote(artifact,safe='')+'?action=launch&silent=true',cover='',source='epic',hours=None))
        except (OSError,ValueError,KeyError,TypeError): continue
    return games

def riot_scan():
    if os.name != 'nt': return []
    roots=[Path(x+':/')/'Riot Games' for x in 'CDEFGHIJKLMNOPQRSTUVWXYZ' if Path(x+':/').is_dir()]
    clients=[]
    try:
        data=json.loads((Path(os.environ.get('PROGRAMDATA',r'C:\ProgramData'))/'Riot Games/RiotClientInstalls.json').read_text(encoding='utf-8-sig'))
        for k in ('rc_live','rc_default'):
            if data.get(k): clients.append(Path(data[k]))
        for path in data.get('associated_client',{}): roots.append(Path(path).parent)
    except (OSError,ValueError,TypeError): pass
    clients += [r/'Riot Client/RiotClientServices.exe' for r in roots]
    client=next((x for x in clients if x.is_file()),None)
    if not client: return []
    games=[]
    for product,name,folder,exe in [('league_of_legends','League of Legends','League of Legends','LeagueClient.exe'),('valorant','VALORANT','VALORANT','live/VALORANT.exe')]:
        if any((r/folder/exe).is_file() or (r/exe).is_file() for r in roots):
            games.append(dict(id='riot:'+product,name=name,platform='Riot Games',installed=1,target=str(client),cover='',source='riot',hours=None,args=json.dumps(['--launch-product='+product,'--launch-patchline=live'])))
    return games

CONSOLES=('PS5','PS4','Nintendo Switch','Nintendo Switch 2','Xbox Series','Xbox One','Otra consola')
CONSOLE_FORMATS=('Físico','Digital','Suscripción','Sin confirmar')

def console_import(c, platform, fmt, titles):
    if platform not in CONSOLES or fmt not in CONSOLE_FORMATS: raise ValueError('Consola o formato no válido.')
    if not isinstance(titles,list) or not 1<=len(titles)<=300: raise ValueError('Selecciona entre 1 y 300 títulos.')
    count=0
    for title in titles:
        if not isinstance(title,str): raise ValueError('Título no válido.')
        name=' '.join(title.split())
        if not name or len(name)>240: raise ValueError('Título no válido.')
        ident='console:'+str(uuid.uuid5(uuid.NAMESPACE_URL,platform+'|'+fmt+'|'+name.casefold()))
        if c.execute('SELECT 1 FROM games WHERE id=?',(ident,)).fetchone(): continue
        merge(c,[dict(id=ident,name=name,platform=platform,installed=0,target='',cover='',source='manual',hours=None)])
        c.execute('UPDATE games SET console_format=?,ownership=? WHERE id=?',(fmt,'own' if fmt in ('Físico','Digital') else 'unknown',ident)); count+=1
    return {'count':count}

def console_ocr():
    if os.name!='nt': raise ValueError('El reconocimiento de fotos requiere Windows.')
    path=native_picker('image')['path']
    if not path: return {'lines':[],'cancelled':True}
    script=ROOT/'console_ocr.ps1'
    r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',str(script),'-ImagePath',path],capture_output=True,encoding='utf-8',errors='replace',timeout=90,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode: raise ValueError('No se pudo reconocer la foto con Windows OCR. Recorta la imagen o introduce los títulos en la lista. '+(r.stderr or '')[:350])
    lines=json.loads(r.stdout.lstrip('\ufeff'))
    if not isinstance(lines,list): raise ValueError('Respuesta OCR no válida.')
    return {'lines':[x for x in lines if isinstance(x,str) and x.strip()][:300]}

def manual_game(a):
    name=a['name'].strip(); platform=a['platform']; target=a['target'].strip().strip('"')
    args=a.get('args','').splitlines(); args=[x for x in args if x.strip()]
    if not name or platform not in PLATFORMS: raise ValueError('Nombre o plataforma no válidos')
    if platform in CONSOLES: raise ValueError('Usa Añadir colección de consolas para registrar estos juegos.')
    if target and not (Path(target).is_file() and Path(target).suffix.lower()=='.exe') and not target.startswith(('steam://rungameid/','com.epicgames.launcher://apps/','shell:AppsFolder')): raise ValueError('Selecciona un ejecutable existente (.exe).')
    cover=a.get('cover','').strip()
    if cover and urlsplit(cover).scheme!='https': raise ValueError('La carátula debe ser una URL HTTPS.')
    return dict(name=name,platform=platform,target=target,installed=int(bool(target)),cover=cover,args=json.dumps(args,ensure_ascii=False),system=a.get('system','').strip())

class ManagedConnection(sqlite3.Connection):
    """Commit or roll back, then release the database file on context exit."""
    _context_depth = 0

    def __enter__(self):
        result = super().__enter__()
        self._context_depth += 1
        return result

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self._context_depth -= 1
            if self._context_depth == 0:
                self.close()

def db():
    DATA.mkdir(parents=True,exist_ok=True); c=sqlite3.connect(DATA/'library.sqlite3',factory=ManagedConnection); c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE IF NOT EXISTS games(id TEXT PRIMARY KEY,name TEXT,platform TEXT,installed INTEGER,target TEXT,cover TEXT,source TEXT,hours REAL,status TEXT DEFAULT "Sin clasificar",last_launch TEXT,notes TEXT DEFAULT "")'); 
    if 'hidden' not in {r[1] for r in c.execute('PRAGMA table_info(games)')}:
        c.execute('ALTER TABLE games ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0')
    for col in ("args", "system"):
        if col not in {r[1] for r in c.execute("PRAGMA table_info(games)")}:
            c.execute(f"ALTER TABLE games ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
    if "ownership" not in {r[1] for r in c.execute("PRAGMA table_info(games)")}:
        c.execute("ALTER TABLE games ADD COLUMN ownership TEXT NOT NULL DEFAULT 'unknown'")
    c.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT)")
    if 'gamepass' not in {r[1] for r in c.execute('PRAGMA table_info(games)')}:
        c.execute('ALTER TABLE games ADD COLUMN gamepass INTEGER NOT NULL DEFAULT 0')
    c.execute('CREATE TABLE IF NOT EXISTS progress_categories(name TEXT PRIMARY KEY COLLATE NOCASE)')
    for col,typ in [('console_format','TEXT'),('custom_cover','TEXT'),('auto_cover','TEXT'),('personal_hours','REAL'),('hltb_id','TEXT'),('hltb_main','REAL'),('hltb_extra','REAL'),('hltb_complete','REAL')]:
        if col not in {r[1] for r in c.execute('PRAGMA table_info(games)')}:
            c.execute(f'ALTER TABLE games ADD COLUMN {col} {typ}')
    c.execute("CREATE TABLE IF NOT EXISTS onboarding(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
    smart.schema(c)
    # Upgrade legacy web targets without touching personal metadata.
    for row in c.execute("SELECT id FROM games WHERE source='gog' AND platform='GOG' AND installed=0 AND target IS NOT ('gog-library:' || substr(id,5))").fetchall():
        if re.fullmatch(r'gog:\d+',row['id']):
            c.execute("UPDATE games SET target=? WHERE id=? AND target IS NOT ?",('gog-library:'+row['id'].split(':')[1],row['id'],'gog-library:'+row['id'].split(':')[1]))
    c.commit()
    return c

def merge(c,games):
    for g in games:
        g={"args":"[]","system":"",**g}
        c.execute('''INSERT INTO games(id,name,platform,installed,target,cover,source,hours,args,system) VALUES(:id,:name,:platform,:installed,:target,:cover,:source,:hours,:args,:system)
        ON CONFLICT(id) DO UPDATE SET name=excluded.name,installed=max(games.installed,excluded.installed),target=CASE WHEN games.installed=1 AND excluded.installed=0 THEN games.target ELSE excluded.target END,cover=coalesce(nullif(excluded.cover,''),games.cover),hours=coalesce(excluded.hours,games.hours),args=excluded.args,system=excluded.system''',g)

def discover(folder=None):
    roots=steam_roots(); games=steam_scan(roots)
    epic=Path(os.environ.get('PROGRAMDATA',r'C:\ProgramData'))/'Epic/EpicGamesLauncher/Data/Manifests'
    games+=epic_scan(epic)+riot_scan()+stores.gog_installed()+ea_store.installed()
    for store in extra_stores.PLATFORMS:
        try: games+=extra_stores.installed(store)
        except (OSError,sqlite3.Error): pass
    if folder:
        base=Path(folder)
        if not base.is_dir(): raise ValueError('Carpeta no válida.')
        if base.parent==base: raise ValueError('Selecciona una carpeta de juegos, no un disco entero.')
        visited=0
        for directory, dirs, files in os.walk(base, followlinks=False):
            visited+=1
            if visited>10000 or len(games)>=2000: raise ValueError('Carpeta demasiado grande; selecciona una carpeta más concreta.')
            dirs[:]=[d for d in dirs if not d.startswith('.') and d.lower() not in ('windows','node_modules','__pycache__','$recycle.bin') and not (Path(directory)/d).is_symlink()]
            for f in files:
                if not f.lower().endswith('.exe') or re.search(r'(?i)unins|uninstall|setup|redist|crashreport|updater|vc_redist',f): continue
                path=Path(directory)/f
                if path.is_symlink(): continue
                hook='hookshot' in f.lower()
                g=dict(id='external:'+str(uuid.uuid5(uuid.NAMESPACE_URL,os.path.normcase(str(path.resolve())))),name='The Legend of Zelda: Ocarina of Time' if hook else path.stem,platform='Emulación' if hook else 'Otro',installed=1,target=str(path.resolve()),cover='',source='manual',hours=None,system='Nintendo 64' if hook else '',args='[]')
                games.append(g)
                if len(games)>=2000: raise ValueError('Demasiados ejecutables; selecciona una carpeta más concreta.')
    return games,roots,epic.is_dir()

def scan(c):
    games,roots,epic=discover()
    if roots: c.execute("UPDATE games SET installed=0 WHERE source='steam'")
    if epic: c.execute("UPDATE games SET installed=0 WHERE source='epic'")
    existing={r[0] for r in c.execute('SELECT id FROM games')}
    known=[g for g in games if g['id'] in existing]
    merge(c,known); return len(known)

SCAN_LOCK=threading.Lock()
SCAN_RESULTS={}
def scan_preview(c,folder=None):
    games,_,_=discover(folder)
    existing={r['id'] for r in c.execute('SELECT id FROM games')}
    targets={os.path.normcase(r[0]) for r in c.execute("SELECT target FROM games WHERE source='manual' AND target!=''")}
    fresh={g['id']:g for g in games if g['id'] not in existing and not (g['id'].startswith('external:') and os.path.normcase(g['target']) in targets)}
    ticket=secrets.token_urlsafe(24)
    with SCAN_LOCK:
        SCAN_RESULTS.clear(); SCAN_RESULTS[ticket]=fresh
    return {'ticket':ticket,'games':list(fresh.values()),'known':sum(g['id'] in existing for g in games)}

def scan_accept(c,ticket,ids):
    if not isinstance(ids,list) or not all(isinstance(i,str) for i in ids): raise ValueError('Selección no válida.')
    with SCAN_LOCK: found=SCAN_RESULTS.pop(ticket,None)
    if found is None or any(i not in found for i in ids): raise ValueError('Repite la búsqueda antes de añadir.')
    chosen=[found[i] for i in dict.fromkeys(ids)]
    merge(c,chosen); return len(chosen)

def owned(c,steamid,key):
    if not re.fullmatch(r'\d{17}',steamid) or not re.fullmatch(r'[a-fA-F0-9]{32}',key): raise ValueError('SteamID64 o clave API no válidos')
    url=f'https://api.steampowered.com/IPlayerService/GetOwnedGames/v0001/?key={key}&steamid={steamid}&include_appinfo=1&include_played_free_games=1&format=json'
    try:
        with urlopen(url,timeout=20) as f: r=json.load(f)['response']
    except Exception: raise ValueError('Steam no respondió correctamente. Revisa la clave y la privacidad del perfil.') from None
    if 'games' not in r and r.get('game_count')!=0: raise ValueError('Steam no devolvió la biblioteca; revisa privacidad y SteamID.')
    games=[]
    for a in r.get('games',[]):
        i=str(a['appid']); games.append(dict(id='steam:'+i,name=a.get('name') or 'Steam '+i,platform='Steam',installed=0,target='steam://rungameid/'+i,cover=f'https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{i}/library_600x900.jpg',source='steam',hours=round(a['playtime_forever']/60,2) if isinstance(a.get('playtime_forever'),(int,float)) and a['playtime_forever']>=0 else None))
    merge(c,games)
    c.executemany("UPDATE games SET ownership='own' WHERE id=?", [(g['id'],) for g in games])
    return len(games)

def family_request(method, token, **params):
    url='https://api.steampowered.com/IFamilyGroupsService/'+method+'/v1/?'+urlencode(dict(access_token=token, **params))
    try:
        with urlopen(url,timeout=25) as f: return json.load(f)['response']
    except Exception:
        raise ValueError('Steam no autorizó la consulta familiar o no respondió. Obtén un token nuevo de tu sesión de Steam.') from None

def family(c, token):
    token=token.strip()
    try:
        parts=token.split('.'); assert len(parts)==3 and len(token)<16000
        claims=json.loads(base64.urlsafe_b64decode(parts[1]+'='*(-len(parts[1])%4)))
        steamid=str(claims['sub']); assert re.fullmatch(r'\d{17}',steamid)
    except Exception: raise ValueError('Token de sesión no válido. Copia únicamente el valor webapi_token.') from None
    group=family_request('GetFamilyGroupForUser',token,steamid=steamid,include_family_group_response='true')
    gid=str(group.get('family_groupid',''))
    if not gid.isdigit() or group.get('is_not_member_of_any_group'): raise ValueError('No se encontró un grupo familiar para esta cuenta.')
    lib=family_request('GetSharedLibraryApps',token,family_groupid=gid,steamid=steamid,include_own='true',include_excluded='false',include_free='false',include_non_games='false',language='spanish')
    apps=lib.get('apps')
    if not isinstance(apps,list) or not apps: raise ValueError('Steam no devolvió juegos familiares. No se modificó la biblioteca.')
    games=[]; marks={}
    for a in apps:
        i=str(a.get('appid','')); owners=[str(o) for o in a.get('owner_steamids',[])]
        if not i.isdigit() or not owners or a.get('exclude_reason',0) not in (0,'0',None): continue
        ident='steam:'+i
        marks[ident]='own' if steamid in owners else 'family'
        games.append(dict(id=ident,name=a.get('name') or 'Steam '+i,platform='Steam',installed=0,target='steam://rungameid/'+i,cover=f'https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{i}/library_600x900.jpg',source='steam',hours=None))
    if not games: raise ValueError('No se encontraron juegos compartibles. No se modificó la biblioteca.')
    # Keep historical entries and their notes, but flag formerly shared titles.
    c.execute("UPDATE games SET ownership='former_family' WHERE ownership='family'")
    merge(c,games)
    c.executemany('UPDATE games SET ownership=? WHERE id=?',[(v,k) for k,v in marks.items()])
    return {'count':len(games),'shared':sum(v=='family' for v in marks.values())}

def family_local(c):
    from steam_cache import read_library
    if onboard_get(c,'public_steam') and not credential_path().exists():
        raise ValueError('Para distinguir préstamos familiares de compras, utiliza primero la importación verificada con la API de Steam.')
    if not c.execute("SELECT 1 FROM games WHERE platform='Steam' AND ownership='own' LIMIT 1").fetchone():
        raise ValueError('Importa primero tus juegos propios con Importar todo Steam para distinguir los posibles compartidos.')
    names={}; errors=[]
    for root in steam_roots():
        try: names.update(read_library(root))
        except (OSError,ValueError) as e: errors.append(str(e))
    if not names: raise ValueError('No se pudieron leer juegos de la caché local. '+(' '.join(errors) or 'Steam no encontrado.'))
    games=[]
    for i,name in names.items():
        ident='steam:'+i
        row=c.execute('SELECT ownership FROM games WHERE id=?',(ident,)).fetchone()
        if row and row['ownership'] in ('own','family','former_family'): continue
        games.append(dict(id=ident,name=name,platform='Steam',installed=0,target='steam://rungameid/'+i,cover=f'https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{i}/library_600x900.jpg',source='steam',hours=None))
    merge(c,games)
    c.executemany("UPDATE games SET ownership='cache' WHERE id=?",[(g['id'],) for g in games])
    return {'count':len(names),'shared':len(games)}

def credential_path(): return DATA/'steam.dpapi'
def stamp(c, name):
    c.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(name,datetime.now(timezone.utc).isoformat(timespec='seconds')))
def onboard_get(c,key):
    row=c.execute('SELECT value FROM onboarding WHERE key=?',(key,)).fetchone()
    return row[0] if row else None

def onboard_set(c,key,value):
    c.execute('INSERT OR REPLACE INTO onboarding VALUES(?,?)',(key,value))

def settings(c):
    return {'steam_connected':credential_path().exists() or bool(onboard_get(c,'public_steam')),'steam_key_saved':credential_path().exists(),'steam_public':onboard_get(c,'public_steam'), 'gog_connected':stores.gog_cache_path().is_file(),'last_sync':dict(c.execute('SELECT key,value FROM settings').fetchall())}

def steam_public(c,ident):
    games=onboarding.public_games(ident)
    merge(c,games)
    # Public community list is not proof of purchase: preserve existing ownership
    # and keep previously unknown entries unconfirmed.
    onboard_set(c,'public_steam',ident); stamp(c,'steam')
    return {'count':len(games)}

def steam_sync(c):
    auth=credentials.load(credential_path())
    if auth:
        count=owned(c,auth['steamid'],auth['key']); stamp(c,'steam')
        return {'count':count}
    ident=onboard_get(c,'public_steam')
    if ident: return steam_public(c,ident)
    raise ValueError('Vincula Steam primero desde Ajustes.')
def import_xbox_owned(c, text):
    games,rejected=xbox_store.owned_candidates(text)
    merge(c,games)
    c.executemany("UPDATE games SET ownership='own' WHERE id=? AND platform='Xbox'",[(g['id'],) for g in games])
    if games: stamp(c,'xbox_owned_manual')
    return {'count':len(games),'rejected':rejected}

def store_sync(c, store):
    if store=='xbox':
        games,installed_ok=xbox_store.library()
        if installed_ok:
            c.execute("UPDATE games SET installed=0 WHERE source='xbox'")
        merge(c,games)
        c.execute("UPDATE games SET gamepass=0 WHERE source='xbox'")
        c.executemany("UPDATE games SET gamepass=1 WHERE id=?",[(g['id'],) for g in games])
        stamp(c,'xbox')
        return {'count':len(games),'installed':sum(g['installed'] for g in games),'installed_ok':installed_ok}
    if store=='epic':
        games=stores.epic_library()
    elif store in extra_stores.PLATFORMS:
        games,local,cached=extra_stores.library(stores.gog_cache_path(),store)
        merge(c,games)
        stamp(c,store)
        return {'count':len(games),'installed':local,'cached':cached}
    elif store=='ea':
        games,local,cached=ea_store.library(stores.gog_cache_path())
        merge(c,games)
        hidden=0
        for r in c.execute("SELECT id,name FROM games WHERE source='ea' AND installed=0 AND hidden=0 AND status='Sin clasificar' AND coalesce(notes,'')='' AND last_launch IS NULL").fetchall():
            if ea_store.is_trial(r['name']):
                c.execute('UPDATE games SET hidden=1 WHERE id=?',(r['id'],)); hidden+=1
        stamp(c,'ea')
        return {'count':len(games),'installed':local,'cached':cached,'hidden':hidden}
    elif store=='gog':
        games=stores.gog_rows(stores.gog_cache_path())
    else: raise ValueError('Tienda no válida.')
    hidden=0
    if store=='gog':
        games=[g for g in games if not stores.gog_excluded(g['name'])]
        installed=stores.gog_installed()
        games+= [g for g in installed if not stores.gog_excluded(g['name'])]
        valid={g['id'] for g in games}
        # Hide older web-imported records absent from the native GOG library.
        # Keep records and all personal data intact.
        for row in c.execute("SELECT id FROM games WHERE source='gog' AND hidden=0 AND installed=0").fetchall():
            if row['id'] not in valid:
                c.execute('UPDATE games SET hidden=1 WHERE id=?',(row['id'],)); hidden+=1
        # Preserve entries and user data; move only obvious extras without personal progress to Ocultos.
        for row in c.execute("SELECT id,name FROM games WHERE source='gog' AND hidden=0 AND installed=0 AND status='Sin clasificar' AND coalesce(notes,'')='' AND last_launch IS NULL").fetchall():
            if stores.gog_excluded(row['name']):
                c.execute('UPDATE games SET hidden=1 WHERE id=?',(row['id'],)); hidden+=1
    merge(c,games)
    c.executemany("UPDATE games SET ownership='own' WHERE id=?",[(g['id'],) for g in games])
    stamp(c,store)
    return {'count':len(games),'hidden':hidden}

def sync_all(c):
    results=[]
    for name,fn in [('Instalados',scan),('Steam propios',lambda c: steam_sync(c)['count']),('Steam familiar',lambda c: family_local(c)['shared'])]:
        try:
            with c:
                count=fn(c); stamp(c,name)
            results.append({'name':name,'count':count})
        except Exception as e: results.append({'name':name,'error':str(e)})
    for store in ('epic','gog','ea','xbox','amazon','battlenet','ubisoft'):
        if c.execute('SELECT 1 FROM settings WHERE key=?',(store,)).fetchone() or (store=='gog' and stores.gog_cache_path().is_file()):
            try:
                with c: count=store_sync(c,store)['count']
                results.append({'name':store,'count':count})
            except Exception as e: results.append({'name':store,'error':str(e)})
    return {'results':results}

def launch(target,args=None):
    if luna.valid_url(target):
        webbrowser.open(target)
    elif target.startswith(('amazon-games://','uplay://','battlenet://')):
        extra_stores.launch(target)
    elif target.startswith('msxbox://'):
        xbox_store.launch(target)
    elif target.startswith('origin2://'):
        ea_store.launch(target)
    elif re.fullmatch(r'gog-library:\d+',target):
        stores.galaxy_install(target.split(':')[1])
    elif target.startswith(('steam://rungameid/','com.epicgames.launcher://apps/')):
        if os.name=='nt': os.startfile(target)
        else: subprocess.Popen(['xdg-open',target])
    elif target.startswith('shell:AppsFolder\\') and os.name=='nt': subprocess.Popen(['explorer.exe',target])
    else:
        p=Path(target)
        if not p.is_file() or p.suffix.lower()!='.exe': raise ValueError('Selecciona un ejecutable .exe existente o un identificador de lanzamiento compatible.')
        if os.name!='nt': raise ValueError('Los ejecutables de Windows requieren Windows.')
        return subprocess.Popen([str(p),*(args or [])],cwd=str(p.parent))

PICKER_LOCK=threading.Lock()
def native_picker(kind):
    if kind not in ('file','folder','image'): raise ValueError('Selector no válido.')
    if os.name!='nt': raise ValueError('El selector requiere Windows.')
    if not PICKER_LOCK.acquire(blocking=False): raise ValueError('Ya hay un selector abierto.')
    try:
        python=Path(sys.executable).with_name('python.exe')
        cmd=([str(Path(sys.executable).parent/'worker'/'GameVaultWorker.exe')] if getattr(sys,'frozen',False) else [str(python),str(ROOT/'worker.py')])
        result=subprocess.run(cmd+['--picker',kind],capture_output=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=True)
        path=json.loads(result.stdout)
        if not isinstance(path,str): raise ValueError('Respuesta del selector no válida.')
        return {'path':path}
    except subprocess.CalledProcessError as exc:
        raise ValueError('No se pudo abrir el selector de Windows. '+(exc.stderr or '').strip()) from exc
    finally:
        PICKER_LOCK.release()

def set_custom_cover(c, game_id, filename):
    if not c.execute('SELECT 1 FROM games WHERE id=?',(game_id,)).fetchone():
        raise ValueError('Juego no encontrado.')
    if not filename:
        c.execute('UPDATE games SET custom_cover=NULL WHERE id=?',(game_id,))
        return
    p=Path(filename)
    if not p.is_file() or p.stat().st_size>15*1024*1024:
        raise ValueError('Selecciona una imagen de hasta 15 MB.')
    data=p.read_bytes()
    if data.startswith(b'\xff\xd8\xff'): ext='jpg'
    elif data.startswith(b'\x89PNG\r\n\x1a\n'): ext='png'
    elif data[:4]==b'RIFF' and data[8:12]==b'WEBP': ext='webp'
    else: raise ValueError('Formato no compatible. Usa JPG, PNG o WebP.')
    name=hashlib.sha256(data).hexdigest()+'.'+ext
    folder=DATA/'covers'; folder.mkdir(parents=True,exist_ok=True)
    (folder/name).write_bytes(data)
    c.execute('UPDATE games SET custom_cover=? WHERE id=?',(name,game_id))

TOKEN=secrets.token_urlsafe(32)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def reply(self,status,data,mime='application/json; charset=utf-8'):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','strict-origin-when-cross-origin'); self.end_headers(); self.wfile.write(data)
    def local(self): return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
    def do_GET(self):
        if not self.local(): return self.reply(403,{'error':'Host no permitido'})
        path=urlsplit(self.path).path
        if path=='/': return self.reply(200,(ROOT/'index.html').read_text(encoding='utf-8').replace('__TOKEN__',TOKEN).encode(),'text/html; charset=utf-8')
        if re.fullmatch(r'/covers/[a-f0-9]{64}\.(jpg|png|webp)',path):
            p=DATA/'covers'/path.rsplit('/',1)[1]
            if p.is_file(): return self.reply(200,p.read_bytes(),{'jpg':'image/jpeg','png':'image/png','webp':'image/webp'}[p.suffix[1:]])
        if path=='/cached-image/'+TOKEN:
            raw=parse_qs(urlsplit(self.path).query).get('url',[''])[0]
            cached=image_cache.get(DATA,raw)
            if cached: return self.reply(200,cached[0],cached[1])
            return self.reply(404,{'error':'Imagen no disponible'})
        if path=='/api/categories' and self.headers.get('X-Token')==TOKEN:
            with db() as c: return self.reply(200,progress.categories(c))
        if path=='/api/settings' and self.headers.get('X-Token')==TOKEN:
            with db() as c: return self.reply(200,settings(c))
        if path=='/api/games' and self.headers.get('X-Token')==TOKEN:
            with db() as c: return self.reply(200,[dict(x) for x in c.execute('SELECT * FROM games ORDER BY name COLLATE NOCASE')])
        self.reply(404,{'error':'No encontrado'})
    def do_POST(self):
        if not self.local() or self.headers.get('X-Token')!=TOKEN or self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}'): return self.reply(403,{'error':'Acceso denegado'})
        try:
            n=int(self.headers.get('Content-Length','0')); assert 0<n<100000
            a=json.loads(self.rfile.read(n)); path=self.path
            if path=='/api/backup_list': return self.reply(200,backups.list_backups(DATA))
            if path=='/api/backup_create': return self.reply(200,backups.create(DATA))
            if path=='/api/backup_folder':
                if os.name!='nt': raise ValueError('Disponible en Windows.')
                os.startfile(str(backups.folder(DATA)))
                return self.reply(200,{'ok':True})
            if path=='/api/backup_restore':
                desktop=getattr(self.server,'desktop_api',None)
                service=getattr(desktop,'background',None)
                if not service or a.get('confirmed') is not True: raise ValueError('Confirma la restauración desde el escritorio.')
                result=backups.schedule(DATA,a.get('file'))
                self.reply(200,result)
                threading.Timer(.5,service.quit).start()
                return
            if path=='/api/cache_stats': return self.reply(200,image_cache.stats(DATA))
            if path=='/api/cache_clear': return self.reply(200,image_cache.clear(DATA))
            if path=='/api/update_history':
                import updates
                return self.reply(200,updates.history(DATA))
            if path in ('/api/background_status','/api/background_save','/api/background_quit'):
                import background
                desktop=getattr(self.server,'desktop_api',None)
                service=getattr(desktop,'background',None)
                if path.endswith('_status'): return self.reply(200,{**background.config(DATA),'desktop':bool(service)})
                if not service: raise ValueError('Disponible en modo escritorio.')
                if path.endswith('_save'):
                    result=background.save(DATA,a); service.wake.set(); return self.reply(200,result)
                self.reply(200,{'ok':True}); threading.Timer(.3,service.quit).start(); return
            if path in ('/api/update_status','/api/update_config','/api/update_check','/api/update_install'):
                import updates
                if path.endswith('_status'): result={**updates.config(DATA),'version':updates.VERSION}
                elif path.endswith('_config'): result=updates.save(DATA,a.get('repo'),a.get('automatic',True))
                elif path.endswith('_check'):
                    repo=updates.config(DATA)['repo']; result=updates.check(repo) if repo else {'available':False,'message':'Configura el repositorio de publicaciones.'}
                else:
                    result=updates.install(DATA,a.get('tag'))
                    desktop=getattr(self.server,'desktop_api',None)
                    service=getattr(desktop,'background',None)
                    if service: threading.Timer(1,service.quit).start()
                return self.reply(200,result)
            if path=='/api/cover_search':
                with db() as c:
                    g=c.execute('SELECT name FROM games WHERE id=?',(a['id'],)).fetchone()
                if not g: raise ValueError('Juego no encontrado.')
                webbrowser.open('https://www.steamgriddb.com/search/grids?term='+quote(g['name'],safe=''))
                return self.reply(200,{})
            if path=='/api/cover_pick':
                result=native_picker('image')
                if result['path']:
                    with db() as c: set_custom_cover(c,a['id'],result['path'])
                return self.reply(200,{'changed':bool(result['path'])})
            if path=='/api/luna_catalog':
                webbrowser.open(luna.CATALOG); return self.reply(200,{})
            if path=='/api/ps_library':
                webbrowser.open('https://library.playstation.com/recently-played'); return self.reply(200,{})
            if path=='/api/console_ocr': return self.reply(200,console_ocr())
            if path=='/api/picker':
                return self.reply(200,native_picker(a.get('kind')))
            if path in ('/api/xbox_orders_open','/api/xbox_orders_read'):
                desktop = getattr(self.server, 'desktop_api', None)
                if desktop is None: raise ValueError('Abre GameVault en modo escritorio para consultar las compras.')
                result = desktop.open_xbox_orders() if path.endswith('_open') else desktop.read_xbox_orders()
                return self.reply(400 if result.get('error') else 200, result)
            if path=='/api/shop_open':
                desktop=getattr(self.server,'desktop_api',None)
                if desktop is None: raise ValueError('Disponible en modo escritorio.')
                result=desktop.open_shop(a.get('name'))
                return self.reply(400 if result.get('error') else 200,result)
            with db() as c:
                if path in ('/api/gifts','/api/gift_claim'): result=giveaways.action(c,path,a)
                elif path.startswith('/api/smart_'): result=smart.action(c,DATA,path.split('/')[-1],a)
                elif path=='/api/luna_seed':
                    rows=luna.rows(); merge(c,rows); result={'count':len(rows)}
                elif path=='/api/console_import': result=console_import(c,a['platform'],a['format'],a['titles'])
                elif path=='/api/console_format':
                    if a.get('format') not in CONSOLE_FORMATS: raise ValueError('Formato no válido.')
                    c.execute("UPDATE games SET console_format=?,ownership=? WHERE id=? AND console_format IS NOT NULL",(a['format'],'own' if a['format'] in ('Físico','Digital') else 'unknown',a['id'])); result={}
                elif path=='/api/scan': result=scan_preview(c,a.get('folder'))
                elif path=='/api/scan_accept': result={'count':scan_accept(c,a['ticket'],a['ids'])}
                elif path=='/api/onboarding':
                    result={'done':onboard_get(c,'done')=='1','accounts':onboarding.accounts(steam_roots(),vdf),'settings':settings(c),'count':c.execute('SELECT count(*) FROM games').fetchone()[0]}
                elif path=='/api/onboarding_done': onboard_set(c,'done','1'); result={}
                elif path=='/api/steam_public': result=steam_public(c,str(a['steamid']))
                elif path=='/api/owned':
                    result={'count':owned(c,a['steamid'],a['key'])}; stamp(c,'steam')
                    if a.get('remember')=='Sí': credentials.save(credential_path(),a['steamid'],a['key'])
                elif path=='/api/epic_auth':
                    with stores.EPIC_LOCK:
                        stores.epic_auth(); result=store_sync(c,'epic')
                elif path=='/api/gog_login':
                    result=store_sync(c,'gog')
                elif path=='/api/gog_disconnect': gog_direct.auth_path().unlink(missing_ok=True); result={}
                elif path=='/api/store_sync': result=store_sync(c,a['store'])
                elif path=='/api/steam_sync': result=steam_sync(c)
                elif path=='/api/sync': result=sync_all(c)
                elif path=='/api/disconnect': credential_path().unlink(missing_ok=True); c.execute("DELETE FROM onboarding WHERE key='public_steam'"); result={}
                elif path=='/api/family': result=family_local(c)
                elif path=='/api/add':
                    g=manual_game(a)
                    merge(c,[dict(id='manual:'+str(uuid.uuid4()),source='manual',hours=None,**g)]); result={}
                elif path=='/api/edit':
                    g=manual_game(a); g['id']=a['id']
                    c.execute("UPDATE games SET name=:name,platform=:platform,target=:target,installed=:installed,cover=:cover,args=:args,system=:system WHERE id=:id AND source='manual'",g); result={}
                elif path=='/api/xbox_owned_preview':
                    games,rejected=xbox_store.owned_candidates(a.get('products',''))
                    result={'games':[{'id':g['id'],'name':g['name'],'cover':g['cover']} for g in games], 'rejected':rejected}
                elif path=='/api/xbox_owned_import':
                    if a.get('confirmed')!='Sí': raise ValueError('Confirma que estos juegos son tuyos.')
                    result=import_xbox_owned(c,a.get('products',''))
                elif path=='/api/xbox_ownership':
                    if a.get('ownership') not in ('own','unknown'): raise ValueError('Licencia no válida.')
                    c.execute("UPDATE games SET ownership=? WHERE id=? AND platform IN ('Xbox','EA','Amazon Games','Battle.net','Ubisoft')",(a['ownership'],a['id'])); result={}
                elif path=='/api/cover_reset': set_custom_cover(c,a['id'],None); result={}
                elif path=='/api/categories': result=progress.change(c,a['action'],a['name'],a.get('new',''))
                elif path=='/api/hltb_search':
                    g=c.execute('SELECT name FROM games WHERE id=?',(a['id'],)).fetchone()
                    if not g: raise ValueError('Juego no encontrado.')
                    result=progress.lookup(g['name'])
                elif path=='/api/hltb_save':
                    if not re.fullmatch(r'\d{1,12}|manual',str(a['hltb_id'])): raise ValueError('ID no válido.')
                    c.execute('UPDATE games SET hltb_id=?,hltb_main=?,hltb_extra=?,hltb_complete=? WHERE id=?',(a['hltb_id'],progress.number(a.get('main')),progress.number(a.get('extra')),progress.number(a.get('complete')),a['id'])); result={}
                elif path=='/api/update':
                    if a['status'] not in progress.categories(c): raise ValueError('Estado no válido')
                    c.execute('UPDATE games SET status=?,notes=? WHERE id=?',(a['status'],a.get('notes',''),a['id'])); result={}
                    if 'personal_hours' in a: c.execute('UPDATE games SET personal_hours=? WHERE id=?',(progress.number(a['personal_hours']),a['id']))
                elif path=='/api/hide':
                    c.execute('UPDATE games SET hidden=? WHERE id=?',(int(bool(a['hidden'])),a['id'])); result={}
                elif path=='/api/launch':
                    g=c.execute('SELECT * FROM games WHERE id=?',(a['id'],)).fetchone()
                    if g and g['platform'] in CONSOLES: raise ValueError('Juego de consola: solo registro de colección.')
                    if not g or not g['target']: raise ValueError('No hay método de lanzamiento configurado.')
                    if g['ownership']=='former_family': raise ValueError('Actualiza la biblioteca familiar para confirmar el acceso.')
                    target=g['target']
                    if g['source']=='gog' and not g['installed'] and re.fullmatch(r'gog:\d+',g['id']): target='gog-library:'+g['id'].split(':')[1]
                    process=launch(target,json.loads(g['args'] or '[]'))
                    if process is not None and g['installed']:
                        smart.track_process(c,DATA,g['id'],process)
                    if g['installed']: c.execute("UPDATE games SET last_launch=datetime('now') WHERE id=?",(a['id'],))
                    result={}
                elif path=='/api/delete': c.execute("DELETE FROM games WHERE id=? AND source='manual'",(a['id'],)); result={}
                else: raise ValueError('Operación no disponible')
            self.reply(200,result)
        except Exception as e: self.reply(400,{'error':str(e) or 'Solicitud incorrecta'})

def main():
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler); url=f'http://127.0.0.1:{server.server_port}/'
    import activity
    with db() as c:
        activity.recover(c)
        scan(c)
    print('GameVault: '+url+' — Cierra esta ventana para detener la aplicación.',flush=True)
    threading.Timer(.3,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()

