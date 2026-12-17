import tempfile
import unittest
from unittest.mock import patch
import background

class BackgroundTest(unittest.TestCase):
    def test_due(self):
        self.assertFalse(background.due(100,6,101))
        self.assertTrue(background.due(100,6,21700))
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(background.config(d)['close_to_tray'])
            self.assertFalse(background.config(d)['startup'])
    def test_save(self):
        with tempfile.TemporaryDirectory() as d, patch.object(background.os,'name','posix'):
            # On Windows pathlib must retain its native implementation.
            with patch.object(background,'Path',type(__import__('pathlib').Path(d))):
                p=background.save(d,{'close_to_tray':True,'sync_hours':12})
                self.assertTrue(p['close_to_tray'])
                self.assertEqual(background.config(d)['sync_hours'],12)
                with self.assertRaises(ValueError): background.save(d,{'sync_hours':3})
