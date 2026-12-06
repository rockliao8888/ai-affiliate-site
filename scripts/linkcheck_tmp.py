import os, sys, json, base64, gzip, datetime
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F, deals as D, calendar_auto as C
from util import config
out = {}
import signal
def _to(*a): raise TimeoutError("timeout")
signal.signal(signal.SIGALRM, _to)
for k in ("books", "movies", "apps", "youtube", "trends", "lifestyle"):
    signal.alarm(120)
    try:
        out[k] = F.ALL[k]()
        v = out[k]
        print("[link]", k, {kk: (len(vv) if isinstance(vv, (list, dict)) else "") for kk, vv in (v or {}).items()})
    except Exception as ex:
        print("[link]", k, "ERR", ex)
    signal.alarm(0)
for x in C.build(config("sales_calendar.json").get("items", []), datetime.date(2026, 12, 6), do_network=False):
    if x.get("cat") == "intl":
        print("[link] intl", x["start"], x["end"], x["title"], D.check(x["url"]), x["url"])
blob = base64.b64encode(gzip.compress(json.dumps(out, ensure_ascii=False).encode())).decode()
for i in range(0, len(blob), 8000):
    print("[blob]" + blob[i:i+8000])
