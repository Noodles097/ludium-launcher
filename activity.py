"""Local session journal. Imported platform hours are deliberately separate."""
from datetime import datetime, timezone, timedelta
from collections import defaultdict

def schema(c):
    columns={r[1] for r in c.execute('PRAGMA table_info(sessions)')}
    if 'source' not in columns:
        c.execute("ALTER TABLE sessions ADD COLUMN source TEXT NOT NULL DEFAULT 'legacy'")
    if 'interrupted' not in columns:
        c.execute("ALTER TABLE sessions ADD COLUMN interrupted INTEGER NOT NULL DEFAULT 0")
    c.execute('CREATE INDEX IF NOT EXISTS session_game ON sessions(game_id,ended)')
    c.execute('CREATE INDEX IF NOT EXISTS session_started ON sessions(started)')

def recover(c):
    """Do not count time while Ludium was closed, or across a crash."""
    return c.execute('UPDATE sessions SET interrupted=1 WHERE ended IS NULL AND interrupted=0').rowcount

def timestamp(value):
    if not isinstance(value,str): raise ValueError('Fecha no válida.')
    try:
        date=datetime.fromisoformat(value.replace('Z','+00:00'))
        if date.tzinfo is None: raise ValueError()
        return date.astimezone(timezone.utc)
    except (ValueError,OverflowError): raise ValueError('Fecha no válida.') from None

def now_utc(): return datetime.now(timezone.utc)

def ensure_game(c,ident):
    if not isinstance(ident,str) or not c.execute('SELECT 1 FROM games WHERE id=?',(ident,)).fetchone():
        raise ValueError('Juego no encontrado.')

def timer(c,a,now=None):
    now=now or now_utc(); ident=a['id']
    ensure_game(c,ident)
    if a.get('stop'):
        row=c.execute('SELECT * FROM sessions WHERE game_id=? AND ended IS NULL ORDER BY interrupted,id DESC LIMIT 1',(ident,)).fetchone()
        if not row: raise ValueError('No hay sesión iniciada.')
        if row['interrupted'] or row['source']=='process': raise ValueError('Revisa esta sesión desde Estadísticas.')
        seconds=max(0,int((now-timestamp(row['started'])).total_seconds()))
        c.execute("UPDATE sessions SET ended=?,seconds=? WHERE id=? AND ended IS NULL",(now.isoformat(),seconds,row['id']))
    else:
        cur=c.execute("INSERT INTO sessions(game_id,started,source) SELECT ?,?,'manual' WHERE NOT EXISTS (SELECT 1 FROM sessions WHERE game_id=? AND ended IS NULL)",(ident,now.isoformat(),ident))
        if not cur.rowcount: raise ValueError('Ya existe una sesión abierta para este juego.')
    return {}

def duration(a,now):
    started=timestamp(a.get('started'))
    minutes=a.get('minutes')
    if type(minutes) is not int or not 1<=minutes<=1440: raise ValueError('Duración de 1 a 1440 minutos.')
    ended=started+timedelta(minutes=minutes)
    if ended>now+timedelta(seconds=30): raise ValueError('La sesión no puede terminar en el futuro.')
    return started.isoformat(),ended.isoformat(),minutes*60

def modify(c,a,now=None):
    now=now or now_utc()
    action=a.get('action')
    if action=='add':
        ident=a.get('game_id');ensure_game(c,ident)
        started,ended,seconds=duration(a,now)
        # Exact duplicates usually mean an accidental double click.
        if c.execute('SELECT 1 FROM sessions WHERE game_id=? AND started=? AND seconds=?',(ident,started,seconds)).fetchone(): raise ValueError('Ya existe una sesión con esa fecha y duración.')
        c.execute("INSERT INTO sessions(game_id,started,ended,seconds,source) VALUES(?,?,?,?,'manual')",(ident,started,ended,seconds))
    elif action in ('edit','delete','finish'):
        ident=a.get('session_id')
        if type(ident) is not int: raise ValueError('Sesión no válida.')
        row=c.execute('SELECT * FROM sessions WHERE id=?',(ident,)).fetchone()
        if not row: raise ValueError('Sesión no encontrada.')
        if action=='delete':
            c.execute('DELETE FROM sessions WHERE id=?',(ident,))
        elif action=='finish':
            if row['ended'] is not None or row['interrupted'] or row['source']=='process': raise ValueError('Esta sesión necesita una corrección manual o finalizará al cerrar el juego.')
            seconds=max(0,int((now-timestamp(row['started'])).total_seconds()))
            c.execute('UPDATE sessions SET ended=?,seconds=? WHERE id=?',(now.isoformat(),seconds,ident))
        else:
            started,ended,seconds=duration(a,now)
            if c.execute('SELECT 1 FROM sessions WHERE id<>? AND game_id=? AND started=? AND seconds=?',(ident,row['game_id'],started,seconds)).fetchone(): raise ValueError('Ya existe una sesión con esa fecha y duración.')
            c.execute("UPDATE sessions SET started=?,ended=?,seconds=?,source='corrected',interrupted=0 WHERE id=?",(started,ended,seconds,ident))
    else: raise ValueError('Acción no válida.')
    return {'ok':True}

def query(c,a,now=None):
    now=now or now_utc()
    days=a.get('days',30); page=a.get('page',0)
    if type(days) is not int or days not in (7,30,90) or type(page) is not int or not 0<=page<=100000: raise ValueError('Período o página no válidos.')
    game_id=a.get('game_id')
    if game_id is not None and not isinstance(game_id,str): raise ValueError('Juego no válido.')
    today=now.astimezone().date(); first=today-timedelta(days=days-1)
    daily={(first+timedelta(days=i)).isoformat():0 for i in range(days)}
    total=0; count=0; totals=defaultdict(int); labels={}; history=[]; open_rows=[]
    # Convert to the local calendar (including DST) before grouping; attribute duration to start day.
    sql='SELECT s.*,g.name AS game_name,g.platform FROM sessions s LEFT JOIN games g ON g.id=s.game_id'
    params=()
    if game_id is not None: sql+=' WHERE s.game_id=?';params=(game_id,)
    sql+=' ORDER BY s.started DESC,s.id DESC'
    for row in c.execute(sql,params):
        item=dict(row)
        name=item['game_name'] or item['game_id']
        if item['ended'] is None:
            open_rows.append(item);continue
        try:
            day=timestamp(item['started']).astimezone().date().isoformat()
            seconds=int(item['seconds'])
            if seconds<0 or day not in daily: continue
        except (ValueError,TypeError,OverflowError): continue
        daily[day]+=seconds; total+=seconds; count+=1
        key=item['game_id'];totals[key]+=seconds;labels[key]=(name,item['platform'])
        if page*20<=count-1<(page+1)*20: history.append(item)
    top=[{'id':k,'name':labels[k][0],'platform':labels[k][1],'seconds':v} for k,v in sorted(totals.items(),key=lambda x:(-x[1],x[0]))[:10]]
    return {'days':days,'seconds':total,'count':count,'unique_games':len(totals),'active_days':sum(v>0 for v in daily.values()),'daily':[{'date':k,'seconds':v} for k,v in daily.items()],'top':top,'history':history,'open':open_rows[:100],'page':page,'has_next':count>(page+1)*20}
