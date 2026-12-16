import unittest, tempfile, sqlite3, json
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import extra_stores as x
class ExtraTests(unittest.TestCase):
    def test_targets(self):
        self.assertEqual(x.row('ubisoft','123','Game')['target'],'uplay://install/123')
        self.assertEqual(x.row('amazon','abc','Game',True)['target'],'amazon-games://play/abc')
        self.assertIsNone(x.row('amazon','../bad','Game'))
    def test_cache(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'galaxy.db'
            with closing(sqlite3.connect(p)) as c, c:
                c.executescript('CREATE TABLE ProductPurchaseDates(gameReleaseKey); CREATE TABLE GamePieces(releaseKey,gamePieceTypeId,value); CREATE TABLE GamePieceTypes(id,type); INSERT INTO GamePieceTypes VALUES(1,"title");')
                for key in ['amazon_abc','uplay_123','battlenet_WOW','gog_123']:
                    c.execute('INSERT INTO ProductPurchaseDates VALUES(?)',(key,));c.execute('INSERT INTO GamePieces VALUES(?,1,?)',(key,json.dumps({'title':key})))
            for store in x.PLATFORMS:
                with patch.object(x,'installed',return_value=[]):
                    rows,local,cached=x.library(p,store);self.assertEqual((len(rows),local,cached),(1,0,1))
    def test_empty(self):
        with patch.object(x,'installed',return_value=[]):
            with self.assertRaises(ValueError): x.library(Path('/missing'), 'amazon')
    def test_amazon_local(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.sqlite'
            with closing(sqlite3.connect(p)) as c, c:
                c.execute('CREATE TABLE DbSet(Id,ProductTitle,InstallDirectory,Installed)');c.execute('INSERT INTO DbSet VALUES(?,?,?,1)',('abc','Game',d))
            self.assertEqual(x.amazon_installed(p)[0]['installed'],1)
