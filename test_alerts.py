import unittest,sqlite3
from unittest.mock import patch
import smart,alerts
class AlertTests(unittest.TestCase):
 def setUp(self):
  mock=patch('giveaways.check',return_value=0);mock.start();self.addCleanup(mock.stop)
  self.c=sqlite3.connect(':memory:');self.addCleanup(self.c.close);self.c.row_factory=sqlite3.Row;smart.schema(self.c)
  smart.action(self.c,None,'smart_wish',{'id':42,'payload':{'name':'Game'},'target':20})
 def test_release(self):
  with patch('smart.config',return_value={'igdb_id':'a','igdb_secret':'b'}),patch('smart.catalog',return_value=[{'first_release_date':2000}]):
   self.assertEqual(alerts.check(self.c,None,1000)['count'],1)
   self.assertEqual(alerts.check(self.c,None,1001)['count'],0)
 def test_price(self):
  ident='12345678-1234-1234-1234-123456789012'
  with patch('smart.config',return_value={'itad':'a'}),patch('smart.prices',return_value=[{'id':ident,'title':'Game'}]),patch('smart.price_details',return_value={'prices':[{'id':ident,'current':{'price':{'amount':15,'currency':'EUR'}}}]}):
   self.assertEqual(alerts.check(self.c,None,1000)['count'],1)
   self.assertEqual(alerts.check(self.c,None,1001)['count'],0)
   self.assertEqual(alerts.action(self.c,None,'smart_alert_data',{})['unread'],1)
   alerts.action(self.c,None,'smart_alert_read',{'all':True});self.assertEqual(alerts.action(self.c,None,'smart_alert_data',{})['unread'],0)
 def test_currency(self): self.assertIsNone(alerts.amount({'price':{'amount':1,'currency':'USD'}}))
 def test_rule(self):
  alerts.action(self.c,None,'smart_alert_rule',{'id':42,'days':15,'price':False});self.assertEqual(alerts.prefs(self.c,'42')[0]['days'],15)
  with self.assertRaises(ValueError):alerts.action(self.c,None,'smart_alert_rule',{'id':42,'days':99})
