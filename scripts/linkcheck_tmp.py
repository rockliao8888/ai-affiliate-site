import json, urllib.request, csv, io
UA={"User-Agent":"Mozilla/5.0 yours-news"}
def get(u,t=90): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t).read()
m=json.loads(get("https://data.gov.tw/api/v2/rest/dataset/11109"))
for r in m["result"].get("distribution",[]): print("[link] res",r.get("resourceFormat"),r.get("resourceDownloadUrl"))
url=[r["resourceDownloadUrl"] for r in m["result"]["distribution"] if "CSV" in str(r.get("resourceFormat","")).upper()][0]
raw=get(url,180)
for enc in ("utf-8-sig","cp950","big5"):
    try: txt=raw.decode(enc); break
    except: pass
rows=list(csv.DictReader(io.StringIO(txt)))
print("[link] nav rows",len(rows),list(rows[0].keys()))
etf=[r for r in rows if any(str(v).strip() in ("0050","0056","00878","00919","00679B") for v in r.values())]
for r in etf[:8]: print("[link] etf",json.dumps(r,ensure_ascii=False)[:300])
print("[link] dates",sorted({r.get(list(rows[0].keys())[0]) for r in rows})[-3:])
b=json.loads(get("https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL"))
print("[link] bwibbu n",len(b),[x for x in b if x.get("Code") in ("0050","0056","00878")][:3])
s=json.loads(get("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"))
print("[link] stockday n",len(s),[x for x in s if x.get("Code") in ("0050","00878")][:2])
e=json.loads(get("https://openapi.twse.com.tw/v1/ETFReport/ETFRank"))
print("[link] etfrank n",len(e),e[:3])
