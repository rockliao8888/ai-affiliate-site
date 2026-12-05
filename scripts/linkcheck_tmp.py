import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F
for k, fn in (("shorts_tw", lambda: F._yt_shorts("TW")), ("shorts_world", lambda: F._yt_shorts("US")), ("english", lambda: F._yt_search("學英文", days=14))):
    r = fn(); print("[link]", k, len(r), [(x["name"][:36], x["views"]) for x in r[:10]])
