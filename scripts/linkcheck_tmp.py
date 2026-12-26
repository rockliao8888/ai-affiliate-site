import urllib.request, urllib.error, os, collections, ssl
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
urls = [u for u in open(os.path.join(os.path.dirname(__file__), "ext_urls.txt")).read().split("\n") if u]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
def chk(u):
    for m in ("HEAD", "GET"):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, method=m, headers={"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9"}), timeout=20)
            import time; time.sleep(1.5); return u, r.status, r.geturl()
        except urllib.error.HTTPError as e:
            if m == "GET": return u, e.code, ""
        except Exception as e:
            if m == "GET": return u, "ERR " + type(e).__name__ + " " + str(e)[:60], ""
skip = ("google.com/search", "www.google.com/search", "social-plugins.line.me", "facebook.com/sharer")
todo = [u for u in urls if not any(s in u for s in skip)]
print("[link] total", len(urls), "checking", len(todo))
bad = []
with ThreadPoolExecutor(1) as p:
    for u, st, fin in p.map(chk, todo):
        print("[link] ST", st, u)
        if not (isinstance(st, int) and st < 400): bad.append((u, st))
by = collections.Counter(urlparse(u).netloc for u, _ in bad)
print("[link] bad", len(bad), by.most_common(30))
for u, st in bad: print("[link] BAD", st, u)
