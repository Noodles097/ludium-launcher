"""Experimental GOG account connector; uses the publicly known Galaxy OAuth client."""
import json, os, re, threading, subprocess, sys, time
from pathlib import Path
from urllib.parse import urlencode, urlsplit, parse_qs
from urllib.request import Request, urlopen
import credentials
CLIENT='46899977096215655'
CLIENT_SECRET='9d85c43b1482497dbbce61f6e4aa173a433796eeae2ca8c5f6129f2dc4de46d9'
REDIRECT='https://embed.gog.com/on_login_success?origin=client'
LOCK=threading.Lock()
def auth_path(): return Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/'GameVault'/'gog.dpapi'
def login_url():
    return 'https://auth.gog.com/auth?'+urlencode(dict(client_id=CLIENT,redirect_uri=REDIRECT,response_type='code',layout='client2'))

def graphical_login():
    # Separate private WebView2 window; no GameVault JS bridge on the remote page.
    import webview
    result={'ok':False}; closed=threading.Event()
    window=webview.create_window('GameVault · Iniciar sesión en GOG',login_url(),width=650,height=780,min_size=(450,500))
    window.events.closed += lambda: closed.set()
    def monitor():
        deadline=time.monotonic()+540
        while not closed.is_set() and time.monotonic()<deadline:
            try: url=window.get_current_url() or ''
            except Exception: url=''
            try: parse_code(url)
            except ValueError:
                closed.wait(.25); continue
            try:
                connect(url); result['ok']=True
            except Exception: result['error']=True
            finally:
                window.destroy()
            return
        if not closed.is_set(): window.destroy()
    webview.start(monitor,gui='edgechromium',debug=False,private_mode=True)
    return 0 if result['ok'] else 3 if result.get('error') else 2

LOGIN_LOCK=threading.Lock()
def open_login():
    if os.name!='nt': raise ValueError('La vinculación gráfica de GOG requiere Windows.')
    if not LOGIN_LOCK.acquire(blocking=False): raise ValueError('Ya hay una ventana de GOG abierta.')
    try:
        if getattr(sys,'frozen',False): cmd=[str(Path(sys.executable).parent/'worker'/'GameVaultWorker.exe')]
        else: cmd=[str(Path(sys.executable).with_name('python.exe')),str(Path(__file__).resolve().parent/'worker.py')]
        try: r=subprocess.run(cmd+['--gog-login'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=600,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except (OSError,subprocess.TimeoutExpired): raise ValueError('No se pudo completar la ventana de GOG. Comprueba WebView2 y vuelve a intentarlo.') from None
        if r.returncode==2: raise ValueError('Inicio de sesión GOG cancelado o caducado.')
        if r.returncode or not auth_path().exists(): raise ValueError('No se pudo vincular GOG. Vuelve a intentarlo.')
        return {}
    finally: LOGIN_LOCK.release()

def non_game(name):
    return bool(re.search(r'(?i)\bdiscount code\b|\bpromo(?:tional)? code\b|^game overlay 2$|^cyberpunk 2077 redmod$',name.strip()))

def cover_url(image):
    if not isinstance(image,str): return ''
    image=image.strip()
    if re.fullmatch(r'[a-fA-F0-9]{32,128}',image): image='https://images.gog.com/'+image
    if image.startswith('//'): image='https:'+image
    u=urlsplit(image)
    if u.scheme!='https' or not u.hostname: return ''
    if re.fullmatch(r'images(?:-\d+)?\.gog\.com',u.hostname) and re.fullmatch(r'/[a-fA-F0-9]{32,128}',u.path):
        return image.rstrip('/')+'_glx_vertical_cover.webp'
    return image
def request(url, params, token=None):
    try:
        req=Request(url+'?'+urlencode(params),headers={'Accept':'application/json', **({'Authorization':'Bearer '+token} if token else {})})
        with urlopen(req,timeout=30) as r: return json.load(r)
    except Exception: raise ValueError('GOG no respondió correctamente. Comprueba la conexión o vuelve a vincular la cuenta.') from None
def parse_code(value):
    u=urlsplit(value.strip())
    if u.scheme!='https' or u.netloc!='embed.gog.com' or u.path!='/on_login_success': raise ValueError('Pega la dirección final de GOG después de iniciar sesión.')
    code=parse_qs(u.query).get('code',[''])[0]
    if not code or len(code)>4096: raise ValueError('No se encontró el código de autorización de GOG.')
    return code
def exchange(**params):
    result=request('https://auth.gog.com/token',dict(client_id=CLIENT,client_secret=CLIENT_SECRET,**params))
    if not isinstance(result,dict) or not result.get('access_token') or not result.get('refresh_token'): raise ValueError('GOG no autorizó la sesión. Vuelve a vincular la cuenta.')
    p=auth_path(); p.parent.mkdir(parents=True,exist_ok=True); tmp=p.with_suffix('.tmp'); tmp.write_bytes(credentials.crypt(json.dumps({'refresh_token':result['refresh_token']}).encode(),True)); os.replace(tmp,p)
    return result['access_token']
def connect(value):
    with LOCK: exchange(grant_type='authorization_code',code=parse_code(value),redirect_uri=REDIRECT)
    return {}
def library():
    with LOCK:
        p=auth_path()
        if not p.exists(): raise ValueError('Vincula GOG desde Ajustes.')
        try: refresh=json.loads(credentials.crypt(p.read_bytes(),False))['refresh_token']
        except Exception: raise ValueError('No se puede leer la sesión GOG. Vuelve a vincularla.') from None
        token=exchange(grant_type='refresh_token',refresh_token=refresh)
        return fetch_library(token)
def fetch_library(token):
    out={}
    for page in range(1,501):
        data=request('https://embed.gog.com/account/getFilteredProducts',{'mediaType':1,'page':page},token)
        if not isinstance(data,dict) or not isinstance(data.get('products'),list) or not isinstance(data.get('totalPages'),int): raise ValueError('Formato de biblioteca GOG no reconocido.')
        for p in data['products']:
            if not isinstance(p,dict): continue
            i=str(p.get('id','')); name=p.get('title'); image=p.get('image') or ''
            if not re.fullmatch(r'\d+',i) or not isinstance(name,str) or not name or p.get('isGame') is False or non_game(name): continue
            image=cover_url(image)
            out[i]=dict(id='gog:'+i,name=name,platform='GOG',installed=0,target='gog-library:'+i,cover=image,source='gog',hours=None)
        if page>=data['totalPages']: return list(out.values())
    raise ValueError('Demasiadas páginas de GOG; no se importaron resultados parciales.')
