import unittest,tempfile
from unittest.mock import patch
import updates
class UpdatesTest(unittest.TestCase):
    def payload(self): return {'tag_name':'v0.31.0','assets':[{'name':'Ludium_Setup.exe','state':'uploaded','size':20,'digest':'sha256:'+'a'*64,'browser_download_url':'https://github.com/test/ludium/releases/download/v0.31.0/Ludium_Setup.exe'}]}
    def test_release(self): self.assertTrue(updates.release('test/ludium',self.payload())['available'])
    def test_no_downgrade(self):
        p=self.payload();p['tag_name']='v0.26.4';self.assertFalse(updates.release('test/ludium',p)['available'])
    def test_digest(self):
        p=self.payload();p['assets'][0]['digest']='';self.assertRaises(ValueError,updates.release,'test/ludium',p)
    def test_wrong_url(self):
        p=self.payload();p['assets'][0]['browser_download_url']='https://evil.test/Ludium_Setup.exe';self.assertRaises(ValueError,updates.release,'test/ludium',p)
    def test_config(self):
        with tempfile.TemporaryDirectory() as d:
            updates.save(d,'https://github.com/test/ludium',False);self.assertEqual(updates.config(d),{'repo':'test/ludium','automatic':False})
    def test_prerelease(self):
        p=self.payload();p['prerelease']=True;self.assertFalse(updates.release('test/ludium',p)['available'])

