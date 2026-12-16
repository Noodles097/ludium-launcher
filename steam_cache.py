"""Read-only Steam appinfo v40/v41 and library artwork cache reader."""
import struct,re

def appinfo(data, wanted):
    magic,universe=struct.unpack_from('<II',data)
    if magic not in (0x07564428,0x07564429): raise ValueError('Formato appinfo no compatible')
    pos=8; table=None; limit=len(data)
    def string(buf,p):
        end=buf.index(b'\0',p); return buf[p:end].decode('utf-8','replace'),end+1
    if magic==0x07564429:
        limit=struct.unpack_from('<Q',data,8)[0]; pos=16
        count=struct.unpack_from('<I',data,limit)[0]; p=limit+4; table=[]
        if count>1000000: raise ValueError('Tabla de cadenas inválida')
        for _ in range(count):
            s,p=string(data,p); table.append(s)
    def kv(buf,p,depth=0):
        if depth>64: raise ValueError('Profundidad inválida')
        out={}
        while p<len(buf):
            typ=buf[p]; p+=1
            if typ in (8,11): return out,p
            if table is None: key,p=string(buf,p)
            else: key=table[struct.unpack_from('<I',buf,p)[0]]; p+=4
            if typ==0: value,p=kv(buf,p,depth+1)
            elif typ==1: value,p=string(buf,p)
            elif typ in (2,3,4,6): value=struct.unpack_from('<I',buf,p)[0]; p+=4
            elif typ in (7,10): value=struct.unpack_from('<Q',buf,p)[0]; p+=8
            else: raise ValueError('Tipo KV no compatible')
            out[key]=value
        raise ValueError('KV incompleto')
    result={}
    while pos+4<=limit:
        aid=struct.unpack_from('<I',data,pos)[0]
        if not aid: break
        size=struct.unpack_from('<I',data,pos+4)[0]; end=pos+8+size
        if size<60 or end>limit: raise ValueError('Registro appinfo incompleto')
        if str(aid) in wanted:
            try:
                tree,_=kv(data[pos+68:end],0); common=tree.get('appinfo',tree).get('common',{})
                if str(common.get('type','')).lower()=='game' and common.get('name'): result[str(aid)]=common['name']
            except (ValueError,IndexError,struct.error,AttributeError): pass
        pos=end
    return result

def read_library(root):
    cache=root/'appcache/librarycache'; info=root/'appcache/appinfo.vdf'
    if not cache.is_dir() or not info.is_file(): raise ValueError('No se encontró la caché compatible de Steam. Abre su biblioteca y vuelve a intentar.')
    ids=set()
    for p in cache.iterdir():
        m=re.fullmatch(r'(\d+)(?:_[^/]+)?',p.stem if p.is_file() else p.name)
        if m: ids.add(m.group(1))
    if not ids: raise ValueError('La caché de biblioteca está vacía')
    return appinfo(info.read_bytes(),ids)
