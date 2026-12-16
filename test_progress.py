import unittest, sqlite3
from unittest.mock import patch
import progress, extra_stores
class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');self.c.executescript('CREATE TABLE progress_categories(name TEXT PRIMARY KEY COLLATE NOCASE); CREATE TABLE games(status TEXT); INSERT INTO games VALUES("Sin clasificar");')
    def tearDown(self): self.c.close()
    def test_create(self):
        self.assertIn('Para jugar pronto',progress.change(self.c,'add','Para jugar pronto'))
        with self.assertRaises(ValueError): progress.change(self.c,'add','para jugar pronto')
        with self.assertRaises(ValueError): progress.change(self.c,'add','Biblioteca')
    def test_rename_delete(self):
        progress.change(self.c,'add','Pronto');self.c.execute('UPDATE games SET status="Pronto"');progress.change(self.c,'rename','Pronto','Después');self.assertEqual(self.c.execute('SELECT status FROM games').fetchone()[0],'Después');progress.change(self.c,'delete','Después');self.assertEqual(self.c.execute('SELECT status FROM games').fetchone()[0],'Sin clasificar')
    def test_hours(self):
        self.assertIsNone(progress.number(''));self.assertEqual(progress.number('12.5'),12.5)
        for v in ['nan','inf',-1]:
            with self.assertRaises(ValueError): progress.number(v)
    def test_battle(self):
        self.assertEqual(extra_stores.battle_registry_code('Diablo IV','"C:\\Battle.net\\Agent.exe" --uid=fen'),'fen')
        self.assertIsNone(extra_stores.battle_registry_code('Battle.net','--uid=battle.net'))

    def test_public_game(self):
        import json
        row={'game_id':123,'game_name':'Black Myth: Wukong','comp_main':126000,'comp_plus':180000,'comp_100':252000}
        data={'props':{'pageProps':{'game':{'data':{'game':[row]}}}}}
        page='<script id="__NEXT_DATA__" type="application/json">'+json.dumps(data)+'</script>'
        self.assertEqual(progress.public_game(page,'123','Black Myth Wukong'),dict(id='123',name='Black Myth: Wukong',main=35,extra=50,complete=70,exact=True))
        self.assertIsNone(progress.public_game(page,'999','Black Myth Wukong'))
    def test_lookup_failure(self):
        import sys
        with patch.dict(sys.modules,{'howlongtobeatpy':None}), patch('progress.public_lookup',return_value=[]):
            with self.assertRaisesRegex(ValueError,'no devolvió datos'): progress.lookup('Test')
    def test_lookup_fallback(self):
        import sys
        row=dict(id='123',name='Test',main=10,extra=None,complete=None,exact=True)
        with patch.dict(sys.modules,{'howlongtobeatpy':None}), patch('progress.public_lookup',return_value=[row]):
            self.assertEqual(progress.lookup('Test'),[row])
