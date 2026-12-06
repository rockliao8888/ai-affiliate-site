import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F, deals as D
def show(k, v): print("[link]", k, v)







import util, json
_c = util.config
def cfg(name):
    c = _c(name)
    if name == "rankings.json":
        c = dict(c, lists=[x for x in c["lists"] if x["key"].split("_")[0] in ("hokkien", "bucket", "stock", "etf")])
    return c
util.config = cfg
import os as _o; _f=_o.path.join(_o.path.dirname(__file__),"..","data","latest","rankings.json"); _o.path.exists(_f) and _o.remove(_f)
r = F.fetch_rankings()
for x in r["lists"]:
    if x["key"].split("_")[0] in ("hokkien", "bucket", "stock", "etf"):
        show(x["key"], (len(x["items"]), [i["name"] for i in x["items"]][:4]))
for u in ["https://en.koreagrandsale.co.kr/", "https://www.takashimaya.co.jp/shopping/special/fukubukuro/", "https://en.wikipedia.org/wiki/Boxing_Day", "https://www.amazon.com/", "https://www.aliexpress.com/"]:
    show("deal", (u, D.check(u)))
