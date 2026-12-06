import json, urllib.request
UA={"User-Agent":"Mozilla/5.0 yours-news"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read()
for base in ["https://openapi.twse.com.tw/v1/swagger.json","https://www.tpex.org.tw/openapi/swagger.json"]:
    try:
        sw=json.loads(get(base))
        for path,v in sw.get("paths",{}).items():
            s=json.dumps(v,ensure_ascii=False)
            if any(k in s for k in ("ETF","淨值","受益憑證","殖利率","法人","融資")):
                summ=[op.get("summary","") for op in v.values() if isinstance(op,dict)]
                print("[link]", base.split("/")[2], path, summ)
    except Exception as ex: print("[link] ERR", base, ex)
