import urllib.request,json,re
for u in ("https://openapi.tdcc.com.tw/v1/swagger.json","https://openapi.tdcc.com.tw/tdcc-opendata-api-docs","https://openapi.tdcc.com.tw/v3/api-docs"):
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=40).read().decode("utf-8","ignore")
        print("[link]",u,len(b),b[:150].replace("\n"," "))
        try:
            d=json.loads(b)
            for p,v in d.get("paths",{}).items():
                s=json.dumps(v,ensure_ascii=False)
                if any(k in s for k in ("配息","收益分配","ETF","除息")): g=list(v.values())[0]; print("[link]  ",p,g.get("summary","")[:70])
        except Exception: print("[link]   urls",sorted(set(re.findall(r'["\'](/[^"\']*(?:json|api)[^"\']*)',b)))[:15])
    except Exception as ex: print("[link] ERR",u,str(ex)[:80])
