"""Wishlist monitoring. No private credentials or provider responses in alerts."""
import json, threading, time, math, sys, subprocess
from datetime import datetime, timezone
LOCK=threading.Lock()
DEFAULT={'price':True,'historic':False,'release':True,'days':7,'availability':False}
PREF={'hours':6,'startup':True,'native':False,'automatic':True,'gifts':True,'gift_expiry':True}

def schema(c):
    c.execute('CREATE TABLE IF NOT EXISTS wish_alerts(id TEXT PRIMARY KEY, prefs TEXT NOT NULL, state TEXT NOT NULL DEFAULT "{}")')
    c.execute('CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY, wish_id TEXT NOT NULL, kind TEXT NOT NULL, event TEXT NOT NULL, message TEXT NOT NULL, created INTEGER NOT NULL, read INTEGER DEFAULT 0, UNIQUE(wish_id,kind,event))')
    c.execute('CREATE TABLE IF NOT EXISTS alert_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)')

def get(c,key,default):
    r=c.execute('SELECT value FROM alert_settings WHERE key=?',(key,)).fetchone()
    return json.loads(r[0]) if r else default

def put(c,key,value):
    c.execute('INSERT INTO alert_settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,json.dumps(value)))

def prefs(c,ident):
    row=c.execute('SELECT prefs,state FROM wish_alerts WHERE id=?',(ident,)).fetchone()
    return ({**DEFAULT,**json.loads(row[0])},json.loads(row[1])) if row else (dict(DEFAULT),{})

def save(c,ident,p,s):
    c.execute('INSERT INTO wish_alerts VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET prefs=excluded.prefs,state=excluded.state',(ident,json.dumps(p),json.dumps(s)))

def add(c,ident,kind,event,msg,now):
    return c.execute('INSERT OR IGNORE INTO notifications(wish_id,kind,event,message,created) VALUES(?,?,?,?,?)',(ident,kind,str(event),msg,now)).rowcount

def amount(x):
    p=(x or {}).get('price') or {}; a=p.get('amount')
    return float(a) if isinstance(a,(int,float)) and math.isfinite(a) and a>=0 and p.get('currency')=='EUR' else None

def overview(data,ident):
    rows=data.get('prices',[]) if isinstance(data,dict) else data if isinstance(data,list) else []
    return next((r for r in rows if isinstance(r,dict) and str(r.get('id'))==str(ident)),{})

def check(c,data,now=None):
    import smart
    if not LOCK.acquire(False): return {'busy':True}
    try:
        now=int(time.time()) if now is None else now
        cfg=smart.config(data); count=0; errors=[]
        rows=c.execute('SELECT * FROM wishlist').fetchall()
        for row in rows:
            ident=row['id']; g=json.loads(row['payload']); name=g.get('name',ident); p,s=prefs(c,ident)
            if p['release'] and not smart.provider_available(cfg,'igdb'): errors.append(name+': configura IGDB.')
            if p['release'] and smart.provider_available(cfg,'igdb'):
                try:
                    result=smart.catalog(cfg,{'mode':'detail','id':ident})
                    if result:
                        date=result[0].get('first_release_date'); old=s.get('date',g.get('first_release_date'))
                        if date and old and date!=old: count+=add(c,ident,'date',f'{old}:{date}',name+': nueva fecha de lanzamiento '+datetime.fromtimestamp(date,timezone.utc).strftime('%d/%m/%Y'),now)
                        s['date']=date
                        if date and (datetime.fromtimestamp(date).date()-datetime.fromtimestamp(now).date()).days in range(p['days']+1): count+=add(c,ident,'release',date,name+': lanzamiento próximo ('+datetime.fromtimestamp(date,timezone.utc).strftime('%d/%m/%Y')+').',now)
                        if date and now>=date and now-date<=86400 and p['days']!=0: count+=add(c,ident,'released',date,name+': fecha de lanzamiento alcanzada.',now)
                except Exception: errors.append(name+': IGDB no disponible.')
            if (p['price'] and row['target'] is not None or p['historic']) and not smart.provider_available(cfg,'itad'): errors.append(name+': configura IsThereAnyDeal.')
            if (p['price'] and row['target'] is not None or p['historic']) and smart.provider_available(cfg,'itad'):
                try:
                    match=p.get('itad_id')
                    if not match:
                        candidates=[x for x in smart.prices(cfg,name) if smart.norm(x.get('title',x.get('name','')))==smart.norm(name)]
                        if len(candidates)==1: match=candidates[0]['id']; p['itad_id']=match
                    if not match: errors.append(name+': selecciona una coincidencia de precio.'); save(c,ident,p,s); continue
                    item=overview(smart.price_details(cfg,match),match); current=amount(item.get('current')); lowest=amount(item.get('lowest'))
                    if current is None: errors.append(name+': sin precio EUR disponible.')
                    else:
                        target=row['target']; below=target is not None and current<=target
                        if p['price'] and below and (not s.get('below') or s.get('target')!=target): count+=add(c,ident,'price',f'{target}:{now}',f'{name}: {current:.2f} € (objetivo {target:.2f} €).',now)
                        s.update(below=below,target=target,current=current)
                        if p['historic'] and lowest is not None and current<=lowest and (s.get('lowest') is None or lowest<s['lowest']): count+=add(c,ident,'historic',lowest,f'{name}: precio en mínimo histórico de {lowest:.2f} €.',now)
                        if lowest is not None: s['lowest']=lowest
                except Exception: errors.append(name+': precios no disponibles.')
            save(c,ident,p,s)
        try:
            import giveaways
            count+=giveaways.check(c,now)
        except Exception: errors.append('GamerPower no disponible.')
        put(c,'last',now); put(c,'errors',errors[:100]); c.commit()
        if count and get(c,'prefs',PREF).get('native'): native_notice(count)
        return {'count':count,'errors':errors[:100]}
    finally: LOCK.release()

def native_notice(count):
    # Windows notification-area balloon, best effort; Windows may suppress it.
    if sys.platform!='win32': return
    script="Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing; $n=New-Object Windows.Forms.NotifyIcon; $n.Icon=[Drawing.SystemIcons]::Information; $n.Visible=$true; $n.ShowBalloonTip(7000,'GameVault','Tienes "+str(int(count))+" avisos nuevos en Ludium.',[Windows.Forms.ToolTipIcon]::Info); Start-Sleep -Seconds 8; $n.Dispose()"
    try: subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-WindowStyle','Hidden','-Command',script],creationflags=0x08000000,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError: pass

def action(c,data,path,a):
    if path=='smart_alert_data':
        return {'prefs':{**PREF,**get(c,'prefs',{})},'last':get(c,'last',0),'errors':get(c,'errors',[]),'rules':{r[0]:prefs(c,r[0])[0] for r in c.execute('SELECT id FROM wishlist')},'notifications':[dict(r) for r in c.execute('SELECT * FROM notifications ORDER BY id DESC LIMIT 200')],'unread':c.execute('SELECT count(*) FROM notifications WHERE read=0').fetchone()[0]}
    if path=='smart_alert_rule':
        ident=str(a['id']); row=c.execute('SELECT 1 FROM wishlist WHERE id=?',(ident,)).fetchone()
        if not row: raise ValueError('Añade el juego a deseos primero.')
        p,s=prefs(c,ident)
        for k in ('price','historic','release'):
            if k in a:p[k]=bool(a[k])
        if 'days' in a:
            if int(a['days']) not in (0,1,7,15,30): raise ValueError('Plazo no válido.')
            p['days']=int(a['days'])
        if 'itad_id' in a:
            import uuid
            match=str(uuid.UUID(a['itad_id']))
            if p.get('itad_id')!=match: s.pop('below',None); s.pop('lowest',None)
            p['itad_id']=match
        save(c,ident,p,s); return {}
    if path=='smart_alert_settings':
        p={**PREF,**get(c,'prefs',{})}
        if int(a['hours']) not in (1,6,12,24): raise ValueError('Intervalo no válido.')
        p.update(hours=int(a['hours']),startup=bool(a.get('startup')),native=bool(a.get('native')),automatic=bool(a.get('automatic')));
        for k in ('gifts','gift_expiry'):
            if k in a: p[k]=bool(a[k])
        put(c,'prefs',p);return {}
    if path=='smart_alert_read':
        if a.get('all'): c.execute('UPDATE notifications SET read=1')
        else: c.execute('UPDATE notifications SET read=1 WHERE id=?',(int(a['id']),))
        return {}
    if path=='smart_alert_check': return check(c,data)
    raise ValueError('Operación no válida.')
