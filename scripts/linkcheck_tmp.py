import json, urllib.request, zipfile, io
UA={"User-Agent":"Mozilla/5.0 yours-news"}
b=urllib.request.urlopen(urllib.request.Request("https://media.taiwan.net.tw/XMLReleaseAll_public/v2.0/Zh_tw/Event-json.zip",headers=UA),timeout=120).read()
z=zipfile.ZipFile(io.BytesIO(b)); print("[link] files",z.namelist()[:5], len(b))
t=z.read("EventList.json").decode("utf-8-sig","ignore"); j=json.loads(t)
def first_list(o):
    if isinstance(o,list) and o and isinstance(o[0],dict): return o
    if isinstance(o,dict):
        for v in o.values():
            x=first_list(v)
            if x: return x
L=first_list(j); print("[link] n",len(L)); print("[link] sample",json.dumps(L[0],ensure_ascii=False)[:1200])
up=[x for x in L if str(x.get("EndDateTime",""))[:10]>="2026-12-05" and str(x.get("StartDateTime",""))[:10]<="2027-01-04"]
print("[link] upcoming",len(up))
for x in sorted(up,key=lambda x:x.get("StartDateTime",""))[:25]:
    print("[link]",str(x.get("StartDateTime"))[:10],str(x.get("EndDateTime"))[:10],x.get("EventName"),json.dumps(x.get("LocatedCities"),ensure_ascii=False)[:60],x.get("WebsiteURL"),json.dumps(x.get("Images"),ensure_ascii=False)[:120])
