import unittest,tempfile,sqlite3
from pathlib import Path
from unittest.mock import patch
import gamevault as g
class Tests(unittest.TestCase):
 def test_scan_and_persistence(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t); steam=root/'Steam'; other=root/'Library'; (steam/'steamapps').mkdir(parents=True); (other/'steamapps/common/Test').mkdir(parents=True)
   (steam/'steamapps/libraryfolders.vdf').write_text('"libraryfolders" { "1" { "path" "'+str(other)+'" } }')
   (other/'steamapps/appmanifest_123.acf').write_text('"AppState" { "appid" "123" "name" "Test" "installdir" "Test" "StateFlags" "4" }')
   games=g.steam_scan([steam]); self.assertEqual(len(games),1); self.assertEqual(games[0]['target'],'steam://rungameid/123')
   with patch.object(g,'DATA',root/'data'):
    with g.db() as c:
     g.merge(c,games); c.execute("UPDATE games SET status='Completado' WHERE id='steam:123'"); g.merge(c,[dict(games[0],installed=0,hours=5)])
     row=c.execute('SELECT * FROM games').fetchone(); self.assertEqual((row['status'],row['hours'],row['installed']),('Completado',5,1))
 def test_epic(self):
  import json
  with tempfile.TemporaryDirectory() as t:
   p=Path(t); (p/'a.item').write_text(json.dumps(dict(AppName='test',DisplayName='Test',InstallLocation=t,AppCategories=['games'],CatalogNamespace='ns',CatalogItemId='item')))
   self.assertEqual(len(g.epic_scan(p)),1)
 def test_hidden_migration(self):
  import sqlite3
  with tempfile.TemporaryDirectory() as t:
   with patch.object(g,'DATA',Path(t)):
    c=sqlite3.connect(Path(t)/'library.sqlite3'); c.execute('CREATE TABLE games(id TEXT PRIMARY KEY,name TEXT,platform TEXT,installed INTEGER,target TEXT,cover TEXT,source TEXT,hours REAL,status TEXT DEFAULT "Sin clasificar",last_launch TEXT,notes TEXT DEFAULT "")'); c.execute("INSERT INTO games(id,name,status) VALUES('steam:123','Test','Completado')"); c.commit(); c.close()
    with g.db() as c:
     self.assertEqual(c.execute('SELECT status,hidden FROM games').fetchone()[:],('Completado',0)); c.execute('UPDATE games SET hidden=1');
     g.merge(c,[dict(id='steam:123',name='Test',platform='Steam',installed=1,target='steam://rungameid/123',cover='',source='steam',hours=2)])
     self.assertEqual(c.execute('SELECT status,hidden FROM games').fetchone()[:],('Completado',1))
 def test_vdf(self):
  self.assertEqual(g.vdf(r'"root" { "path" "D:\\Games" }')['root']['path'],r'D:\Games')
 def test_emulated(self):
  import json
  with tempfile.TemporaryDirectory() as t:
   root=Path(t); exe=root/'Hookshot.exe'; exe.touch()
   item=g.manual_game(dict(name='Ocarina of Time',platform='Emulación',target=str(exe),system='Nintendo 64',args='--test\n'+str(root/'test rom.z64')))
   self.assertEqual(json.loads(item['args']),['--test',str(root/'test rom.z64')])
   with patch.object(g,'DATA',root/'data'):
    with g.db() as c:
     g.merge(c,[dict(item,id='manual:test',source='manual',hours=None)])
     self.assertEqual(c.execute('SELECT platform,system FROM games').fetchone()[:],('Emulación','Nintendo 64'))
 def test_launch_args(self):
  with tempfile.TemporaryDirectory() as t:
   exe=Path(t)/'test.exe'; exe.touch()
   with patch.object(g,'Path',return_value=exe),patch.object(g.os,'name','nt'),patch.object(g.subprocess,'Popen') as pop:
    g.launch(str(exe),['rom with spaces.z64'])
    pop.assert_called_once_with([str(exe),'rom with spaces.z64'],cwd=str(exe.parent))
 def test_family(self):
  import base64,json
  me='76561198000000001'; other='76561198000000002'
  token='a.'+base64.urlsafe_b64encode(json.dumps({'sub':me}).encode()).decode().rstrip('=')+'.b'
  apps=[dict(appid=1,name='Own',owner_steamids=[me,other]),dict(appid=2,name='Shared',owner_steamids=[other]),dict(appid=3,name='Excluded',owner_steamids=[other],exclude_reason=1)]
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)):
   with g.db() as c:
    with patch.object(g,'family_request',side_effect=[{'family_groupid':'1'},{'apps':apps}]):
     self.assertEqual(g.family(c,token),{'count':2,'shared':1})
    c.execute("UPDATE games SET status='Completado',installed=1 WHERE id='steam:2'")
    with patch.object(g,'family_request',side_effect=[{'family_groupid':'1'},{'apps':apps}]): g.family(c,token)
    self.assertEqual(c.execute("SELECT ownership,status,installed FROM games WHERE id='steam:2'").fetchone()[:],('family','Completado',1))
    with patch.object(g,'family_request',side_effect=[{'family_groupid':'1'},{'apps':apps[:1]}]): g.family(c,token)
    self.assertEqual(c.execute("SELECT ownership FROM games WHERE id='steam:2'").fetchone()[0],'former_family')
 def test_local_family(self):
  import struct
  from steam_cache import appinfo
  kv=b'\x00appinfo\x00\x00common\x00\x01name\x00Shared\x00\x01type\x00game\x00\x08\x08\x08'
  data=struct.pack('<II',0x07564428,1)+struct.pack('<II',2,60+len(kv))+bytes(60)+kv+bytes(4)
  self.assertEqual(appinfo(data,{'2'}),{'2':'Shared'})
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)):
   with g.db() as c:
    c.execute("INSERT INTO games(id,name,ownership,platform) VALUES('steam:1','Own','own','Steam')")
    with patch.object(g,'steam_roots',return_value=[Path(t)]),patch('steam_cache.read_library',return_value={'1':'Own','2':'Shared'}):
     self.assertEqual(g.family_local(c)['shared'],1)
    self.assertEqual(c.execute("SELECT ownership FROM games WHERE id='steam:2'").fetchone()[0],'cache')
 def test_saved_credentials(self):
  import credentials
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)), patch.object(credentials,'crypt',side_effect=lambda b,p: bytes(x^42 for x in b)):
   key='a'*32; credentials.save(g.credential_path(),'76561198000000001',key)
   self.assertNotIn(key.encode(),g.credential_path().read_bytes())
   with g.db() as c, patch.object(g,'owned',return_value=230) as own:
    self.assertTrue(g.settings(c)['steam_connected'])
    self.assertEqual(g.steam_sync(c),{'count':230})
    own.assert_called_once_with(c,'76561198000000001',key)
    self.assertIn('steam',g.settings(c)['last_sync'])
 def test_partial_sync(self):
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)):
   with g.db() as c, patch.object(g,'scan',return_value=20), patch.object(g,'steam_sync',side_effect=ValueError('Sin cuenta')), patch.object(g,'family_local',return_value={'shared':491}):
    r=g.sync_all(c)['results']; self.assertEqual(r[0]['count'],20); self.assertIn('error',r[1]); self.assertEqual(r[2]['count'],491)
 def test_scan_review(self):
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)/'data'), patch.object(g,'steam_roots',return_value=[]), patch.object(g,'riot_scan',return_value=[]), patch.object(g,'epic_scan',return_value=[]), patch.object(g.stores,'gog_installed',return_value=[]), patch.object(g.ea_store,'installed',return_value=[]), patch.object(g.extra_stores,'installed',return_value=[]):
   folder=Path(t)/'games'; folder.mkdir(); (folder/'Hookshot.exe').touch(); (folder/'Other.exe').touch(); (folder/'uninstall.exe').touch()
   with g.db() as c:
    r=g.scan_preview(c,str(folder)); self.assertEqual(len(r['games']),2)
    self.assertEqual(c.execute('SELECT count(*) FROM games').fetchone()[0],0)
    hook=next(x for x in r['games'] if x['platform']=='Emulación')
    self.assertEqual(g.scan_accept(c,r['ticket'],[hook['id']]),1)
    self.assertEqual(c.execute('SELECT system FROM games').fetchone()[0],'Nintendo 64')
    self.assertEqual(len(g.scan_preview(c,str(folder))['games']),1)
 def test_no_auto_add(self):
  item=dict(id='steam:5',name='Test',platform='Steam',installed=1,target='steam://rungameid/5',cover='',source='steam',hours=None)
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)), patch.object(g,'discover',return_value=([item],[],False)):
   with g.db() as c:
    self.assertEqual(g.scan(c),0)
    r=g.scan_preview(c); self.assertEqual(g.scan_accept(c,r['ticket'],[]),0)
    self.assertEqual(c.execute('SELECT count(*) FROM games').fetchone()[0],0)
    r=g.scan_preview(c); self.assertEqual(g.scan_accept(c,r['ticket'],['steam:5']),1)
    self.assertEqual(g.scan(c),1)
 def test_picker_http(self):
  import threading, urllib.request, urllib.error, json
  server=g.ThreadingHTTPServer(('127.0.0.1',0),g.Handler)
  worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
  url=f'http://127.0.0.1:{server.server_port}/api/picker'
  def call(kind,token=g.TOKEN):
   req=urllib.request.Request(url,data=json.dumps({'kind':kind}).encode(),headers={'X-Token':token,'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=5) as r: return json.load(r)
  try:
   with patch.object(g,'native_picker',side_effect=[{'path':'C:/Games/Hookshot.exe'},{'path':'C:/Games'},{'path':''}]) as picker:
    self.assertEqual(call('file')['path'],'C:/Games/Hookshot.exe')
    self.assertEqual(call('folder')['path'],'C:/Games')
    self.assertEqual(call('file')['path'],'')
    with self.assertRaises(urllib.error.HTTPError) as err: call('file','invalid')
    self.assertEqual(err.exception.code,403); self.assertEqual(picker.call_count,3)
  finally: server.shutdown(); server.server_close(); worker.join()
 def test_picker_invalid_kind(self):
  with self.assertRaisesRegex(ValueError,'Selector no válido'): g.native_picker('other')
 def test_custom_cover_persistence(self):
  from contextlib import closing
  import base64
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)/'data'):
   p=Path(t)/'cover.png'; p.write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII='))
   game=dict(id='steam:123',name='Test',platform='Steam',installed=0,target='steam://rungameid/123',cover='https://example.com/old.jpg',source='steam',hours=2)
   with closing(g.db()) as c:
    g.merge(c,[game]); g.set_custom_cover(c,game['id'],p); c.commit()
   p.unlink()
   with closing(g.db()) as c:
    g.merge(c,[dict(game,cover='https://example.com/new.jpg')]); row=c.execute('SELECT * FROM games').fetchone()
    self.assertTrue((g.DATA/'covers'/row['custom_cover']).is_file()); self.assertEqual(row['cover'],'https://example.com/new.jpg')
    g.set_custom_cover(c,game['id'],None); self.assertIsNone(c.execute('SELECT custom_cover FROM games').fetchone()[0])
 def test_custom_cover_invalid(self):
  from contextlib import closing
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)/'data'):
   p=Path(t)/'bad.png'; p.write_text('not an image')
   with closing(g.db()) as c:
    c.execute("INSERT INTO games(id,name) VALUES('test','Test')")
    with self.assertRaises(ValueError): g.set_custom_cover(c,'test',p)
    self.assertIsNone(c.execute('SELECT custom_cover FROM games').fetchone()[0])
if __name__=='__main__': unittest.main()

class ConnectionLifecycleTests(unittest.TestCase):
 def test_context_closes_and_commits(self):
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)):
   with g.db() as c:
    c.execute("INSERT INTO settings VALUES ('lifecycle_test','ok')")
   with self.assertRaises(sqlite3.ProgrammingError): c.execute('SELECT 1')
   with g.db() as other:
    self.assertEqual(other.execute("SELECT value FROM settings WHERE key='lifecycle_test'").fetchone()[0],'ok')
 def test_context_closes_and_rolls_back(self):
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)):
   with self.assertRaises(RuntimeError):
    with g.db() as c:
     c.execute("INSERT INTO settings VALUES ('lifecycle_test','ok')")
     raise RuntimeError('rollback')
   with self.assertRaises(sqlite3.ProgrammingError): c.execute('SELECT 1')
   with g.db() as other:
    self.assertIsNone(other.execute("SELECT value FROM settings WHERE key='lifecycle_test'").fetchone())
