import unittest,tempfile
from unittest.mock import patch
from pathlib import Path
import xbox_store as x
import gamevault as g

def product(id='9ABCDEF12345'):
    return {'ProductId':id,'ProductKind':'Game','LocalizedProperties':[{'ProductTitle':'Example','Images':[{'ImagePurpose':'Poster','Uri':'//store-images.s-microsoft.com/example'}]}],'Properties':{'PackageFamilyName':'Example_123'}}
class XboxTests(unittest.TestCase):
    def test_ids(self):
        self.assertEqual(x.product_ids([{'title':'PC'},{'id':'9ABCDEF12345'},{'id':'9ABCDEF12345'},{'id':'bad'}]),['9ABCDEF12345'])
    def test_catalog(self):
        row=x.parse_product(product(),{}); self.assertEqual(row['target'],'msxbox://game/?productId=9ABCDEF12345'); self.assertEqual(row['cover'],'https://store-images.s-microsoft.com/example'); self.assertEqual(row['installed'],0)
    def test_installed(self):
        row=x.parse_product(product(),{'example_123':'Example_123!Game'}); self.assertEqual(row['target'],'shell:AppsFolder\\Example_123!Game'); self.assertEqual(row['installed'],1)
    def test_reject_non_game(self):
        self.assertIsNone(x.parse_product(dict(product(),ProductKind='Application'),{}))
    def test_library(self):
        with patch.object(x,'get',side_effect=[[{'id':'9ABCDEF12345'}],{'Products':[product()]}]),patch.object(x,'installed_apps',return_value={}):
            rows,ok=x.library(); self.assertEqual(len(rows),1); self.assertTrue(ok)
    def test_incomplete(self):
        with patch.object(x,'get',side_effect=[[{'id':'9ABCDEF12345'}],{'Products':[]}]),patch.object(x,'installed_apps',return_value={}):
            with self.assertRaises(ValueError): x.library()
    def test_catalog_refresh_preserves_ownership(self):
        row=x.parse_product(product(),{}); second=x.parse_product(product('9ABCDEF12346'),{})
        with tempfile.TemporaryDirectory() as t,patch.object(g,'DATA',Path(t)),patch.object(x,'library',side_effect=[([row],True),([second],True)]):
            with g.db() as c:
                g.store_sync(c,'xbox'); c.execute("UPDATE games SET ownership='own',notes='keep' WHERE id=?",(row['id'],)); g.store_sync(c,'xbox')
                self.assertEqual(tuple(c.execute('SELECT ownership,gamepass,notes FROM games WHERE id=?',(row['id'],)).fetchone()),('own',0,'keep'))
                self.assertEqual(tuple(c.execute('SELECT ownership,gamepass FROM games WHERE id=?',(second['id'],)).fetchone()),('unknown',1))

class XboxOwnedTests(unittest.TestCase):
    def test_confirmed_pc_and_console_unknown(self):
        pc=product();pc['Properties']['Platforms']=['PC'];other=product('9ABCDEF12346')
        with patch.object(x,'get',return_value={'Products':[pc,other]}),patch.object(x,'installed_apps',return_value={}):
            rows,rejected=x.owned_candidates('https://www.xbox.com/es-ES/games/store/example/9ABCDEF12345\n9ABCDEF12346')
        self.assertEqual(len(rows),1);self.assertEqual(len(rejected),1)
    def test_reject_foreign_url(self):
        with self.assertRaises(ValueError): x.owned_candidates('https://example.com/9ABCDEF12345')
    def test_manual_ownership_preserves_catalog_and_notes(self):
        row=x.parse_product(product(),{})
        with tempfile.TemporaryDirectory() as t,patch.object(g,'DATA',Path(t)),patch.object(x,'owned_candidates',return_value=([row],[])):
            with g.db() as c:
                g.merge(c,[row]);c.execute("UPDATE games SET gamepass=1,notes='keep' WHERE id=?",(row['id'],))
                g.import_xbox_owned(c,'9ABCDEF12345')
                self.assertEqual(tuple(c.execute('SELECT ownership,gamepass,notes FROM games').fetchone()),('own',1,'keep'))

class XboxOrderTests(unittest.TestCase):
    def test_only_product_links(self):
        self.assertEqual(x.order_product_ids(['https://www.xbox.com/es-ES/games/store/foo/9ABCDEF12345','https://apps.microsoft.com/detail/9ABCDEF12345','https://evil.example/store/9ABCDEF12346','https://account.microsoft.com/billing/orders/9ABCDEF12347','https://www.microsoft.com/other/9ABCDEF12348','https://www.microsoft.com/store/productId/9ABCDEF12349?secret=ignored']),['9ABCDEF12345','9ABCDEF12349'])
    def test_availability_pc(self):
        pc=product();pc['DisplaySkuAvailabilities']=[{'Availabilities':[{'Conditions':{'ClientConditions':{'AllowedPlatforms':[{'PlatformName':'Windows.Desktop'}]}}}]}]
        with patch.object(x,'get',return_value={'Products':[pc]}),patch.object(x,'installed_apps',return_value={}):
            rows,rejected=x.owned_candidates('9ABCDEF12345')
        self.assertEqual(len(rows),1);self.assertEqual(rejected,[])

class XboxOrdersHttpTests(unittest.TestCase):
    def test_orders_bridge(self):
        import threading, json, urllib.request, urllib.error
        from unittest.mock import Mock
        import gamevault as gv
        server=gv.ThreadingHTTPServer(('127.0.0.1',0),gv.Handler)
        server.desktop_api=Mock()
        server.desktop_api.open_xbox_orders.return_value={'ok':True}
        server.desktop_api.read_xbox_orders.return_value={'ids':['9N1234567890']}
        t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
        def post(path,token=gv.TOKEN):
            req=urllib.request.Request(f'http://127.0.0.1:{server.server_port}/api/{path}',data=b'{}',headers={'X-Token':token,'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=5) as r: return json.load(r)
        try:
            self.assertEqual(post('xbox_orders_open'),{'ok':True})
            self.assertEqual(post('xbox_orders_read'),{'ids':['9N1234567890']})
            with self.assertRaises(urllib.error.HTTPError) as err: post('xbox_orders_read','wrong')
            self.assertEqual(err.exception.code,403)
            server.desktop_api.read_xbox_orders.assert_called_once_with()
        finally:
            server.shutdown(); server.server_close(); t.join()

class XboxTitleFallbackTests(unittest.TestCase):
    def test_visible_titles(self):
        self.assertEqual(x.order_titles('Número de pedido 1234567890\nMinecraft: Java & Bedrock Edition for PC\nUSD$0.00\nCanjeados\nRemnant: From the Ashes - Complete Edition\nCompletado\nOther\nReembolsado'),['Minecraft: Java & Bedrock Edition for PC','Remnant: From the Ashes - Complete Edition'])
    def test_exact_search(self):
        from unittest.mock import patch
        with patch.object(x,'get',return_value={'Results':[{'ProductId':'9ABCDEF12345','Title':'Minecraft™'},{'ProductId':'9ABCDEF12346','Title':'Minecraft DLC'}]}):
            self.assertEqual(x.find_order_titles(['Minecraft']),(['9ABCDEF12345'],[]))
