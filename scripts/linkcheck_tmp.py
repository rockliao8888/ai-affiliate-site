import json,sys,os,base64,gzip
sys.path.insert(0,"scripts")
cfg=json.load(open("config/rankings.json"))
cfg["lists"]=[x for x in cfg["lists"] if x["key"].startswith("health_")]
want={x["key"]:len(x["items"]) for x in cfg["lists"]}
json.dump(cfg,open("config/rankings.json","w"),ensure_ascii=False)
if os.path.exists("data/latest/rankings.json"): os.remove("data/latest/rankings.json")
import fetchers
r=fetchers.fetch_rankings()
got={x["key"]:x for x in (r or {}).get("lists",[])}
for k,n in want.items():
    x=got.get(k)
    print("[link]",k,"candidates",n,"->", "MISSING" if not x else " / ".join("%s:%d"%(i["name"],i["views"]) for i in x["items"][:10]))
s=base64.b64encode(gzip.compress(json.dumps(r,ensure_ascii=False).encode())).decode()
for i in range(0,len(s),3000): print("[blob]",s[i:i+3000])
