import json, urllib.request
u = "https://openapi.twse.com.tw/v1/opendata/t187ap04_L"
req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; DailyRankBot/1.0)", "Accept": "application/json"})
with urllib.request.urlopen(req, timeout=30) as r:
    raw = r.read()
    print("[link] status", r.status, "bytes", len(raw), "ctype", r.headers.get("Content-Type"))
txt = raw.decode("utf-8-sig", "replace")
print("[link] head", txt[:300].replace("\n", " "))
try:
    j = json.loads(txt)
    print("[link] type", type(j).__name__, "len", len(j) if hasattr(j, "__len__") else "-")
    if isinstance(j, list) and j:
        print("[link] keys", list(j[0].keys()))
        print("[link] row0", json.dumps(j[0], ensure_ascii=False)[:400])
except Exception as ex:
    print("[link] json error", ex)
