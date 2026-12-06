import json, urllib.request
UA={"User-Agent":"Mozilla/5.0 yours-news"}
def get(u,t=90): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t).read()
sw=json.loads(get("https://openapi.twse.com.tw/v1/swagger.json"))
for path,v in sw["paths"].items():
    s=json.dumps(v,ensure_ascii=False)
    if any(k in s for k in ("除權","除息","股利","收益分配","TWT4")): print("[link] twse",path,[op.get("summary") for op in v.values() if isinstance(op,dict)])
sw=json.loads(get("https://www.tpex.org.tw/openapi/swagger.json"))
for path,v in sw["paths"].items():
    s=json.dumps(v,ensure_ascii=False)
    if any(k in s for k in ("除權","除息","收盤行情","daily_close","ETF","指數股票")): print("[link] tpex",path,[op.get("summary") for op in v.values() if isinstance(op,dict)])
try:
    q=json.loads(get("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"))
    print("[link] tpex close n",len(q),list(q[0].keys()),[x for x in q if x.get("SecuritiesCompanyCode") in ("00679B","00937B")][:2])
except Exception as ex: print("[link] tpex close ERR",ex)
for p in ("/exchangeReport/TWT48U_ALL","/exchangeReport/TWT49U"):
    try:
        r=json.loads(get("https://openapi.twse.com.tw/v1"+p)); print("[link]",p,len(r),r[:2], [x for x in r if str(x.get("Code") or x.get("股票代號") or "").startswith("00")][:3])
    except Exception as ex: print("[link]",p,"ERR",ex)
