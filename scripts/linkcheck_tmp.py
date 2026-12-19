import urllib.request, time, re, collections, json
UA = {"User-Agent": "Mozilla/5.0 (site-bot)"}
def get(u, t=40):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)
    return r.read().decode("utf-8", "replace")
for u in ["https://free.taiwanjobs.gov.tw/WebService_Taipei/Webservice.ashx?city=01&count=3",
          "https://free.taiwanjobs.gov.tw/WebService_Taipei/Webservice.ashx?count=1000&T=CSV",
          "https://free.taiwanjobs.gov.tw/WebService_Taipei/Webservice.ashx?jobno=05&count=1000"]:
    t = time.time()
    try:
        s = get(u)
        print("[link] OK %s len=%d %.1fs" % (u, len(s), time.time() - t))
        print("[link] HEAD", s[:1500].replace("\n", " "))
        n = len(re.findall(r"<Data>", s)) or s.count("\n")
        print("[link] records", n)
        occ = collections.Counter(re.findall(r"<OCCU_DESC>(.*?)</OCCU_DESC>", s))
        print("[link] occ", json.dumps(occ.most_common(15), ensure_ascii=False))
        print("[link] trandates", sorted(set(re.findall(r"<TRANDATE>(.*?)</TRANDATE>", s)))[:3], sorted(set(re.findall(r"<TRANDATE>(.*?)</TRANDATE>", s)))[-3:])
    except Exception as ex:
        print("[link] FAIL %s %s" % (u, ex))
for u in ["https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/zh.wikipedia/all-access/user/%E8%BB%9F%E9%AB%94%E5%B7%A5%E7%A8%8B%E5%B8%AB/daily/20261101/20261130"]:
    try: print("[link] wiki", get(u)[:200])
    except Exception as ex: print("[link] wiki FAIL", ex)
