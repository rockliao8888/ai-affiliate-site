import urllib.request, csv, io, collections
UA = {"User-Agent": "Mozilla/5.0 (site-bot)"}
def rows(q):
    s = urllib.request.urlopen(urllib.request.Request("https://free.taiwanjobs.gov.tw/WebService_Taipei/Webservice.ashx?T=CSV&count=1000&" + q, headers=UA), timeout=60).read().decode("utf-8-sig", "replace")
    r = list(csv.reader(io.StringIO(s)))
    return r[1:] if r else []
for c in list(range(30, 100)) + ["A","B","C","D","E","F","G","H","I","J","K","M","N","O","P","Q","T","U","V","W","X","Z"]:
    q = "city=%s" % (("%02d" % c) if isinstance(c, int) else c)
    try:
        rr = rows(q)
        if rr: print("[link]", q, len(rr), collections.Counter(x[9][:3] for x in rr if len(x) > 9).most_common(2))
    except Exception as ex: pass
tp = {}
for z in [100,103,104,105,106,108,110,111,112,114,115,116]:
    rr = rows("zipno=%d" % z); print("[link] zip", z, len(rr))
    for x in rr:
        if len(x) > 16: tp[x[16]] = x
print("[link] taipei via zip", len(tp))
d = collections.Counter(x[18][:4] for x in tp.values()); print("[link] years", sorted(d.items()))
d1 = collections.Counter(x[18][:4] for x in rows("city=01")); print("[link] city01 years", sorted(d1.items()))
