import os, sys, time, signal
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F
def _to(*a): raise TimeoutError("timeout")
signal.signal(signal.SIGALRM, _to)
t=time.time(); signal.alarm(900)
try:
    r=F.fetch_rankings()
    print("[link] rankings", round(time.time()-t), "s", [(l["key"], len(l["items"])) for l in (r or {}).get("lists", [])])
except Exception as ex:
    print("[link] rankings ERR", round(time.time()-t), ex)
