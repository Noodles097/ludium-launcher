import unittest,sqlite3
from contextlib import closing
from unittest.mock import patch
import giveaways,alerts
class Gifts(unittest.TestCase):
 def test_parse(self):
  row=dict(id=1,title='Test Giveaway',status='Active',type='Game',open_giveaway_url='https://www.gamerpower.com/open/test',end_date='N/A')
  self.assertEqual(len(giveaways.parse([row,row],100)),1)
  self.assertEqual(giveaways.parse([dict(row,end_date='1970-01-01 00:00:01')],100),[])
  self.assertTrue(giveaways.parse([dict(row,description='Free weekend')],100)[0]['temporary'])
 def test_alert(self):
  with closing(sqlite3.connect(':memory:')) as c:
   alerts.schema(c);c.execute('CREATE TABLE games(name,ownership)');c.execute('CREATE TABLE wishlist(payload)')
   row=dict(id='1',title='Test',kind='Game',temporary=False,end=200)
   with patch('giveaways.feed',return_value=[row]):
    self.assertEqual(giveaways.check(c,100),2);self.assertEqual(giveaways.check(c,101),0)
    giveaways.action(c,'/api/gift_claim',{'id':'1','claimed':True});self.assertTrue(giveaways.rows_for(c,[row])[0]['claimed'])
