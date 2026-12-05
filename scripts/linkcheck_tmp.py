import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F
from util import config
for k, fn in (("english", lambda: F._yt_search("英文學習|英文口說|英文聽力|學英文", days=14)),
              ("shorts_tw", lambda: F._yt_search("#shorts", days=3, duration="short")),
              ("shorts_world", lambda: F._yt_search("#shorts", days=3, region="US", lang="en", duration="short"))):
    try:
        r = fn(); print("[link]", k, len(r), [(x["name"][:40], x["views"]) for x in r[:10]])
    except Exception as ex: print("[link]", k, "ERR", ex)
for k, fn in (("english2", lambda: F._yt_search("學英文", days=14)), ("shorts_tw2", lambda: F._yt_search("shorts", days=3, duration="short")),
              ("shorts_tw3", lambda: F._yt_search("", days=3, duration="short")), ("food", lambda: F._yt_search("美食"))):
    try:
        r = fn(); print("[link]", k, len(r), [(x["name"][:40], x["views"]) for x in r[:10]])
    except Exception as ex: print("[link]", k, "ERR", ex)
