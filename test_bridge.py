import unittest
from bridge import validate, allowed, public_ip
class ValidationTests(unittest.TestCase):
    def test_private_mode(self):
        from bridge import validate_private
        job={"id":"private-test","steps":[{"action":"fill","selector":"#query","text":"synthetic-test"}]}
        self.assertEqual(validate_private(job),job)
        for step in ({"action":"snapshot"},{"action":"screenshot"},{"action":"save_tabs"},{"action":"extract","selector":"body"}):
            with self.assertRaises(ValueError):
                validate_private({"id":"private-test","steps":[step]})
        with self.assertRaises(ValueError):
            validate_private(dict(job,record_video=True))
    def test_private_cli_rejects_ci(self):
        import os, argparse, contextlib, io
        from unittest.mock import patch
        from bridge import private_cli
        output=io.StringIO()
        with patch.dict(os.environ,{"GITHUB_ACTIONS":"true"}), contextlib.redirect_stdout(output):
            self.assertEqual(private_cli(argparse.Namespace()),1)
        self.assertIn("local-only",output.getvalue())
    def test_browser_modes(self):
        for mode in ("headless", "visible"):
            self.assertEqual(validate({"id":"mode","browser_mode":mode,"steps":[{"action":"snapshot"}]})["browser_mode"],mode)
        with self.assertRaises(ValueError):
            validate({"id":"mode","browser_mode":"invalid","steps":[{"action":"snapshot"}]})
    def test_allowed(self): self.assertTrue(allowed("https://example.com/"))
    def test_public_web(self): self.assertTrue(allowed("https://codeandtexteditor.netlify.app/"))
    def test_public_address(self): self.assertTrue(public_ip("1.1.1.1"))
    def test_nonpublic_addresses(self):
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "::ffff:192.168.1.1", "224.0.0.1"):
            self.assertFalse(public_ip(ip), ip)
    def test_unsafe_urls(self):
        for url in ("http://example.com", "https://localhost", "https://foo.local", "https://example.com:444", "https://user@example.com"):
            self.assertFalse(allowed(url), url)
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


class V3ValidationTests(unittest.TestCase):
    def job(self, step, origins=None):
        return {"id":"v3","steps":[step],"write_origins":origins or []}
    def test_scoped_post(self):
        step={"action":"post","url":"https://example.com/api","body":"{\"hello\":1}"}
        validate(self.job(step,["https://example.com"]))
        for dest in ([],["https://example.org"]):
            with self.assertRaises(ValueError): validate(self.job(step,dest))
    def test_bad_origin(self):
        with self.assertRaises(ValueError): validate(self.job({"action":"snapshot"},["https://example.com/path"]))
    def test_bad_json(self):
        with self.assertRaises(ValueError): validate(self.job({"action":"post","url":"https://example.com/api","body":"bad"},["https://example.com"]))
    def test_upload_scope(self):
        step={"action":"upload","selector":"input[type=file]","name":"demo.txt"}
        validate(self.job(step,["https://example.com"]))
        with self.assertRaises(ValueError): validate(self.job(step))
        with self.assertRaises(ValueError): validate(self.job(dict(step,name="../secret"),["https://example.com"]))
    def test_upload_staging(self):
        from bridge import upload_path
        self.assertEqual(upload_path("demo.txt").read_text().strip(),"BrowserBridge upload fixture")
        for name in ("../bridge.py","missing.txt"):
            with self.assertRaises(ValueError): upload_path(name)
    def test_resume_tabs(self):
        validate({"id":"tabs","steps":[{"action":"save_tabs"}],"resume_tabs":["https://example.com/"]})
        with self.assertRaises(ValueError):
            validate({"id":"tabs","steps":[{"action":"save_tabs"}],"resume_tabs":["https://127.0.0.1/"]})
    def test_public_session_no_query(self):
        from bridge import session_tabs
        from types import SimpleNamespace
        ctx=SimpleNamespace(pages=[SimpleNamespace(url="https://example.com/a?q=1#hash"),SimpleNamespace(url="about:blank")])
        self.assertEqual(session_tabs(ctx),{"resume_tabs":["https://example.com/a"]})


class MultipartTests(unittest.TestCase):
    def test_restore_file_bytes(self):
        from bridge import multipart_body, upload_path
        from types import SimpleNamespace
        req=SimpleNamespace(headers={"content-type":"multipart/form-data; boundary=TEST123"},post_data_buffer=b'--TEST123\r\nContent-Disposition: form-data; name="file"; filename="demo.txt"\r\nContent-Type: text/plain\r\n\r\n\r\n--TEST123--\r\n')
        body=multipart_body(req,{"demo.txt":upload_path("demo.txt")})
        self.assertIn(b"BrowserBridge upload fixture",body)
        self.assertTrue(body.endswith(b"\r\n--TEST123--\r\n"))
    def test_direct_multipart_origin_scope(self):
        step={"action":"upload_post","url":"https://example.com/upload","name":"demo.txt","field":"file"}
        validate({"id":"v3","steps":[step],"write_origins":["https://example.com"]})
        with self.assertRaises(ValueError): validate({"id":"v3","steps":[step]})


class UnlimitedTests(unittest.TestCase):
    def test_many_steps_and_tabs(self):
        from unittest.mock import patch
        with patch("bridge.UNLIMITED", True):
            job={"id":"unlimited","steps":[{"action":"snapshot"}]*100+[{"action":"wait","ms":60000}], "resume_tabs":["https://example.com/"]*8}
            validate(job)
    def test_private_destination_still_blocked(self):
        from unittest.mock import patch
        with patch("bridge.UNLIMITED", True):
            with self.assertRaises(ValueError):
                validate({"id":"unlimited","steps":[{"action":"open","url":"https://127.0.0.1/"}]})
