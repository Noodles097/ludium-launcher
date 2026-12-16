import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import onboarding,gamevault as g
class OnboardingTests(unittest.TestCase):
 def test_detect(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);(root/'config').mkdir();(root/'config/loginusers.vdf').write_text('"users" { "76561198000000001" { "PersonaName" "Test" "MostRecent" "1" } }')
   self.assertEqual(onboarding.accounts([root],g.vdf)[0]['id'],'76561198000000001')
 def test_parse(self):
  rows=onboarding.parse_public(b'<gamesList><games><game><appID>12</appID><name>Test</name><hoursOnRecord>1,234.5</hoursOnRecord></game></games></gamesList>')
  self.assertEqual(rows[0]['hours'],1234.5)
 def test_empty(self):
  with self.assertRaises(ValueError): onboarding.parse_public(b'<gamesList><error>private</error></gamesList>')
 def test_persist(self):
  with tempfile.TemporaryDirectory() as t,patch.object(g,'DATA',Path(t)):
   with g.db() as c,patch.object(onboarding,'public_games',return_value=[dict(id='steam:12',name='Test',platform='Steam',installed=0,target='steam://rungameid/12',cover='',source='steam',hours=1)]):
    g.steam_public(c,'76561198000000001');self.assertTrue(g.settings(c)['steam_connected']);self.assertEqual(c.execute('select ownership from games').fetchone()[0],'unknown');self.assertEqual(g.steam_sync(c)['count'],1)
