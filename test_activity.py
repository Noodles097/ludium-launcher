import sqlite3,unittest
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
import activity,smart

class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');self.c.row_factory=sqlite3.Row
        self.addCleanup(self.c.close)
        self.c.execute('CREATE TABLE games(id TEXT PRIMARY KEY,name TEXT,platform TEXT)')
        self.c.executemany('INSERT INTO games VALUES(?,?,?)',[('a','Sekiro','Steam'),('b','Zelda','Emulación')])
        smart.schema(self.c)
        self.now=datetime.now(timezone.utc)
    def add(self,game='a',ago=2,minutes=30):
        return activity.modify(self.c,{'action':'add','game_id':game,'started':(self.now-timedelta(days=ago)).isoformat(),'minutes':minutes},self.now)
    def test_roundtrip(self):
        self.add()
        r=activity.query(self.c,{'days':7},self.now)
        self.assertEqual((r['seconds'],r['count'],r['unique_games']),(1800,1,1))
        row=r['history'][0]
        activity.modify(self.c,{'action':'edit','session_id':row['id'],'started':row['started'],'minutes':90},self.now)
        r=activity.query(self.c,{'days':7},self.now)
        self.assertEqual(r['seconds'],5400)
        self.assertEqual(r['history'][0]['source'],'corrected')
        activity.modify(self.c,{'action':'delete','session_id':row['id']},self.now)
        self.assertEqual(activity.query(self.c,{'days':7},self.now)['count'],0)
    def test_range_and_game(self):
        self.add('a',2,30);self.add('b',14,60);self.add('a',40,120)
        self.assertEqual(activity.query(self.c,{'days':7},self.now)['seconds'],1800)
        self.assertEqual(activity.query(self.c,{'days':30},self.now)['seconds'],5400)
        self.assertEqual(activity.query(self.c,{'days':90,'game_id':'a'},self.now)['seconds'],9000)
    def test_recover_no_downtime(self):
        activity.timer(self.c,{'id':'a'},self.now-timedelta(days=1))
        activity.recover(self.c)
        r=activity.query(self.c,{'days':7},self.now)
        self.assertEqual(r['seconds'],0)
        self.assertTrue(r['open'][0]['interrupted'])
        with self.assertRaises(ValueError):activity.timer(self.c,{'id':'a','stop':True},self.now)
        activity.modify(self.c,{'action':'edit','session_id':r['open'][0]['id'],'started':r['open'][0]['started'],'minutes':45},self.now)
        self.assertEqual(activity.query(self.c,{'days':7},self.now)['seconds'],2700)
    def test_manual_timer(self):
        activity.timer(self.c,{'id':'a'},self.now-timedelta(minutes=40))
        with self.assertRaises(ValueError):activity.timer(self.c,{'id':'a'},self.now)
        activity.timer(self.c,{'id':'a','stop':True},self.now)
        self.assertEqual(activity.query(self.c,{'days':7},self.now)['seconds'],2400)
    def test_validation(self):
        for minutes in (-1,0,1441,1.5,True):
            with self.assertRaises(ValueError):self.add(minutes=minutes)
        with self.assertRaises(ValueError):self.add(game='missing')
        with self.assertRaises(ValueError):self.add(ago=-1)
        self.add()
        with self.assertRaises(ValueError):self.add()
    def test_legacy_migration(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        c.execute('CREATE TABLE sessions(id INTEGER PRIMARY KEY, game_id TEXT, started TEXT, ended TEXT, seconds INTEGER)')
        c.execute("INSERT INTO sessions VALUES(1,'a','2020-01-01T10:00:00+00:00','2020-01-01T11:00:00+00:00',3600)")
        activity.schema(c);activity.schema(c)
        self.assertEqual(c.execute('SELECT seconds,source,interrupted FROM sessions').fetchone(),(3600,'legacy',0))
    def test_pagination_all_rows(self):
        start=(self.now-timedelta(days=1)).isoformat()
        end=(self.now-timedelta(days=1)+timedelta(minutes=1)).isoformat()
        self.c.executemany("INSERT INTO sessions(game_id,started,ended,seconds) VALUES('a',?,?,60)",[(start,end)]*1005)
        r=activity.query(self.c,{'days':7,'page':50},self.now)
        self.assertEqual(r['seconds'],60300)
        self.assertEqual(len(r['history']),5)
        self.assertFalse(r['has_next'])
    def test_sources_separate(self):
        self.add()
        result=smart.action(self.c,None,'smart_data',{})
        self.assertEqual(result['session_totals']['a'],1800)
        self.assertEqual(result['open_sessions'],[])
