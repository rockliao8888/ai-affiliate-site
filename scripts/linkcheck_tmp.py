import json, urllib.request
UA={"User-Agent":"Mozilla/5.0 yours-news"}
for u in ["https://media.taiwan.net.tw/XMLReleaseALL_public/activity_C_f.json",
          "https://data.gov.tw/api/v2/rest/dataset/7470"]:
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read()
        t=b.decode("utf-8-sig","ignore"); print("[link]",u,len(t))
        j=json.loads(t)
        if "XML_Head" in j:
            info=j["XML_Head"]["Infos"]["Info"]; print("[link] n",len(info)); print("[link] keys",list(info[0].keys()))
            up=[x for x in info if (x.get("End") or "")>="2026-12-05" and (x.get("Start") or "")<="2027-01-05"]
            print("[link] upcoming",len(up))
            for x in sorted(up,key=lambda x:x.get("Start",""))[:15]: print("[link]",x.get("Start"),x.get("End"),x.get("Name"),x.get("Region") or x.get("Location"),x.get("Website"),bool(x.get("Picture1")))
        else: print("[link]",t[:600])
    except Exception as ex: print("[link] ERR",u,ex)
