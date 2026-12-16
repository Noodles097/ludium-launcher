"""Prime cloud catalogue: verified starter selection, not an entitlement API."""
import re
from urllib.parse import urlsplit
CATALOG='https://luna.amazon.com/browse?quick_search=included_with_prime'
SOURCE='https://www.amazongamestudios.com/es-es/news/articles/luna-december-2026'
SEED=[('Warhammer 40,000: Space Marine 2','warhammer-40000-space-marine-2','B0HTCV3TN7'),('LEGO Star Wars: The Skywalker Saga','lego-star-wars-the-skywalker-saga','B0HTCVC48K'),('MOUSE: P.I. For Hire','mouse-pi-for-hire','B0HTCSHWGM'),('Dog Man: Bark in Action','dog-man-bark-in-action','B0HTCM8NJP'),('Adventure Time: Pirates of the Enchiridion','adventure-time-pirates-of-the-enchiridion','B09HRDYHLJ')]
def valid_url(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.netloc=='luna.amazon.com' and bool(re.fullmatch(r'/game/[a-zA-Z0-9-]+/[A-Z0-9]{10}/?',p.path)) and not p.query and not p.fragment

def rows():
    return [dict(id='luna:'+i,name=n,platform='Amazon Luna',installed=0,target='https://luna.amazon.com/game/'+s+'/'+i,cover='',source='luna',hours=None) for n,s,i in SEED]
