"""PC Game Pass public catalog; no account tokens or entitlement claims."""
import json, os, re, subprocess
from urllib.parse import urlencode
from urllib.request import urlopen
ID=re.compile(r'[A-Z0-9]{12}')
SIGL='609d944c-d395-4c0a-9ea4-e9f39b52c1ad'
def get(url):
    with urlopen(url,timeout=25) as f: return json.load(f)
def product_ids(data):
    if not isinstance(data,list): raise ValueError('Formato de catálogo Xbox inesperado.')
    return list(dict.fromkeys(x['id'].upper() for x in data if isinstance(x,dict) and isinstance(x.get('id'),str) and ID.fullmatch(x['id'].upper())))
def installed_apps():
    if os.name!='nt': return {}
    script="[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
    try:
        p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,encoding='utf-8',timeout=30,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        data=json.loads(p.stdout); data=[data] if isinstance(data,dict) else data
        return {x['AppID'].split('!')[0].lower():x['AppID'] for x in data if isinstance(x,dict) and re.fullmatch(r'[\w.\-]+![\w.\-]+',x.get('AppID',''))}
    except (OSError,ValueError,subprocess.SubprocessError): return None

def parse_product(p,apps):
    ident=p.get('ProductId',''); loc=p.get('LocalizedProperties') or []
    if not isinstance(ident,str) or not ID.fullmatch(ident) or not loc: return None
    if p.get('ProductKind') not in (None,'Game'): return None
    title=loc[0].get('ProductTitle'); props=p.get('Properties') or {}
    if not isinstance(title,str) or not title.strip(): return None
    images=loc[0].get('Images') or []; cover=''
    for kind in ('Poster','BoxArt','Tile'):
        for im in images:
            u=im.get('Uri','')
            if im.get('ImagePurpose')==kind and isinstance(u,str):
                if u.startswith('//'): u='https:'+u
                if u.startswith('https://'): cover=u; break
        if cover: break
    pfns=props.get('PackageFamilyName') or []
    if isinstance(pfns,str): pfns=[pfns]
    for sku in p.get('DisplaySkuAvailabilities') or []:
        for pkg in (sku.get('Sku',{}).get('Properties',{}).get('Packages') or []):
            if isinstance(pkg.get('PackageFamilyName'),str): pfns.append(pkg['PackageFamilyName'])
    aumid=next((apps[x.lower()] for x in pfns if isinstance(x,str) and x.lower() in (apps or {})),None)
    return dict(id='xbox:'+ident,name=title,platform='Xbox',installed=int(bool(aumid)),target='shell:AppsFolder\\'+aumid if aumid else 'msxbox://game/?productId='+ident,cover=cover,source='xbox',hours=None)
def library():
    ids=product_ids(get('https://catalog.gamepass.com/sigls/v2?'+urlencode(dict(id=SIGL,language='es-es',market='ES'))))
    if not ids: raise ValueError('Microsoft devolvió un catálogo vacío. No se modificó la biblioteca.')
    apps=installed_apps(); rows=[]; resolved=set()
    for i in range(0,len(ids),20):
        batch=ids[i:i+20]
        data=get('https://displaycatalog.mp.microsoft.com/v7.0/products?'+urlencode(dict(bigIds=','.join(batch),market='ES',languages='es-es',MS_CV='0')))
        for p in data.get('Products',[]):
            if p.get('ProductId') not in batch: continue
            resolved.add(p['ProductId']); row=parse_product(p,apps)
            if row: rows.append(row)
    if not rows or len(resolved)!=len(ids): raise ValueError('Catálogo Xbox incompleto (%d/%d). Se conserva la biblioteca anterior.'%(len(resolved),len(ids)))
    return rows,apps is not None

def launch(uri):
    if not re.fullmatch(r'msxbox://game/\?productId=[A-Z0-9]{12}',uri): raise ValueError('Identificador Xbox inválido.')
    if os.name!='nt': raise ValueError('Xbox requiere Windows.')
    try: os.startfile(uri)
    except OSError: raise ValueError('No se encuentra la aplicación Xbox. Comprueba que está instalada.') from None

def order_product_ids(links):
    """Only product links, never account IDs, query strings or payment data."""
    from urllib.parse import urlsplit
    ids=[]
    for link in links:
        if not isinstance(link,str): continue
        u=urlsplit(link)
        if u.scheme!='https' or u.hostname not in ('www.xbox.com','xbox.com','apps.microsoft.com','www.microsoft.com','microsoft.com'): continue
        parts=u.path.strip('/').split('/')
        if not any(x.lower() in ('store','product','productid','detail') for x in parts): continue
        if parts and ID.fullmatch(parts[-1].upper()) and parts[-1].upper() not in ids: ids.append(parts[-1].upper())
    return ids

def owned_candidates(text):
    """Resolve user-supplied Store product IDs, not account entitlements."""
    from urllib.parse import urlsplit
    ids=[]
    for line in text.splitlines():
        line=line.strip()
        if not line: continue
        if ID.fullmatch(line.upper()): ident=line.upper()
        else:
            u=urlsplit(line)
            if u.scheme!='https' or u.hostname not in ('www.xbox.com','xbox.com','apps.microsoft.com','www.microsoft.com','microsoft.com'): raise ValueError('Introduce IDs de producto o enlaces oficiales de Xbox/Microsoft, uno por línea.')
            ident=u.path.rstrip('/').split('/')[-1].upper()
            if not ID.fullmatch(ident): raise ValueError('El enlace no contiene un ID de producto válido.')
        if ident not in ids: ids.append(ident)
    if not ids or len(ids)>100: raise ValueError('Introduce entre 1 y 100 productos.')
    apps=installed_apps(); rows=[]; rejected=[]
    for i in range(0,len(ids),20):
        batch=ids[i:i+20]
        data=get('https://displaycatalog.mp.microsoft.com/v7.0/products?'+urlencode(dict(bigIds=','.join(batch),market='ES',languages='es-es',MS_CV='0')))
        resolved={p.get('ProductId'):p for p in data.get('Products',[]) if isinstance(p,dict)}
        for ident in batch:
            p=resolved.get(ident,{})
            row=parse_product(p,apps)
            # Require explicit PC platform or package target evidence.
            props=p.get('Properties') or {}
            platforms=props.get('Platforms') or []
            if isinstance(platforms,str): platforms=[platforms]
            pc=any(str(v.get('PlatformName','') if isinstance(v,dict) else v).lower() in ('pc','windows','windows.desktop','windowsdesktop') for v in platforms)
            for entry in p.get('DisplaySkuAvailabilities') or []:
                for availability in entry.get('Availabilities') or []:
                    allowed=(availability.get('Conditions') or {}).get('ClientConditions',{}).get('AllowedPlatforms') or []
                    if any(isinstance(v,dict) and str(v.get('PlatformName','')).lower() in ('pc','windows','windows.desktop','windowsdesktop') for v in allowed): pc=True
            for sku in p.get('DisplaySkuAvailabilities') or []:
                for pkg in (sku.get('Sku',{}).get('Properties',{}).get('Packages') or []):
                    for family in pkg.get('PlatformDependencies') or []:
                        if isinstance(family,dict) and str(family.get('PlatformName','')).lower() in ('windows.desktop','windows','pc'): pc=True
            if row and (pc or row['installed']): rows.append(row)
            elif row: rejected.append({'id':ident,'name':row['name'],'reason':'Compatibilidad PC no confirmada'})
            else: rejected.append({'id':ident,'name':ident,'reason':'Producto no encontrado o no es un juego'})
    return rows,rejected

def order_titles(text):
    """Extract candidate titles immediately before completed/redeemed status."""
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    result=[]
    status=re.compile(r'^(?:completad[oa]s?|canjead[oa]s?|completed|redeemed)$',re.I)
    money=re.compile(r'^(?:[A-Z]{3}\s*)?[$€£]\s*[\d.,]+$|^[\d.,]+\s*(?:€|USD|EUR)$',re.I)
    for i,line in enumerate(lines):
        if not status.fullmatch(line): continue
        for candidate in reversed(lines[max(0,i-3):i]):
            if money.fullmatch(candidate): continue
            if 3<=len(candidate)<=180 and not re.search(r'pedido|order number|reembols|refund|total|pagado|payment|@|\b\d{8,}\b',candidate,re.I) and not status.fullmatch(candidate):
                if candidate not in result: result.append(candidate)
            break
    return result[:100]

def normalized_title(s):
    import unicodedata
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',s.replace('™','').replace('®','')).casefold()))

def find_order_titles(titles):
    """Search public catalog by title; never treat search results as entitlements."""
    ids=[]; unmatched=[]
    for title in titles[:100]:
        try:
            data=get('https://displaycatalog.mp.microsoft.com/v7.0/productFamilies/autosuggest?'+urlencode(dict(languages='es-es',market='ES',platformdependencyname='windows.desktop',productFamilyNames='Games',query=title,topProducts=10)))
            matches=[]
            def visit(obj):
                if isinstance(obj,dict):
                    ident=obj.get('ProductId') or obj.get('productId') or obj.get('BigId')
                    name=obj.get('Title') or obj.get('ProductTitle') or obj.get('title') or obj.get('Name')
                    if isinstance(ident,str) and ID.fullmatch(ident.upper()) and isinstance(name,str) and normalized_title(name)==normalized_title(title): matches.append(ident.upper())
                    for v in obj.values(): visit(v)
                elif isinstance(obj,list):
                    for v in obj: visit(v)
            visit(data)
            if matches: ids.extend(matches)
            else: unmatched.append(title)
        except Exception: unmatched.append(title)
    return list(dict.fromkeys(ids)),unmatched
