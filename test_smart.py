import unittest,sqlite3,tempfile
from pathlib import Path
import smart
class SmartTests(unittest.TestCase):
 def setUp(self):
  self.c=sqlite3.connect(':memory:');self.addCleanup(self.c.close);self.c.row_factory=sqlite3.Row;smart.schema(self.c);self.c.execute('CREATE TABLE games(id TEXT PRIMARY KEY,name TEXT,platform TEXT)');self.c.execute("INSERT INTO games VALUES('g','Game','Steam')")
 def test_norm(self): self.assertEqual(smart.norm('Test™: Game'),smart.norm('Test Game'))
 def test_wish(self):
  smart.action(self.c,None,'smart_wish',{'id':1,'payload':{'name':'Game'},'target':12});self.assertEqual(smart.action(self.c,None,'smart_data',{})['wishlist'][0]['target'],12)
 def test_rating(self):
  smart.action(self.c,None,'smart_meta',{'id':'g','rating':9,'favorite':True});self.assertEqual(smart.action(self.c,None,'smart_data',{})['meta']['g']['personal_rating'],9)
 def test_session(self):
  smart.action(self.c,None,'smart_session',{'id':'g'});smart.action(self.c,None,'smart_session',{'id':'g','stop':True});self.assertIsNotNone(smart.action(self.c,None,'smart_data',{})['sessions'][0]['ended'])
 def test_backup(self):
  with tempfile.TemporaryDirectory() as d:
   self.c.commit();name=smart.backup(self.c,Path(d));self.assertTrue((Path(d)/'backups'/name).exists())

 def test_upcoming_featured(self):
  from unittest.mock import patch
  with patch('smart.time.time',return_value=1000),patch('smart.igdb',return_value=[]) as provider:
   smart.catalog({}, {'mode':'upcoming'})
   query=provider.call_args.args[1]
   self.assertIn('first_release_date > 1000',query)
   self.assertIn(str(1000+365*86400),query)
   self.assertIn('sort hypes desc',query)
   self.assertIn('game_type = (0,8,9)',query)
 def test_upcoming_period(self):
  from unittest.mock import patch
  with patch('smart.time.time',return_value=1000),patch('smart.igdb',return_value=[]) as provider:
   smart.catalog({}, {'mode':'upcoming','days':90})
   self.assertIn(str(1000+90*86400),provider.call_args.args[1])
   with self.assertRaises(ValueError): smart.catalog({}, {'mode':'upcoming','days':1})

 def test_catalog_media_fields(self):
  from unittest.mock import patch
  with patch('smart.igdb',return_value=[{'id':42,'videos':[{'video_id':'abcdefghijk'}]}]) as provider:
   rows=smart.catalog({}, {'mode':'detail','id':42})
   query=provider.call_args.args[1]
   for field in ('videos.video_id','videos.name','screenshots.image_id','involved_companies.publisher','where id = 42'):
    self.assertIn(field,query)
   self.assertEqual(rows[0]['videos'][0]['video_id'],'abcdefghijk')
   with self.assertRaises(ValueError): smart.catalog({}, {'mode':'detail','id':0})
 def test_deals_list(self):
  from unittest.mock import patch
  with patch('smart.request',return_value={'list':[{'title':'Game'}]}) as provider:
   self.assertEqual(smart.deal_list({'itad':'key'})[0]['title'],'Game')
   self.assertIn('country=ES',provider.call_args.args[0])
   self.assertIn('sort=-cut',provider.call_args.args[0])
  with self.assertRaises(ValueError): smart.deal_list({})
 def test_card_price_exact_and_cache(self):
  from unittest.mock import patch
  ident='12345678-1234-1234-1234-123456789abc';smart.PRICE_CACHE.clear()
  with patch('smart.prices',return_value=[{'id':ident,'title':'Game'}]) as search,patch('smart.price_details',return_value={'prices':[{'id':ident,'current':{'price':{'amount':0,'currency':'EUR'}}}]}) as detail:
   self.assertEqual(smart.card_price({'itad':'key'},'Game')['status'],'ok')
   smart.card_price({'itad':'key'},'Game');self.assertEqual(detail.call_count,1)
   self.assertEqual(smart.card_price({'itad':'key'},'Different')['status'],'unmatched')

