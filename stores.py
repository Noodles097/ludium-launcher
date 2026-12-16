"""Optional Epic Legendary integration and read-only GOG Galaxy cache."""
import os, sys, json, re, sqlite3, subprocess, time
from pathlib import Path
from urllib.parse import quote, urlsplit

# All Epic operations share a lock: no concurrent login or refresh of the same session.
import threading
EPIC_LOCK=threading.RLock()

def legendary_cmd():
    if getattr(sys,'frozen',False): return [str(Path(sys.executable).parent/'worker'/'GameVaultWorker.exe'),'--legendary']
    p=Path(sys.executable).with_name('python.exe') if os.name=='nt' else Path(sys.executable)
    return [str(p),str(Path(__file__).resolve().parent/'worker.py'),'--legendary']

def _epic_command(args, timeout):
    try:
        return subprocess.run(legendary_cmd()+args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf-8',errors='replace',timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env={**os.environ,'PYTHONIOENCODING':'utf-8'})
    except subprocess.TimeoutExpired:
        raise ValueError('Epic superó el tiempo de espera. Reintenta la importación; no se modificaron los juegos.') from None
    except OSError:
        raise ValueError('No se pudo iniciar el motor interno Epic. Ejecuta Iniciar_GameVault.bat.') from None

def _epic_error(r):
    # Never include raw CLI output: upstream can log session details and authorization codes.
    log=(r.stderr+'\n'+r.stdout).lower()
    if 'no module named' in log or 'modulenotfounderror' in log:
        return 'Falta una dependencia del motor Epic. Ejecuta Iniciar_GameVault.bat.'
    if 'eoferror' in log or 'authorizationcode' in log or 'webview login attempt failed' in log:
        return 'No se completó el inicio de sesión gráfico de Epic. Cierra la ventana de Epic y vuelve a vincular la cuenta.'
    if 'login failed' in log or 'invalidcredentials' in log or 'not logged in' in log or 'invalid_grant' in log:
        return 'Epic rechazó la sesión. Vincula tu cuenta desde Ajustes.'
    if 'timeout' in log or 'connectionerror' in log or 'connection refused' in log:
        return 'No se pudo contactar con Epic. Comprueba tu conexión.'
    if 'unrecognized arguments' in log:
        return 'El motor Epic no reconoce el comando solicitado.'
    return 'El motor Epic terminó con un error (código '+str(r.returncode)+'). No se modificó la biblioteca.'

def epic_auth():
    if os.name!='nt': raise ValueError('Esta integración requiere Windows.')
    with EPIC_LOCK:
        cmd=legendary_cmd()[:-1]+['--epic-login']
        try:
            r=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding="utf-8",errors="replace",timeout=600,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except subprocess.TimeoutExpired:
            raise ValueError('Epic E20: la ventana de inicio de sesión caducó.') from None
        except OSError:
            raise ValueError('Epic E19: no se pudo iniciar el motor interno.') from None
        errors={21:'no se pudo cargar el módulo de autenticación',22:'el motor no reconoce WebView2',23:'Epic ha deshabilitado temporalmente el inicio gráfico en este motor',24:'la ventana se cerró sin autorización confirmada',25:'la sesión no pasó la verificación',26:'fallo interno al abrir o verificar la sesión'}
        if r.returncode:
            detail=''
            for line in (r.stdout or '').splitlines():
                try:
                    d=json.loads(line)
                    stage=d.get('stage',''); kind=d.get('type','')
                    if stage in ('cargar motor','inicializar motor','verificar sesión existente','cargar ventana gráfica','comprobar versión del motor','abrir ventana de Epic','validar nueva sesión'):
                        detail=' Etapa: '+stage+'.'
                        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,80}',kind): detail+=' Tipo: '+kind+'.'
                except (ValueError,AttributeError,TypeError): pass
            raise ValueError(f'Epic E{r.returncode}: '+errors.get(r.returncode,'el proceso de autenticación terminó inesperadamente')+'.'+detail)
        return {}

def epic_rows(data):
    if not isinstance(data,list): raise ValueError('Respuesta de Legendary no válida.')
    out=[]
    for a in data:
        if not isinstance(a,dict): continue
        m=a.get('metadata') or {}
        if not isinstance(m,dict): m={}
        # Legendary serializes instance attributes, not all computed properties.
        assets=a.get('asset_infos') or a.get('asset_info') or {}
        if not isinstance(assets,dict): assets={}
        asset=assets.get('Windows') or assets.get('windows') or assets
        if not isinstance(asset,dict): asset={}
        releases=m.get('releaseInfo') or []
        release=next((r for r in releases if isinstance(r,dict) and 'Windows' in (r.get('platform') or [])),{})
        i=a.get('app_name') or a.get('appName') or asset.get('app_name') or asset.get('appName') or release.get('appId')
        name=a.get('app_title') or a.get('title') or a.get('appTitle') or m.get('title')
        if a.get('is_dlc') is True: continue
        if not isinstance(i,str) or not re.fullmatch(r'[\w.-]+',i) or not isinstance(name,str) or not name.strip(): continue
        cats={x.get('path') for x in (m.get('categories') or []) if isinstance(x,dict)}
        # Epic assigns both 'games' and 'applications' to ordinary executable games.
        # Legendary list-games already separates DLC into the nested dlcs array.
        if m.get('mainGameItem') or m.get('namespace')=='ue': continue
        if 'games' not in cats and cats.intersection({'assets','plugins','mods','projects'}): continue
        images=[x for x in (m.get('keyImages') or []) if isinstance(x,dict) and str(x.get('url','')).startswith('https://')]
        images.sort(key=lambda x: x.get('type') not in ('DieselGameBoxTall','OfferImageTall','DieselStoreFrontTall'))
        ns=m.get('namespace') or asset.get('namespace'); item=m.get('id') or asset.get('catalog_item_id'); artifact=f'{ns}:{item}:{i}' if ns and item else i
        out.append(dict(id='epic:'+i,name=name,platform='Epic Games',installed=0,target='com.epicgames.launcher://apps/'+quote(artifact,safe='')+'?action=launch&silent=true',cover=images[0]['url'] if images else '',source='epic',hours=None))
    return out

def epic_library():
    with EPIC_LOCK:
        r=_epic_command(['list-games','--json','--force-refresh'],600)
        if r.returncode: raise ValueError(_epic_error(r))
        raw=r.stdout.lstrip('\ufeff').strip()
        try:
            data=json.loads(raw)
        except json.JSONDecodeError:
            # Some versions print informational lines before the JSON list.
            data=None
            decoder=json.JSONDecoder()
            for match in re.finditer(r'(?m)^\s*\[',raw):
                try:
                    candidate,_=decoder.raw_decode(raw,match.end()-1)
                    if isinstance(candidate,list) and all(isinstance(a,dict) for a in candidate): data=candidate; break
                except json.JSONDecodeError: continue
            if data is None: raise ValueError('Epic no devolvió una lista JSON válida. No se modificó la biblioteca. (Salida '+str(len(raw))+' caracteres).') from None
        if not isinstance(data,list): raise ValueError('Epic devolvió un formato de biblioteca no reconocido.')
        if not data: raise ValueError('Epic devolvió una biblioteca vacía tras actualizar. Comprueba que la cuenta vinculada es la correcta; no se modificaron los juegos. (E27)')
        rows=epic_rows(data)
        if data and not rows:
            # Report field names only, never raw metadata or credentials.
            fields=sorted({k for a in data[:5] if isinstance(a,dict) for k in a if isinstance(k,str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,40}',k)})
            raise ValueError('Epic devolvió '+str(len(data))+' elementos, pero ninguno pudo convertirse en juego. Campos: '+', '.join(fields)+'. No se modificó la biblioteca.')
        return rows

def gog_cache_path():
    return Path(os.environ.get('PROGRAMDATA',r'C:\ProgramData'))/'GOG.com/Galaxy/storage/galaxy-2.0.db'

def gog_rows(path):
    if not path.is_file(): raise ValueError('No se encuentra la biblioteca local de GOG Galaxy. Instala Galaxy, inicia sesión y espera a que sincronice.')
    con=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)
    try:
        rows=con.execute("SELECT DISTINCT p.releaseKey,t.type,p.value FROM ProductPurchaseDates d JOIN GamePieces p ON d.gameReleaseKey=p.releaseKey JOIN GamePieceTypes t ON t.id=p.gamePieceTypeId WHERE p.releaseKey LIKE 'gog_%' AND t.type IN ('title','originalTitle','originalImages')").fetchall()
    except sqlite3.Error: raise ValueError('Formato de caché de GOG Galaxy no reconocido. No se modificó la biblioteca.') from None
    finally: con.close()
    items={}
    for key,typ,val in rows:
        if not re.fullmatch(r'gog_\d+',key): continue
        try: v=json.loads(val)
        except (ValueError,TypeError): continue
        if isinstance(v,dict): items.setdefault(key,{})[typ]=v
    out=[]
    for key,v in items.items():
        i=key[4:]; name=(v.get('originalTitle') or v.get('title') or {}).get('title'); imgs=v.get('originalImages',{})
        cover=imgs.get('verticalCover') or imgs.get('vertical') or ''
        from gog_direct import cover_url
        cover=cover_url(cover)
        if not isinstance(cover,str) or not cover.startswith('https://'): cover=''
        if not name or gog_excluded(name): continue
        out.append(dict(id='gog:'+i,name=name,platform='GOG',installed=0,target='gog-library:'+i,cover=cover,source='gog',hours=None))
    return out

def gog_installed():
    if os.name!='nt': return []
    import winreg
    out={}
    for hive in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
            try:
                with winreg.OpenKey(hive,r'SOFTWARE\GOG.com\Games',0,winreg.KEY_READ|view) as root:
                    for n in range(winreg.QueryInfoKey(root)[0]):
                        i=winreg.EnumKey(root,n)
                        if not i.isdigit(): continue
                        try:
                            with winreg.OpenKey(root,i) as k:
                                def get(field):
                                    try: return winreg.QueryValueEx(k,field)[0]
                                    except OSError: return ''
                                name=get('gameName'); loc=Path(get('path')); exe=get('exe')
                                p=Path(exe) if exe else None
                                if p and not p.is_absolute(): p=loc/p
                                if name and p and p.is_file() and p.suffix.lower()=='.exe':
                                    out[i]=dict(id='gog:'+i,name=name,platform='GOG',installed=1,target=str(p),cover='',source='gog',hours=None)
                        except OSError: continue
            except OSError: continue
    return list(out.values())


def gog_excluded(name):
    from gog_direct import non_game
    return non_game(name) or bool(re.search(r'(?i)\bamazon\s+(?:prime|luna|games|gaming)\b|\bprime gaming\b',name))

def galaxy_client():
    if os.name != 'nt': return None
    import winreg
    for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
        for hive in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive,r'SOFTWARE\GOG.com\GalaxyClient',0,winreg.KEY_READ|view) as key:
                    for field in ('clientExecutable','paths','path','installPath'):
                        try: value=winreg.QueryValueEx(key,field)[0]
                        except OSError: continue
                        if not isinstance(value,str): continue
                        p=Path(value.strip('"'))
                        if p.is_dir(): p=p/'GalaxyClient.exe'
                        if p.is_file() and p.name.lower()=='galaxyclient.exe': return p
            except OSError: pass
    for env in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
        if os.environ.get(env):
            p=Path(os.environ[env])/'GOG Galaxy'/'GalaxyClient.exe'
            if p.is_file(): return p
    return None

def galaxy_install(game_id):
    if not re.fullmatch(r'\d+',game_id): raise ValueError('Identificador GOG inválido.')
    client=galaxy_client()
    if not client: raise ValueError('No se encuentra GOG Galaxy. Abre o instala el cliente oficial de escritorio.')
    # Start the desktop client and open its native game page before requesting installation.
    subprocess.Popen([str(client)],cwd=str(client.parent))
    time.sleep(5)
    try:
        os.startfile('goggalaxy://openGameView/'+game_id)
    except OSError:
        pass  # Some installations do not register the URI handler.
    time.sleep(3)
    subprocess.Popen([str(client),'/gameId='+game_id,'/command=installGame'],cwd=str(client.parent))
    time.sleep(3)
    try:
        os.startfile('goggalaxy://openGameView/'+game_id)
    except OSError:
        pass
