"""Local snapshots; restore only on the next launch, before workers start."""
import json, os, re, shutil, sqlite3, tempfile, threading, zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

LOCK = threading.RLock()
NAME = re.compile(r'(auto|manual|safety)-\d{8}-\d{6}-\d{6}\.zip')
COVER = re.compile(r'covers/[a-f0-9]{64}\.(jpg|png|webp)')
MAX_TOTAL = 2 * 1024**3
MAX_DB = 512 * 1024**2
MAX_COVER = 15 * 1024**2

def folder(data):
    p = Path(data)/'backups'
    p.mkdir(parents=True, exist_ok=True)
    return p

def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            out.write(json.dumps(value, ensure_ascii=False).encode())
        except BaseException:
            out.close(); temp.unlink(missing_ok=True); raise
    try: os.replace(temp,path)
    finally: temp.unlink(missing_ok=True)

def create(data, kind='manual'):
    data = Path(data)
    if kind not in ('manual','auto','safety'): raise ValueError('Tipo de copia no válido.')
    with LOCK, tempfile.TemporaryDirectory(dir=folder(data)) as temp:
        dest=folder(data)/(kind+'-'+datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')+'.zip')
        temp=Path(temp); snapshot=temp/'library.sqlite3'
        with closing(sqlite3.connect(data/'library.sqlite3', timeout=15)) as source, closing(sqlite3.connect(snapshot)) as target:
            source.backup(target)
            count=target.execute('SELECT count(*) FROM games').fetchone()[0]
        if snapshot.stat().st_size>MAX_DB: raise ValueError('Base de datos demasiado grande.')
        covers=[]
        for p in (data/'covers').glob('*'):
            if p.is_file() and not p.is_symlink() and COVER.fullmatch('covers/'+p.name) and p.stat().st_size<=MAX_COVER: covers.append(p)
        if sum(p.stat().st_size for p in covers)+snapshot.stat().st_size>MAX_TOTAL: raise ValueError('La copia supera 2 GB.')
        manifest={'format':1,'created':datetime.now(timezone.utc).isoformat(),'kind':kind,'games':count,'covers':len(covers)}
        import background
        prefs=background.config(data)
        # Registry startup and updater trust settings are machine-local and never restored.
        prefs={k:prefs[k] for k in ('close_to_tray','sync','sync_hours')}
        archive=temp/'snapshot.zip'
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            z.write(snapshot,'library.sqlite3')
            z.writestr('manifest.json',json.dumps(manifest))
            z.writestr('preferences.json',json.dumps(prefs))
            for p in covers: z.write(p,'covers/'+p.name)
        os.replace(archive,dest)
        if kind=='auto':
            for old in sorted(folder(data).glob('auto-*.zip'),reverse=True)[7:]:
                if NAME.fullmatch(old.name): old.unlink(missing_ok=True)
        return {'file':dest.name,**manifest,'bytes':dest.stat().st_size}

def inspect(path):
    with zipfile.ZipFile(path) as z:
        names=set(); total=0
        for i in z.infolist():
            n=i.filename
            if n in names or not (n in ('library.sqlite3','manifest.json','preferences.json') or COVER.fullmatch(n)): raise ValueError('Contenido de copia no permitido.')
            names.add(n); total+=i.file_size
            limit=MAX_DB if n=='library.sqlite3' else MAX_COVER if COVER.fullmatch(n) else 8192
            if i.file_size>limit or total>MAX_TOTAL or i.flag_bits & 1: raise ValueError('Copia demasiado grande o cifrada.')
        if not {'library.sqlite3','manifest.json','preferences.json'}<=names: raise ValueError('Copia incompleta.')
        m=json.loads(z.read('manifest.json'))
        if not isinstance(m,dict) or m.get('format')!=1: raise ValueError('Formato de copia no compatible.')
        prefs=json.loads(z.read('preferences.json'))
        if not isinstance(prefs,dict) or set(prefs)!={'close_to_tray','sync','sync_hours'} or type(prefs['close_to_tray']) is not bool or type(prefs['sync']) is not bool or prefs['sync_hours'] not in (6,12,24): raise ValueError('Preferencias no válidas.')
        return {**m,'bytes':Path(path).stat().st_size}

def list_backups(data):
    rows=[]
    for p in sorted(folder(data).glob('*.zip'),key=lambda p:p.stat().st_mtime,reverse=True):
        if not NAME.fullmatch(p.name) or p.is_symlink(): continue
        try: rows.append({**inspect(p),'file':p.name})
        except (OSError,ValueError,zipfile.BadZipFile,RuntimeError): continue
    status=Path(data)/'restore_result.json'
    try: result=json.loads(status.read_text(encoding='utf-8'))
    except (OSError,ValueError): result=None
    return {'backups':rows,'pending':(Path(data)/'restore_pending.zip').exists(),'result':result}

def schedule(data,name):
    data=Path(data)
    if not isinstance(name,str) or not NAME.fullmatch(name): raise ValueError('Nombre de copia no válido.')
    with LOCK:
        source=folder(data)/name
        if not source.is_file() or source.is_symlink(): raise ValueError('Copia no encontrada.')
        inspect(source)
        pending=data/'restore_pending.zip'
        if pending.exists(): raise ValueError('Ya hay una restauración pendiente.')
        with tempfile.TemporaryDirectory(dir=data) as tmp:
            candidate=Path(tmp)/'restore.zip'
            shutil.copyfile(source,candidate)
            inspect(candidate)
            os.replace(candidate,pending)
        return {'pending':True}

def apply_pending(data):
    data=Path(data); pending=data/'restore_pending.zip'
    if not pending.exists(): return None
    with LOCK:
        safety=None
        try:
            inspect(pending)
            with tempfile.TemporaryDirectory(dir=data) as tmp, zipfile.ZipFile(pending) as z:
                tmp=Path(tmp); snapshot=tmp/'library.sqlite3'
                with z.open('library.sqlite3') as src, snapshot.open('wb') as out: shutil.copyfileobj(src,out)
                with closing(sqlite3.connect(snapshot)) as source:
                    if source.execute('PRAGMA quick_check').fetchall()!=[('ok',)]: raise ValueError('Base de datos dañada.')
                    if not {'id','name','platform','status','notes'}<={r[1] for r in source.execute('PRAGMA table_info(games)')}: raise ValueError('Base de datos incompatible.')
                    # Never replace current data until a recovery snapshot exists.
                    safety=create(data,'safety')['file'] if (data/'library.sqlite3').exists() else None
                    covers=data/'covers'; covers.mkdir(exist_ok=True)
                    staged=[]
                    for n in z.namelist():
                        if not COVER.fullmatch(n): continue
                        target=covers/Path(n).name
                        stage=tmp/target.name
                        with z.open(n) as src, stage.open('wb') as out: shutil.copyfileobj(src,out)
                        # Names are content hashes. Reject corrupt or tampered images.
                        import hashlib
                        if hashlib.sha256(stage.read_bytes()).hexdigest()!=target.stem: raise ValueError('Carátula dañada en la copia.')
                        staged.append((stage,target))
                    for stage,target in staged: os.replace(stage,target)
                    import background
                    prefs={**background.config(data),**json.loads(z.read('preferences.json'))}
                    with closing(sqlite3.connect(data/'library.sqlite3',timeout=15)) as target:
                        source.backup(target)
                    atomic_json(data/'background.json',prefs)
            result={'ok':True,'message':'Copia restaurada.','safety':safety}
        except Exception as e:
            result={'ok':False,'message':'No se completó la restauración: '+str(e),'safety':safety}
        # Never silently repeat a failed or completed restore.
        pending.unlink(missing_ok=True)
        atomic_json(data/'restore_result.json',result)
        return result

def daily(data):
    with LOCK:
        now=datetime.now(timezone.utc).strftime('%Y%m%d')
        if any(folder(data).glob('auto-'+now+'-*.zip')): return None
        return create(data,'auto')
