"""Windows user-scoped DPAPI storage; no plaintext fallback."""
import ctypes as C
from ctypes import wintypes as W
import os, json
class Blob(C.Structure):
    _fields_=[('size',W.DWORD),('data',C.POINTER(C.c_ubyte))]
def crypt(data, protect):
    if os.name!='nt': raise ValueError('El almacenamiento seguro requiere Windows.')
    buf=C.create_string_buffer(data); src=Blob(len(data),C.cast(buf,C.POINTER(C.c_ubyte))); dst=Blob()
    lib=C.windll.crypt32
    fn=lib.CryptProtectData if protect else lib.CryptUnprotectData
    fn.argtypes=[C.POINTER(Blob),C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p,W.DWORD,C.POINTER(Blob)]
    fn.restype=W.BOOL
    if not fn(C.byref(src),None,None,None,None,1,C.byref(dst)): raise ValueError('Windows no pudo acceder a las credenciales protegidas.')
    try: return C.string_at(dst.data,dst.size)
    finally:
        C.windll.kernel32.LocalFree.argtypes=[C.c_void_p]; C.windll.kernel32.LocalFree.restype=C.c_void_p
        C.windll.kernel32.LocalFree(dst.data)
def save(path, steamid, key):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp'); tmp.write_bytes(crypt(json.dumps({'steamid':steamid,'key':key}).encode(),True)); os.replace(tmp,path)
def load(path):
    if not path.exists(): return None
    try: return json.loads(crypt(path.read_bytes(),False))
    except Exception: raise ValueError('No se pudieron leer las credenciales. Vincula Steam de nuevo.') from None
