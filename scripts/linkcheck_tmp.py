import urllib.request,json
for u in ("https://openapi.twse.com.tw/v1/swagger.json","https://www.tpex.org.tw/openapi/swagger.json"):
    try:
        d=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=40).read())
        for p,v in d.get("paths",{}).items():
            s=json.dumps(v,ensure_ascii=False)
            if any(k in s for k in ("除息","除權","收益分配","配息","股利","ETF")):
                g=list(v.values())[0]; print("[link]",u[8:20],p,g.get("summary","")[:60])
    except Exception as ex: print("[link] ERR",u,ex)
