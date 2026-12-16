import unittest,sqlite3,tempfile,json
from pathlib import Path
from unittest.mock import patch
import local_covers as lc,smart
class Tests(unittest.TestCase):
 def test_exact(self):
  g={'name':'Game™','id':'gog:1','platform':'GOG','console_format':None}
  with patch('local_covers.get',return_value=json.dumps({'items':[{'type':'app','id':42,'name':'Game'},{'type':'app','id':43,'name':'Game 2'}]}).encode()): self.assertEqual(lc.candidates(g),[42])
 def test_ambiguous(self):
  g={'name':'Game','id':'gog:1','platform':'GOG','console_format':None}
  with patch('local_covers.get',return_value=json.dumps({'items':[{'type':'app','id':42,'name':'Game'},{'type':'app','id':43,'name':'Game'}]}).encode()): self.assertEqual(lc.candidates(g),[])
 def test_console(self): self.assertEqual(lc.candidates({'name':'Game','id':'manual:1','platform':'PS5','console_format':'Físico'}),[])
 def test_cache(self):
  with tempfile.TemporaryDirectory() as d:
   c=sqlite3.connect(':memory:');self.addCleanup(c.close);c.row_factory=sqlite3.Row;c.execute('CREATE TABLE games(id,name,platform,console_format,custom_cover,auto_cover)');c.execute("INSERT INTO games VALUES('steam:42','Game','Steam',NULL,NULL,NULL)")
   with patch('local_covers.get',return_value=b'\xff\xd8\xfftest') as get:
    self.assertEqual(lc.fetch_cover(c,Path(d),'steam:42')['status'],'descargada');self.assertEqual(lc.fetch_cover(c,Path(d),'steam:42')['status'],'en caché');get.assert_called_once()
   c.execute("UPDATE games SET custom_cover='personal.jpg'");self.assertEqual(lc.fetch_cover(c,Path(d),'steam:42')['status'],'personalizada')
 def test_no_shared(self): self.assertFalse(smart.provider_available({'shared_url':'https://example.com'},'igdb'))
