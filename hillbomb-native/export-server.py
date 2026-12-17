#!/usr/bin/env python3
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import sys,re
root=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kw):super().__init__(*args,directory=str(root),**kw)
 def do_POST(self):
  names={"/native-export.glb":"city.glb","/native-export.json":"city.json","/native-car.glb":"car.glb"}
  match=re.fullmatch(r'/native-city-(\d{4})\.glb',self.path)
  if match:names[self.path]='city-'+match.group(1)+'.glb'
  if self.path not in names:
   self.send_error(404);return
  try:n=int(self.headers.get("Content-Length","0"))
  except ValueError:n=0
  if not 0<n<800*1024*1024:
   self.send_error(413);return
  target=out/names[self.path]
  remaining=n
  with target.open("wb") as f:
   while remaining:
    b=self.rfile.read(min(remaining,1024*1024))
    if not b:break
    f.write(b);remaining-=len(b)
  if remaining:
   target.unlink(missing_ok=True);self.send_error(400);return
  self.send_response(200);self.end_headers();self.wfile.write(b"OK")
  print("NATIVE_EXPORT_SAVED",target.name,n,flush=True)
ThreadingHTTPServer(("127.0.0.1",8190),Handler).serve_forever()
