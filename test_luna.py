import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import gamevault as g
import luna
class LunaTests(unittest.TestCase):
 def test_urls(self):
  self.assertTrue(all(luna.valid_url(x['target']) for x in luna.rows()))
  self.assertFalse(luna.valid_url('https://luna.amazon.com.evil.example/game/foo/B0HTCV3TN7'))
 def test_merge(self):
  with tempfile.TemporaryDirectory() as t,patch.object(g,'DATA',Path(t)):
   with g.db() as c:
    g.merge(c,luna.rows());c.execute("UPDATE games SET notes='keep'");g.merge(c,luna.rows())
    self.assertEqual(c.execute("SELECT count(*) FROM games WHERE source='luna' AND ownership='unknown' AND installed=0 AND notes='keep'").fetchone()[0],5)
