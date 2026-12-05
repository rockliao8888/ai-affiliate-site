import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F
from util import config
d = F.fetch_drama()
print("[link] drama TW", len(d["items"]), "global", d.get("global_week"), [(x["name"], x["lang"], x["views"]) for x in d.get("global_items", [])][:10])
for k, fn in (("english", lambda: F._yt_search("英文學習|英文口說|英文聽力|學英文", days=14)),
              ("shorts_tw", lambda: F._yt_search("#shorts", days=3, duration="short")),
              ("shorts_world", lambda: F._yt_search("#shorts", days=3, region="US", lang="en", duration="short"))):
    try:
        r = fn(); print("[link]", k, len(r), [(x["name"][:40], x["views"]) for x in r[:10]])
    except Exception as ex: print("[link]", k, "ERR", ex)
cfg = config("rankings.json")
cfg["lists"] = [l for l in cfg["lists"] if l["key"].startswith(("shopping", "dating"))]
import util
util.config = lambda name: cfg if name == "rankings.json" else {}
F_old = F.fetch_rankings
import types
src = F.fetch_rankings.__globals__
r = F.fetch_rankings()
for l in (r or {}).get("lists", []):
    print("[link]", l["key"], len(l["items"]), [(x["name"], x["views"]) for x in l["items"]])
