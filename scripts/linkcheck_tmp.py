import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F, deals as D
def show(k, v): print("[link]", k, v)
b = F.fetch_books(); show("books", (len(b.get("items",[])), len(b.get("world",[])), [x["name"][:20] for x in b.get("world",[])][:3]))
m = F.fetch_movies(); show("movies", (len(m["items"]), len(m["world"]), [(x["name"], x["url"]) for x in m["world"][:2]]))
a = F.fetch_apps_podcasts(); show("apps", {k: len(v or []) for k, v in a.items()})
y = F.fetch_youtube(); show("youtube", {k: len(v or []) for k, v in y.items()}, ) if y else show("youtube", None)
l = F.fetch_lifestyle_videos(); show("lifestyle", {k: len(v or []) for k, v in l.items()} if l else None)
if l: show("food_world", [x["name"][:30] for x in l.get("food_world", [])[:3]])
t = F.fetch_wiki_trends(); show("hot_world", [(x["q"], x["views"]) for x in (t or {}).get("hot_world", [])[:5]])
import util, json
_c = util.config
def cfg(name):
    c = _c(name)
    if name == "rankings.json":
        c = dict(c, lists=[x for x in c["lists"] if x["key"].split("_")[0] in ("hokkien", "bucket", "stock", "etf")])
    return c
util.config = cfg
util.load_json = lambda p: None
r = F.fetch_rankings()
for x in r["lists"]:
    if x["key"].split("_")[0] in ("hokkien", "bucket", "stock", "etf"):
        show(x["key"], (len(x["items"]), [i["name"] for i in x["items"]][:4]))
for u in ["https://en.koreagrandsale.co.kr/", "https://www.takashimaya.co.jp/shopping/special/fukubukuro/", "https://en.wikipedia.org/wiki/Boxing_Day", "https://www.amazon.com/", "https://www.aliexpress.com/"]:
    show("deal", (u, D.check(u)))
