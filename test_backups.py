import hashlib,json,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import backups,gamevault,updates

class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.data=Path(self.temp.name)
        self.patcher=patch.object(gamevault,'DATA',self.data)
        self.patcher.start();self.addCleanup(self.patcher.stop)
        with gamevault.db() as c:
            gamevault.merge(c,[dict(id='manual:1',name='Test',platform='Otro',installed=0,target='',cover='',source='manual',hours=None)])
            c.execute("UPDATE games SET notes='original' WHERE id='manual:1'")
        self.cover=b'\xff\xd8\xffmock'
        self.name=hashlib.sha256(self.cover).hexdigest()+'.jpg'
        (self.data/'covers').mkdir();(self.data/'covers'/self.name).write_bytes(self.cover)
        (self.data/'steam.dpapi').write_bytes(b'private')
        (self.data/'update_settings.json').write_text('{"repo":"trusted/repo"}')
    def test_roundtrip(self):
        snap=backups.create(self.data)
        with zipfile.ZipFile(backups.folder(self.data)/snap['file']) as z:
            self.assertIn('covers/'+self.name,z.namelist())
            self.assertNotIn('steam.dpapi',z.namelist())
            self.assertNotIn('update_settings.json',z.namelist())
        with gamevault.db() as c:c.execute("UPDATE games SET notes='new'")
        (self.data/'covers'/self.name).unlink()
        backups.schedule(self.data,snap['file'])
        self.assertTrue(backups.list_backups(self.data)['pending'])
        result=backups.apply_pending(self.data)
        self.assertTrue(result['ok'],result)
        self.assertTrue(result['safety'])
        with gamevault.db() as c:self.assertEqual(c.execute('SELECT notes FROM games').fetchone()[0],'original')
        self.assertEqual((self.data/'covers'/self.name).read_bytes(),self.cover)
        self.assertEqual((self.data/'steam.dpapi').read_bytes(),b'private')
        self.assertEqual(json.loads((self.data/'update_settings.json').read_text())['repo'],'trusted/repo')
        self.assertFalse(backups.list_backups(self.data)['pending'])
    def test_daily(self):
        self.assertIsNotNone(backups.daily(self.data))
        self.assertIsNone(backups.daily(self.data))
    def test_reject_traversal(self):
        with self.assertRaises(ValueError):backups.schedule(self.data,'../evil.zip')
        p=backups.folder(self.data)/'manual-20260101-000000-000000.zip'
        with zipfile.ZipFile(p,'w') as z:z.writestr('../evil','bad')
        with self.assertRaises(ValueError):backups.schedule(self.data,p.name)
    def test_corrupt_database_preserves_current(self):
        snap=backups.create(self.data)
        p=backups.folder(self.data)/snap['file']
        with zipfile.ZipFile(p) as z:entries={n:z.read(n) for n in z.namelist()}
        entries['library.sqlite3']=b'not sqlite'
        with zipfile.ZipFile(p,'w') as z:
            for n,b in entries.items():z.writestr(n,b)
        backups.schedule(self.data,p.name)
        self.assertFalse(backups.apply_pending(self.data)['ok'])
        with gamevault.db() as c:self.assertEqual(c.execute('SELECT notes FROM games').fetchone()[0],'original')
    def test_history(self):
        updates.record_version(self.data);updates.record_version(self.data)
        self.assertEqual(len(updates.history(self.data)),1)
        self.assertEqual(updates.history(self.data)[0]['version'],updates.VERSION)
