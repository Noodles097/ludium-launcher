import unittest, tempfile, sqlite3, json
from pathlib import Path
from unittest.mock import patch
import stores, gamevault as gv
class Stores(unittest.TestCase):
 def test_epic_rows(self):
  rows=stores.epic_rows([{'app_name':'Fortnite','app_title':'Fortnite','metadata':{'namespace':'fn','id':'123','keyImages':[{'type':'DieselGameBoxTall','url':'https://example.com/cover.jpg'}]}},{'app_name':'DLC','app_title':'DLC','metadata':{'mainGameItem':{'id':'123'}}}]); self.assertEqual(len(rows),1); self.assertEqual(rows[0]['id'],'epic:Fortnite'); self.assertTrue(rows[0]['cover'].endswith('cover.jpg'))
 def test_gog_cache(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'galaxy.db'; c=sqlite3.connect(p); c.executescript('CREATE TABLE ProductPurchaseDates(gameReleaseKey TEXT); CREATE TABLE GamePieces(releaseKey TEXT,gamePieceTypeId INTEGER,value TEXT); CREATE TABLE GamePieceTypes(id INTEGER,type TEXT); INSERT INTO GamePieceTypes VALUES(1,"title"); INSERT INTO ProductPurchaseDates VALUES("gog_123"),("steam_321");'); c.executemany('INSERT INTO GamePieces VALUES(?,1,?)',[(k,json.dumps({'title':n})) for k,n in [('gog_123','Owned'),('gog_999','Not owned'),('steam_321','Steam')]]); c.commit(); c.close(); self.assertEqual([x['id'] for x in stores.gog_rows(p)],['gog:123'])
 def test_preserve_install(self):
  with tempfile.TemporaryDirectory() as d, patch.object(gv,'DATA',Path(d)):
   c=gv.db(); a=dict(id='gog:1',name='Test',platform='GOG',installed=1,target='C:/test.exe',cover='https://example.com/a.jpg',source='gog',hours=None); gv.merge(c,[a]); c.execute("UPDATE games SET status='Pendiente',notes='hello' WHERE id='gog:1'"); gv.merge(c,[{**a,'installed':0,'target':'gog-library:1','cover':''}]); row=c.execute('SELECT * FROM games').fetchone(); self.assertEqual((row['installed'],row['target'],row['status'],row['notes'],row['cover']),(1,'C:/test.exe','Pendiente','hello','https://example.com/a.jpg')); c.close()

class EpicImport(unittest.TestCase):
 def result(self,stdout='',stderr='',code=0):
  from subprocess import CompletedProcess
  return CompletedProcess([],code,stdout,stderr)
 def test_cli_json_with_prefix(self):
  payload=[{'app_name':'test','app_title':'Game ñ','metadata':{'categories':None,'keyImages':None}}]
  with patch.object(stores,'_epic_command',return_value=self.result('Info\n'+json.dumps(payload))):
   self.assertEqual(stores.epic_library()[0]['name'],'Game ñ')
 def test_no_raw_credentials_in_error(self):
  with patch.object(stores,'_epic_command',return_value=self.result(stderr='Login failed SECRET_TOKEN',code=1)):
   with self.assertRaisesRegex(ValueError,'Epic rechazó la sesión') as exc: stores.epic_library()
   self.assertNotIn('SECRET_TOKEN',str(exc.exception))
 def test_empty_output_is_failure(self):
  with patch.object(stores,'_epic_command',return_value=self.result()):
   with self.assertRaisesRegex(ValueError,'JSON'): stores.epic_library()
 def test_unknown_entries_is_failure(self):
  with patch.object(stores,'_epic_command',return_value=self.result('[{"unexpected":1}]')):
   with self.assertRaisesRegex(ValueError,'ninguno'): stores.epic_library()
 def test_graphical_auth_no_console(self):
  with patch.object(stores.os,'name','nt'),patch.object(stores,'legendary_cmd',return_value=['python','worker.py','--legendary']),patch.object(stores.subprocess,'run',return_value=self.result()) as run:
   stores.epic_auth(); self.assertEqual(run.call_args.args[0],['python','worker.py','--epic-login']); self.assertEqual(run.call_args.kwargs['stdin'],stores.subprocess.DEVNULL)
 def test_graphical_failure_stage(self):
  with patch.object(stores.os,'name','nt'),patch.object(stores,'legendary_cmd',return_value=['python','worker.py','--legendary']),patch.object(stores.subprocess,'run',return_value=self.result(code=24)):
   with self.assertRaisesRegex(ValueError,'E24'): stores.epic_auth()
 def test_empty_valid_library(self):
  with patch.object(stores,'_epic_command',return_value=self.result('[]')):
   with self.assertRaisesRegex(ValueError,'E27'): stores.epic_library()
 def test_gog_cleanup_preserves_progress(self):
  with tempfile.TemporaryDirectory() as d,patch.object(gv,'DATA',Path(d)),patch.object(gv.gog_direct,'auth_path',return_value=Path(d)/'session'),patch.object(stores,'gog_rows',return_value=[]):
   with gv.db() as c:
    def row(i,n): return dict(id='gog:'+str(i),name=n,platform='GOG',installed=0,target='gog-library:'+str(i),cover='',source='gog',hours=None)
    gv.merge(c,[row(1,'Gear - discount code'),row(2,'Game Overlay 2'),row(3,'Blood West - Amazon Prime')]); c.execute("UPDATE games SET notes='keep' WHERE id='gog:2'")
    self.assertEqual(gv.store_sync(c,'gog')['hidden'],3)
    self.assertEqual([r[0] for r in c.execute('SELECT hidden FROM games ORDER BY id')],[1,1,1])

 def test_gog_amazon_filter(self):
  self.assertTrue(stores.gog_excluded('Blood West - Amazon Prime'))
  self.assertTrue(stores.gog_excluded('DOOM - Amazon Luna'))
  self.assertFalse(stores.gog_excluded('Blood West'))
 def test_gog_install(self):
  with patch.object(stores,'galaxy_client',return_value=Path('GalaxyClient.exe')),patch.object(stores.subprocess,'Popen') as launch,patch.object(stores.time,'sleep'),patch.object(stores.os,'startfile',create=True) as uri:
   gv.launch('gog-library:123'); self.assertEqual(launch.call_args_list[0].args[0],['GalaxyClient.exe']); self.assertEqual(launch.call_args.args[0],['GalaxyClient.exe','/gameId=123','/command=installGame']); uri.assert_called_with('goggalaxy://openGameView/123')
 def test_gog_legacy_target_migration(self):
  with tempfile.TemporaryDirectory() as d,patch.object(gv,'DATA',Path(d)):
   with gv.db() as c:
    gv.merge(c,[dict(id='gog:123',name='Test',platform='GOG',installed=0,target='https://gog.com/game/test',cover='',source='gog',hours=None)])
    c.execute("UPDATE games SET notes='keep', status='Pendiente' WHERE id='gog:123'")
   with gv.db() as c:
    row=c.execute("SELECT target,notes,status FROM games WHERE id='gog:123'").fetchone()
    self.assertEqual(tuple(row),('gog-library:123','keep','Pendiente'))

 def test_epic_serialized_asset(self):
  payload={'app_name':'Example','title':'Example game','metadata':{'title':'Example game','namespace':'abc','id':'123'}}
  self.assertEqual(stores.epic_rows([payload])[0]['name'],'Example game')
  payload={'metadata':{'title':'Other game','namespace':'abc','id':'123'},'asset_infos':{'Windows':{'app_name':'Other'}}}
  self.assertEqual(stores.epic_rows([payload])[0]['id'],'epic:Other')
 def test_epic_release_fallback(self):
  payload={'metadata':{'title':'Game','releaseInfo':[{'platform':['Windows'],'appId':'GameId'}]}}
  self.assertEqual(stores.epic_rows([payload])[0]['id'],'epic:GameId')

 def test_epic_real_catalog_categories(self):
  payload={'app_name':'ExampleGame','app_title':'Example Game','asset_infos':{'Windows':{'app_name':'ExampleGame'}},'metadata':{'id':'123','namespace':'example','categories':[{'path':'games'},{'path':'applications'}],'mainGameItem':None,'keyImages':[{'type':'DieselGameBoxTall','url':'https://example.com/cover.jpg'}]},'dlcs':[]}
  rows=stores.epic_rows([payload]); self.assertEqual(len(rows),1); self.assertEqual(rows[0]['name'],'Example Game'); self.assertEqual(rows[0]['id'],'epic:ExampleGame'); self.assertTrue(rows[0]['cover'].endswith('cover.jpg'))
 def test_epic_84_games_regression(self):
  payload=[{'app_name':f'Game{i}','app_title':f'Game {i}','metadata':{'categories':[{'path':'games'},{'path':'applications'}]},'asset_infos':{},'dlcs':[],'achievements':{},'base_urls':[],'sidecar':{}} for i in range(84)]
  with patch.object(stores,'_epic_command',return_value=self.result(json.dumps(payload))):
   self.assertEqual(len(stores.epic_library()),84)
 def test_epic_non_game_categories(self):
  payload=[{'app_name':'Asset','app_title':'Asset','metadata':{'categories':[{'path':'assets'},{'path':'applications'}]}},{'app_name':'UE','app_title':'UE','metadata':{'namespace':'ue'}},{'app_name':'DLC','app_title':'DLC','metadata':{'mainGameItem':{'id':'123'}}}]
  self.assertEqual(stores.epic_rows(payload),[])
