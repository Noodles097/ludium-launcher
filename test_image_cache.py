import tempfile,unittest
from unittest.mock import patch,MagicMock
import image_cache
class ImageCacheTest(unittest.TestCase):
    url='https://images.igdb.com/igdb/image/upload/t_cover_big/example.jpg'
    def test_block_unknown(self):
        for url in ('http://images.igdb.com/a','https://127.0.0.1/a','https://images.igdb.com.evil.test/a','https://user@images.igdb.com/a','https://images.igdb.com:444/a'):
            self.assertFalse(image_cache.allowed(url))
        self.assertTrue(image_cache.allowed(self.url))
    def test_persistent_hit(self):
        with tempfile.TemporaryDirectory() as d:
            raw=b'\xff\xd8\xffexample'
            opener=MagicMock()
            response=opener.open.return_value.__enter__.return_value
            response.geturl.return_value=self.url;response.read.return_value=raw
            with patch.object(image_cache,'build_opener',return_value=opener):
                self.assertEqual(image_cache.get(d,self.url),(raw,'image/jpeg'))
                self.assertEqual(image_cache.get(d,self.url),(raw,'image/jpeg'))
                self.assertEqual(opener.open.call_count,1)
            self.assertEqual(image_cache.stats(d)['count'],1)
            self.assertEqual(image_cache.clear(d)['count'],0)
    def test_non_image_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            opener=MagicMock()
            response=opener.open.return_value.__enter__.return_value
            response.geturl.return_value=self.url+'?x=1';response.read.return_value=b'<html>bad</html>'
            with patch.object(image_cache,'build_opener',return_value=opener):
                self.assertIsNone(image_cache.get(d,self.url+'?x=1'))
            self.assertEqual(image_cache.stats(d)['count'],0)
