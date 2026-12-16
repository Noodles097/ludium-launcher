import unittest
from unittest.mock import patch
import gog_direct as gog
import stores
from pathlib import Path
class DirectGOG(unittest.TestCase):
    def test_code(self):
        self.assertEqual(gog.parse_code('https://embed.gog.com/on_login_success?origin=client&code=abc123'),'abc123')
        for url in ['https://evil.example/on_login_success?code=abc','http://embed.gog.com/on_login_success?code=abc','https://embed.gog.com/on_login_success']:
            with self.assertRaises(ValueError): gog.parse_code(url)
    def test_library_pagination(self):
        responses=[{'totalPages':2,'products':[{'id':12,'title':'Game A','image':'//images.gog.com/a.jpg'},{'id':13,'title':'Movie','isGame':False}]},{'totalPages':2,'products':[{'id':12,'title':'Game A'},{'id':'14','title':'Game B','image':'https://images.gog.com/b.jpg'}]}]
        with patch.object(gog,'request',side_effect=responses) as req:
            rows=gog.fetch_library('example-test-token')
        self.assertEqual([x['id'] for x in rows],['gog:12','gog:14'])
        self.assertEqual(req.call_count,2)
        self.assertEqual(rows[1]['cover'],'https://images.gog.com/b.jpg')
    def test_malformed_page(self):
        with patch.object(gog,'request',return_value={'products':[]}):
            with self.assertRaises(ValueError): gog.fetch_library('test')
    def test_frozen_epic_worker(self):
        with patch.object(stores.sys,'frozen',True,create=True),patch.object(stores.sys,'executable',str(Path('/app/GameVault.exe'))):
            self.assertEqual(stores.legendary_cmd(),[str(Path('/app/worker/GameVaultWorker.exe')),'--legendary'])
    def test_cover_formats(self):
        h='a'*64
        expected='https://images.gog.com/'+h+'_glx_vertical_cover.webp'
        self.assertEqual(gog.cover_url(h),expected)
        self.assertEqual(gog.cover_url('//images.gog.com/'+h),expected)
        self.assertEqual(gog.cover_url('https://images.gog.com/test.jpg'),'https://images.gog.com/test.jpg')
        self.assertEqual(gog.cover_url('http://images.gog.com/test.jpg'),'')
    def test_extras_filtered_but_editions_preserved(self):
        data={'totalPages':1,'products':[{'id':1,'title':'CDPR Gear - discount code'},{'id':2,'title':'Cyberpunk 2077 REDmod'},{'id':3,'title':'Blood West - Amazon Prime'},{'id':4,'title':'Blood West'}]}
        with patch.object(gog,'request',return_value=data):
            self.assertEqual([x['id'] for x in gog.fetch_library('test')],['gog:3','gog:4'])
    def test_login_worker(self):
        import subprocess
        with patch.object(gog.os,'name','nt'),patch.object(gog.sys,'frozen',True,create=True),patch.object(gog.sys,'executable','/app/GameVault.exe'),patch.object(gog.subprocess,'run',return_value=subprocess.CompletedProcess([],0)) as run,patch.object(gog,'auth_path') as path:
            # Path construction uses WindowsPath on Windows; use a platform-neutral fake here.
            from pathlib import PurePosixPath
            with patch.object(gog,'Path',PurePosixPath):
                path.return_value.exists.return_value=True
                self.assertEqual(gog.open_login(),{})
                self.assertEqual(run.call_args.args[0][-1],'--gog-login')
    def test_cancelled_login(self):
        import subprocess
        from pathlib import PurePosixPath
        with patch.object(gog.os,'name','nt'),patch.object(gog.sys,'frozen',True,create=True),patch.object(gog,'Path',PurePosixPath),patch.object(gog.subprocess,'run',return_value=subprocess.CompletedProcess([],2)):
            with self.assertRaisesRegex(ValueError,'cancelado'): gog.open_login()
