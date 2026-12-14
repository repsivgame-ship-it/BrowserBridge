import json, pathlib, zipfile
p=pathlib.Path("result")
r=json.loads((p/"result.json").read_text())
assert r["ok"] and r["warnings"]==1 and len(r["steps"])==20, r
assert r["steps"][5]["data"][0]["checked"] is True
assert r["steps"][8]["data"][0]["value"]=="high"
assert any("Cube" in x["text"] for x in r["steps"][11]["data"])
assert (p/"full-15.png").stat().st_size>100 and (p/"element-14.png").stat().st_size>100
assert len(r["downloads"])==2 and (p/"files"/"demo.txt").read_text()=="BrowserBridge demo asset"
with zipfile.ZipFile(p/"assets.zip") as z:
    assert z.testzip() is None
    assert set(z.namelist())=={"demo.txt","README.txt","manifest.json"}
print("V2_SELFTEST_OK: 20 steps, optional failure handled, extraction and downloads verified")
