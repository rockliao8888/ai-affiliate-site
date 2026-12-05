import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F, deals as D
r = F.fetch_events()
for x in r["items"]:
    st = D.check(x["url"]) if x.get("official") else "search"
    print("[link]", x["rank"], x["start"], x["end"], x["name"][:30], x["place"], "intl" if x["intl"] else "tw", st, x["url"][:80])
