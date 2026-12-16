"""EA local integration. No credentials or private cache decryption."""
import os, re, json, sqlite3
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET

ID = re.compile(r'[A-Za-z0-9._:-]{1,160}')
def valid_id(value):
    return isinstance(value,str) and bool(ID.fullmatch(value))

def target(ids, install=False):
    ids=list(dict.fromkeys(i for i in ids if valid_id(i)))
    if not ids: return ''
    return 'origin2://game/launch/?offerIds='+quote(','.join(ids),safe=',')+('&autoDownload=1' if install else '')

def is_trial(name):
    return bool(re.search(r"(?i)\(\s*(?:trial|prueba|demo)\s*\)\s*$|\s[-–]\s(?:trial|prueba|demo)\s*$", name))

def row(ident,name,installed,ids=(),cover=''):
    return dict(id='ea:'+ident,name=name,platform='EA',installed=int(installed),target=target(ids,not installed),cover=cover,source='ea',hours=None)

def roots():
    if os.name!='nt': return []
    import winreg
    result=set()
    for var in ('ProgramFiles','ProgramFiles(x86)'):
        if os.environ.get(var): result.add(Path(os.environ[var])/'EA Games')
    for hive in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
            for key in (r'SOFTWARE\EA Games',r'SOFTWARE\Electronic Arts\EA Games',r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'):
                try:
                    with winreg.OpenKey(hive,key,0,winreg.KEY_READ|view) as k:
                        for n in range(winreg.QueryInfoKey(k)[0]):
                            try:
                                with winreg.OpenKey(k,winreg.EnumKey(k,n)) as sub:
                                    for field in ('Install Dir','InstallLocation','InstallDir'):
                                        try:
                                            p=winreg.QueryValueEx(sub,field)[0]
                                            if isinstance(p,str) and p.strip(): result.add(Path(p.strip('"')))
                                        except OSError: pass
                            except OSError: pass
                except OSError: pass
    return sorted(result,key=str)

def installed(places=None):
    found={}
    for base in roots() if places is None else places:
        base=Path(base)
        if not base.is_dir(): continue
        try: dirs=[base]+[p for p in base.iterdir() if p.is_dir()]
        except OSError: continue
        for folder in dirs:
            path=folder/'__Installer'/'installerdata.xml'
            try:
                if not path.is_file() or path.stat().st_size>4_000_000: continue
                tree=ET.parse(path)
                tags={}
                for e in tree.iter():
                    tag=e.tag.rsplit('}',1)[-1].lower()
                    if e.text and e.text.strip(): tags.setdefault(tag,[]).append(e.text.strip())
                content=[v for v in tags.get('contentid',[]) if valid_id(v)]
                offers=[v for v in tags.get('offerid',[]) if valid_id(v)]
                if not content: continue
                name=next(iter(tags.get('gametitle',[]) or tags.get('displayname',[]) or tags.get('title',[])),folder.name)
                ident=(offers or content)[0]
                found[ident]=row(ident,name,True,content)
            except (OSError,ET.ParseError): continue
    return list(found.values())

def galaxy_library(path):
    """Optional existing Galaxy EA integration, never imports native GOG titles."""
    if not path.is_file(): return []
    con=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)
    try:
        data=con.execute("SELECT DISTINCT p.releaseKey,t.type,p.value FROM ProductPurchaseDates d JOIN GamePieces p ON d.gameReleaseKey=p.releaseKey JOIN GamePieceTypes t ON t.id=p.gamePieceTypeId WHERE t.type IN ('title','originalTitle','originalImages')").fetchall()
    except sqlite3.Error: return []
    finally: con.close()
    items={}
    for key,typ,val in data:
        m=re.fullmatch(r'(?:origin|ea|eaapp)_(.+)',key or '',re.I)
        if not m or not valid_id(m[1]): continue
        try: v=json.loads(val)
        except (ValueError,TypeError): continue
        if isinstance(v,dict): items.setdefault(m[1],{})[typ]=v
    result=[]
    for ident,v in items.items():
        name=(v.get('originalTitle') or v.get('title') or {}).get('title')
        if not isinstance(name,str) or not name.strip() or is_trial(name): continue
        imgs=v.get('originalImages',{}); cover=imgs.get('verticalCover') or imgs.get('vertical') or ''
        if not isinstance(cover,str) or not cover.startswith('https://'): cover=''
        # Galaxy may expose an offer ID rather than the content ID EA App expects.
        # Request installation experimentally; EA App must validate the identifier.
        result.append(row(ident,name,False,(ident,),cover))
    return result

def library(cache):
    local=installed(); cached=galaxy_library(cache)
    rows={g['id']:g for g in cached}
    for g in local:
        old=rows.get(g['id'],{})
        rows[g['id']]={**g,'cover':old.get('cover','') or g['cover']}
    if not rows: raise ValueError('EA: no se detectaron instalaciones ni una biblioteca EA vinculada en la caché de Galaxy. No se modificó tu biblioteca.')
    return list(rows.values()),len(local),len(cached)

def launch(uri):
    if not re.fullmatch(r'origin2://game/launch/\?offerIds=[A-Za-z0-9._%,:-]+(?:&autoDownload=1)?',uri): raise ValueError('Identificador EA inválido.')
    if os.name!='nt': raise ValueError('EA App requiere Windows.')
    try: os.startfile(uri)
    except OSError: raise ValueError('Windows no encuentra el protocolo de EA App. Abre el cliente oficial y comprueba su instalación.') from None
