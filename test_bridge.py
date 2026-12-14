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

    def test_direct_download(self):
        self.assertEqual(validate({"id":"x","steps":[{"action":"download_url","url":"https://example.com/model.glb","name":"model.glb"}]})["id"],"x")
    def test_direct_download_private(self):
        with self.assertRaises(ValueError): validate({"id":"x","steps":[{"action":"download_url","url":"https://127.0.0.1/x","name":"x.txt"}]})
    def test_direct_download_traversal(self):
        with self.assertRaises(ValueError): validate({"id":"x","steps":[{"action":"download_url","url":"https://example.com/x","name":"../x.txt"}]})

import io, pathlib, tempfile
from email.message import Message
from unittest.mock import patch, MagicMock
from bridge import direct_download

class DirectDownloadTests(unittest.TestCase):
    def simulate(self, body, mime, filename, limit):
        with tempfile.TemporaryDirectory() as d:
            target=pathlib.Path(d)/filename
            response=MagicMock()
            response.__enter__.return_value=response
            response.headers=Message()
            response.headers["Content-Type"]=mime
            response.geturl.return_value="https://example.com/file"
            response.read.side_effect=io.BytesIO(body).read
            with patch("bridge.urllib.request.build_opener") as build:
                build.return_value.open.return_value=response
                try:
                    result=direct_download("https://example.com/file",target,limit)
                except Exception:
                    self.assertFalse(target.exists())
                    raise
            self.assertEqual(target.read_bytes(),body)
            return result
    def test_download_bytes(self):
        self.assertEqual(self.simulate(b"hello","text/plain","x.txt",10)[0],5)
    def test_reject_html(self):
        with self.assertRaisesRegex(ValueError,"HTML"): self.simulate(b"<html>","text/html","x.txt",100)
    def test_limit(self):
        with self.assertRaisesRegex(ValueError,"size limit"): self.simulate(b"12345","text/plain","x.txt",4)
    def test_bad_glb(self):
        with self.assertRaisesRegex(ValueError,"GLB"): self.simulate(b"not a GLB","application/octet-stream","x.glb",100)

class V2ValidationTests(unittest.TestCase):
    def job(self,step): return {"id":"v2","steps":[step]}
    def test_role(self):
        validate(self.job({"action":"click_role","role":"button","name":"Search"}))
    def test_invalid_role(self):
        with self.assertRaises(ValueError): validate(self.job({"action":"click_role","role":"random","name":"Search"}))
    def test_optional(self):
        validate(self.job({"action":"click","selector":"#x","optional":True}))
        with self.assertRaises(ValueError): validate(self.job({"action":"click","selector":"#x","optional":"yes"}))
    def test_steps_limit(self):
        validate({"id":"v2","steps":[{"action":"snapshot"}]*40})
        with self.assertRaises(ValueError): validate({"id":"v2","steps":[{"action":"snapshot"}]*41})
    def test_wait_for(self):
        validate(self.job({"action":"wait_for","selector":"#x","ms":15000}))
        with self.assertRaises(ValueError): validate(self.job({"action":"wait_for","selector":"#x","ms":0}))
    def test_wait_limit(self):
        with self.assertRaises(ValueError): validate(self.job({"action":"wait","ms":3001}))
    def test_extract(self):
        validate(self.job({"action":"extract","selector":"table tr"}))
    def test_glb_version(self):
        with self.assertRaisesRegex(ValueError,"GLB"): DirectDownloadTests().simulate(b"glTF"+(1).to_bytes(4,"little")+(12).to_bytes(4,"little"),"application/octet-stream","x.glb",100)
