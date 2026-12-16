import unittest, tempfile, sqlite3, json
from pathlib import Path
from unittest.mock import patch
import ea_store
class EATests(unittest.TestCase):
    def test_installed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'Jedi'/ '__Installer'; p.mkdir(parents=True)
            (p/'installerdata.xml').write_text('<root><contentID>12345</contentID><offerID>Origin.OFR.1</offerID><gameTitle>Jedi</gameTitle></root>')
            g=ea_store.installed([Path(d)])[0]
            self.assertEqual(g['id'],'ea:Origin.OFR.1'); self.assertEqual(g['target'],'origin2://game/launch/?offerIds=12345'); self.assertEqual(g['installed'],1)
    def test_cache(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'g.db'; c=sqlite3.connect(p)
            c.executescript('CREATE TABLE ProductPurchaseDates(gameReleaseKey); CREATE TABLE GamePieces(releaseKey,gamePieceTypeId,value); CREATE TABLE GamePieceTypes(id,type); INSERT INTO GamePieceTypes VALUES(1,"title");')
            for key in ['origin_123','gog_321','steam_1']:
                c.execute('INSERT INTO ProductPurchaseDates VALUES(?)',(key,)); c.execute('INSERT INTO GamePieces VALUES(?,1,?)',(key,json.dumps({'title':key})))
            c.commit(); c.close(); result=ea_store.galaxy_library(p)
            self.assertEqual(len(result),1); self.assertEqual(result[0]['id'],'ea:123'); self.assertEqual(result[0]['target'],'origin2://game/launch/?offerIds=123&autoDownload=1')
    def test_empty(self):
        with patch('ea_store.installed',return_value=[]),patch('ea_store.galaxy_library',return_value=[]):
            with self.assertRaises(ValueError): ea_store.library(Path('missing'))
    def test_invalid_id(self):
        self.assertEqual(ea_store.target(['bad&x=1']), '')

    def test_trial(self):
        self.assertTrue(ea_store.is_trial('Titanfall 2 (Trial)'))
        self.assertFalse(ea_store.is_trial('Trials Rising'))
    def test_install_request(self):
        self.assertEqual(ea_store.target(['Origin.OFR.50.123'], True), 'origin2://game/launch/?offerIds=Origin.OFR.50.123&autoDownload=1')
    def test_dispatch(self):
        with patch('ea_store.os.name','nt'), patch('ea_store.os.startfile',create=True) as launch:
            uri=ea_store.target(['123_pc'],True); ea_store.launch(uri); launch.assert_called_once_with(uri)
