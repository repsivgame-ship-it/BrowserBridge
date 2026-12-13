import unittest
from bridge import validate, allowed
class ValidationTests(unittest.TestCase):
    def test_allowed(self): self.assertTrue(allowed("https://example.com/"))
    def test_private(self): self.assertFalse(allowed("https://127.0.0.1/"))
    def test_fake(self): self.assertFalse(allowed("https://example.com.evil.test/"))
    def test_click(self): self.assertEqual(validate({"id":"x","steps":[{"action":"click","selector":"#go"}]})["id"],"x")
    def test_no_code(self):
        with self.assertRaises(ValueError): validate({"id":"x","steps":[{"action":"eval","code":"x"}]})
    def test_no_traversal(self):
        with self.assertRaises(ValueError): validate({"id":"x","steps":[{"action":"download","selector":"a","name":"../x.zip"}]})
    def test_bad_coordinates(self):
        with self.assertRaises(ValueError): validate({"id":"x","steps":[{"action":"click","x":-1,"y":0}]})
