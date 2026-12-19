import sys, os, json, time
sys.path.insert(0, os.path.dirname(__file__))
import fetchers
t = time.time()
d = fetchers.fetch_jobs()
print("[link] secs %.0f" % (time.time() - t))
s = json.dumps(d, ensure_ascii=False)
for i in range(0, len(s), 1500):
    print("[link] J", s[i:i+1500])
