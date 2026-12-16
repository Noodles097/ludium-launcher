"""Read only local Steam account identifiers; public community XML is optional."""
import re
import xml.etree.ElementTree as ET
from urllib.request import Request, urlopen

def accounts(roots, parser):
    found={}
    for root in roots:
        try: users=parser((root/'config/loginusers.vdf').read_text(encoding='utf-8-sig'))
        except (OSError,ValueError,KeyError,IndexError): continue
        for ident,info in users.get('users',users.get('Users',{})).items():
            if not re.fullmatch(r'\d{17}',ident) or not isinstance(info,dict): continue
            found[ident]={'id':ident,'name':str(info.get('PersonaName') or info.get('AccountName') or ident)[:100],'recent':info.get('MostRecent')=='1'}
    return sorted(found.values(),key=lambda x:not x['recent'])

def parse_public(raw):
    root=ET.fromstring(raw)
    if root.tag!='gamesList' or root.find('error') is not None or root.find('games') is None: raise ValueError('Steam no ofrece una biblioteca pública en este formato. Revisa la privacidad o utiliza la API habitual.')
    result=[]
    for item in root.findall('./games/game'):
        ident=item.findtext('appID',''); name=item.findtext('name','').strip()
        if not re.fullmatch(r'\d{1,10}',ident) or not name: continue
        hours=None
        try:
            h=float(item.findtext('hoursOnRecord','').replace(',',''))
            if 0<=h<=1000000: hours=h
        except ValueError: pass
        result.append(dict(id='steam:'+ident,name=name,platform='Steam',installed=0,target='steam://rungameid/'+ident,cover=f'https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{ident}/library_600x900.jpg',source='steam',hours=hours))
    if not result: raise ValueError('Steam no devolvió juegos públicos. No se modificó la biblioteca.')
    return result

def public_games(ident):
    if not re.fullmatch(r'\d{17}',ident): raise ValueError('SteamID64 no válido.')
    try:
        with urlopen(Request(f'https://steamcommunity.com/profiles/{ident}/games?tab=all&xml=1',headers={'User-Agent':'GameVault/0.24'}),timeout=25) as r: raw=r.read(8_000_001)
        if len(raw)>8_000_000: raise ValueError('Respuesta demasiado grande.')
        return parse_public(raw)
    except (OSError,ET.ParseError): raise ValueError('Steam no devolvió una biblioteca XML válida. Utiliza la API habitual si el perfil público no funciona.') from None
