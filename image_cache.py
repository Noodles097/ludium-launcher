"""Bounded local cache for public artwork from recognised game CDNs."""
import hashlib, os, re, tempfile, threading, time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

HOSTS={'shared.fastly.steamstatic.com','shared.akamai.steamstatic.com','cdn.cloudflare.steamstatic.com','cdn.akamai.steamstatic.com','steamcdn-a.akamaihd.net','images.igdb.com','cdn.cloudflare.steamstatic.com','cdn.steamstatic.com','cdn1.epicgames.com','cdn2.epicgames.com','cdn-1.gamerpower.com','cdn2.steamgriddb.com','cdn.steamgriddb.com','store-images.s-microsoft.com','images-eds-ssl.xboxlive.com','images.gog.com'}
LIMIT=512*1024**2
MAX_IMAGE=12*1024**2
TTL=45*86400
LOCK=threading.RLock()
SLOTS=threading.BoundedSemaphore(4)
ACTIVE=set()
FAILED={}

def allowed(url):
    try:
        u=urlsplit(url)
        return len(url)<=2048 and u.scheme=='https' and not u.username and not u.password and u.port in (None,443) and not u.fragment and (u.hostname in HOSTS or bool(re.fullmatch(r'images-\d+\.gog\.com',u.hostname or '')))
    except ValueError: return False

class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not allowed(newurl): raise ValueError('Redirección de imagen no permitida.')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def mime(raw):
    if raw.startswith(b'\xff\xd8\xff'): return 'image/jpeg'
    if raw.startswith(b'\x89PNG\r\n\x1a\n'): return 'image/png'
    if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP': return 'image/webp'
    if raw.startswith((b'GIF87a',b'GIF89a')): return 'image/gif'
    return None

def directory(data):
    p=Path(data)/'image_cache'; p.mkdir(parents=True,exist_ok=True); return p

def files(data):
    for p in directory(data).glob('*.img'):
        if re.fullmatch(r'[a-f0-9]{64}\.img',p.name) and not p.is_symlink():
            try: yield p,p.stat()
            except FileNotFoundError: pass

def stats(data):
    with LOCK:
        rows=list(files(data))
        return {'count':len(rows),'bytes':sum(s.st_size for _,s in rows),'limit':LIMIT}

def clear(data):
    with LOCK:
        for p,_ in files(data): p.unlink(missing_ok=True)
        FAILED.clear()
        return stats(data)

def prune(data):
    now=time.time()
    with LOCK:
        rows=sorted(files(data),key=lambda x:x[1].st_mtime)
        total=sum(s.st_size for _,s in rows)
        for p,s in rows:
            if total>LIMIT or now-s.st_mtime>TTL:
                p.unlink(missing_ok=True); total-=s.st_size

def get(data,url):
    if not allowed(url): return None
    path=directory(data)/(hashlib.sha256(url.encode()).hexdigest()+'.img')
    with LOCK:
        if path.is_file() and not path.is_symlink():
            try:
                if path.stat().st_size>MAX_IMAGE: raise OSError("Caché demasiado grande")
                raw=path.read_bytes()
                if len(raw)<=MAX_IMAGE and mime(raw):
                    if time.time()-path.stat().st_mtime>3600: os.utime(path,None)
                    return raw,mime(raw)
            except OSError: pass
        if FAILED.get(url,0)>time.monotonic() or url in ACTIVE: return None
        ACTIVE.add(url)
    try:
        if not SLOTS.acquire(timeout=6): return None
        try:
            with build_opener(Redirect()).open(Request(url,headers={'User-Agent':'Ludium/0.29','Accept':'image/*'}),timeout=7) as r:
                if not allowed(r.geturl()): return None
                raw=r.read(MAX_IMAGE+1)
            typ=mime(raw)
            if not typ or len(raw)>MAX_IMAGE: raise ValueError('Imagen no válida.')
            with LOCK, tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
                temp=Path(out.name); out.write(raw); out.close()
                try: os.replace(temp,path)
                finally: temp.unlink(missing_ok=True)
                prune(data)
            return raw,typ
        finally: SLOTS.release()
    except Exception:
        with LOCK:
            if len(FAILED)>1000: FAILED.clear()
            FAILED[url]=time.monotonic()+300
        return None
    finally:
        with LOCK: ACTIVE.discard(url)
