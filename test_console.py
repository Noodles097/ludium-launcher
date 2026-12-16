import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import gamevault as g
class ConsoleTests(unittest.TestCase):
 def test_import_and_duplicate(self):
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)):
   with g.db() as c:
    self.assertEqual(g.console_import(c,'PS5','Físico',['Astro Bot','  Astro Bot  '])['count'],1)
    row=c.execute('SELECT * FROM games').fetchone();self.assertEqual((row['target'],row['installed'],row['ownership'],row['console_format']),('',0,'own','Físico'))
    c.execute("UPDATE games SET notes='test'")
    self.assertEqual(g.console_import(c,'PS5','Físico',['Astro Bot'])['count'],0)
    self.assertEqual(c.execute('SELECT notes FROM games').fetchone()[0],'test')
    self.assertEqual(g.console_import(c,'PS5','Suscripción',['Otro'])['count'],1)
    self.assertEqual(c.execute("SELECT ownership FROM games WHERE name='Otro'").fetchone()[0],'unknown')
 def test_invalid(self):
  with tempfile.TemporaryDirectory() as t, patch.object(g,'DATA',Path(t)):
   with g.db() as c:
    with self.assertRaises(ValueError):g.console_import(c,'Steam','Digital',['x'])
    with self.assertRaises(ValueError):g.console_import(c,'PS5','invalid',['x'])
    with self.assertRaises(ValueError):g.manual_game(dict(name='x',platform='PS5',target=''))
