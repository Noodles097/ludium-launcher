"""Local updater, using a user-selected trusted public GitHub repository."""
import hashlib, json, os, re, subprocess, sys, tempfile, threading
from pathlib import Path
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError
VERSION='0.30.0'
DEFAULT_REPO='Noodles097/ludium-launcher'  # Set in the source before building the first distributed installer.
MAX_SIZE=1024**3
LOCK=threading.Lock()

def version(s):
    m=re.fullmatch(r'v?(\d{1,6})\.(\d{1,6})(?:\.(\d{1,6}))?',s or '')
    if not m: raise ValueError('Versión no válida.')
    return tuple(int(x or 0) for x in m.groups())

def repo_name(s):
    s=str(s or '').strip().removeprefix('https://github.com/').rstrip('/')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}',s) or s.split('/')[1] in ('.','..'): raise ValueError('Indica un repositorio público de confianza: usuario/repositorio.')
    return s

def config(data):
    p=Path(data)/'update_settings.json'
    if not p.exists(): return {'repo':DEFAULT_REPO,'automatic':True}
    return json.loads(p.read_text(encoding='utf-8'))

def save(data,repo,automatic):
    p=Path(data)/'update_settings.json'; p.parent.mkdir(parents=True,exist_ok=True)
    result={'repo':repo_name(repo) if repo else '', 'automatic':bool(automatic)}
    tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(result),encoding='utf-8'); os.replace(tmp,p)
    return result

def release(repo, payload):
    repo=repo_name(repo); tag=payload.get('tag_name',''); v=version(tag)
    if payload.get('draft') or payload.get('prerelease') or v<=version(VERSION): return {'available':False,'current':VERSION}
    for a in payload.get('assets',[]):
        if a.get('name')!='Ludium_Setup.exe' or a.get('state')!='uploaded': continue
        expected=f'https://github.com/{repo}/releases/download/{tag}/Ludium_Setup.exe'
        digest=a.get('digest') or ''; size=a.get('size')
        if a.get('browser_download_url')!=expected or not re.fullmatch(r'sha256:[a-f0-9]{64}',digest) or type(size) is not int or not 0<size<=MAX_SIZE: raise ValueError('El instalador no tiene datos de integridad válidos.')
        return {'available':True,'current':VERSION,'tag':tag,'url':expected,'sha256':digest[7:],'size':size,'notes':str(payload.get('body') or '')[:6000]}
    raise ValueError('La versión publicada no contiene Ludium_Setup.exe.')

def check(repo):
    repo=repo_name(repo)
    req=Request(f'https://api.github.com/repos/{repo}/releases/latest',headers={'User-Agent':'Ludium-Updater','Accept':'application/vnd.github+json'})
    try:
        with urlopen(req,timeout=15) as r: payload=json.loads(r.read(2_000_000))
    except HTTPError as e:
        if e.code==404: return {'available':False,'current':VERSION,'message':'No hay una publicación pública disponible todavía.'}
        raise ValueError(f'GitHub no respondió correctamente ({e.code}).') from None
    return release(repo,payload)

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urlsplit(newurl)
        if u.scheme!='https' or u.hostname not in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com') or u.username or u.password or u.port not in (None,443): raise ValueError('Redirección de descarga no permitida.')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download(info,folder):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='Ludium-',suffix='.exe',dir=folder); path=Path(name)
    try:
        h=hashlib.sha256(); total=0
        with os.fdopen(fd,'wb') as out, build_opener(SafeRedirect()).open(Request(info['url'],headers={'User-Agent':'Ludium-Updater'}),timeout=45) as r:
            while chunk:=r.read(1024*1024):
                total+=len(chunk)
                if total>info['size']: raise ValueError('Tamaño de descarga incorrecto.')
                h.update(chunk); out.write(chunk)
        if total!=info['size'] or h.hexdigest()!=info['sha256']: raise ValueError('La integridad SHA-256 del instalador no coincide.')
        return path
    except BaseException:
        path.unlink(missing_ok=True); raise

def install(data,tag):
    if os.name!='nt' or not getattr(sys,'frozen',False): raise ValueError('Instala primero Ludium desde su EXE de Windows.')
    if not LOCK.acquire(blocking=False): raise ValueError('Ya hay una actualización en curso.')
    try:
        info=check(config(data)['repo'])
        if not info.get('available') or info['tag']!=tag: raise ValueError('La versión ha cambiado. Comprueba de nuevo.')
        p=download(info,Path(data)/'updates')
        # Interactive Inno Setup handles closing the application and preserves user data.
        try: subprocess.Popen([str(p)],cwd=str(p.parent),shell=False)
        except BaseException: p.unlink(missing_ok=True); raise
        return {'ok':True}
    finally: LOCK.release()


CHANGELOG = {
    '0.30.0': 'Estadísticas de actividad, sesiones corregibles, filtros y orden de la biblioteca.',
    '0.29.0': 'Copias con imágenes, restauración segura, caché persistente, mejoras de segundo plano e historial de versiones.',
    '0.28.0': 'Inicio, notificaciones, fichas y ejecución en segundo plano.',
    '0.27.0': 'Actualizaciones integradas desde GitHub.'
}

def history(data):
    path=Path(data)/'version_history.json'
    try:
        entries=json.loads(path.read_text(encoding='utf-8'))
        return entries if isinstance(entries,list) else []
    except (OSError,ValueError): return []

def record_version(data):
    from datetime import datetime,timezone
    import backups
    entries=history(data)
    if not entries or entries[0].get('version')!=VERSION:
        entries.insert(0,{'version':VERSION,'opened':datetime.now(timezone.utc).isoformat(),'notes':CHANGELOG.get(VERSION,'Versión instalada.')})
        backups.atomic_json(Path(data)/'version_history.json',entries[:50])
