import json, urllib.request
UA={"User-Agent":"Mozilla/5.0 yours-news"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=90).read()
m=json.loads(get("https://data.gov.tw/api/v2/rest/dataset/7778"))
res=m["result"].get("distribution") or []
for r in res: print("[link] res", r.get("resourceFormat"), r.get("resourceDownloadUrl"))
for r in res:
    if "JSON" in str(r.get("resourceFormat","")).upper():
        b=get(r["resourceDownloadUrl"]); t=b.decode("utf-8-sig","ignore"); print("[link] len",len(t)); j=json.loads(t)
        def first_list(o):
            if isinstance(o,list): return o
            if isinstance(o,dict):
                for v in o.values():
                    x=first_list(v)
                    if x: return x
        L=first_list(j); print("[link] n",len(L)); print("[link] sample",json.dumps(L[0],ensure_ascii=False)[:900])
        up=[x for x in L if str(x.get("EndDateTime",""))[:10]>="2026-12-05" and str(x.get("StartDateTime",""))[:10]<="2027-01-04"]
        print("[link] upcoming",len(up))
        for x in sorted(up,key=lambda x:x.get("StartDateTime",""))[:20]:
            print("[link]",str(x.get("StartDateTime"))[:10],str(x.get("EndDateTime"))[:10],x.get("EventName"),x.get("LocatedCities"),x.get("WebsiteURL"),bool(x.get("Images")))
        break
