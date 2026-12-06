import os, sys, json, base64, gzip
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F
e = F.fetch_etf()
print("[link] divs", json.dumps(json.load(open(F.ETF_DIV)), ensure_ascii=False)[:800])
b = base64.b64encode(gzip.compress(json.dumps(e, ensure_ascii=False).encode())).decode()
for i in range(0, len(b), 8000): print("[blob]" + b[i:i+8000])
