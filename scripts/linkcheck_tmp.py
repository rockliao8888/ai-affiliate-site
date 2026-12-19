import urllib.request, time, csv, io, collections, json, statistics
UA = {"User-Agent": "Mozilla/5.0 (site-bot)"}
def get(u, t=60):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read().decode("utf-8-sig", "replace")
B = "https://free.taiwanjobs.gov.tw/WebService_Taipei/Webservice.ashx?T=CSV&count=1000"
allrows = {}
for c in ["%02d" % i for i in range(1, 30)]:
    try:
        rows = list(csv.reader(io.StringIO(get(B + "&city=" + c))))
        hdr, rows = rows[0], rows[1:]
        names = collections.Counter(r[9][:3] for r in rows if len(r) > 9)
        print("[link] city", c, len(rows), names.most_common(2))
        for r in rows:
            if len(r) >= 19: allrows[r[16]] = r
    except Exception as ex:
        print("[link] city", c, "FAIL", ex)
print("[link] unique", len(allrows))
rs = list(allrows.values())
print("[link] SALARYCD", collections.Counter(r[12] for r in rs).most_common(8))
print("[link] WK_TYPE", collections.Counter(r[1] for r in rs).most_common(8))
print("[link] dates", min(r[18] for r in rs), max(r[18] for r in rs))
print("[link] sample", json.dumps(rs[0], ensure_ascii=False)[:800])
big = collections.Counter(); small = collections.Counter(); persons = collections.Counter(); occ = collections.Counter()
sal = collections.defaultdict(list)
for r in rs:
    try: n = int(r[6] or 1)
    except: n = 1
    big[r[3]] += 1; small[r[5]] += 1; persons[r[5]] += n; occ[r[0]] += 1
    if r[12].startswith("月") and r[13].isdigit() and int(r[13]) > 20000: sal[r[5]].append(int(r[13]))
print("[link] big", json.dumps(big.most_common(20), ensure_ascii=False))
print("[link] small", json.dumps(small.most_common(25), ensure_ascii=False))
print("[link] persons", json.dumps(persons.most_common(25), ensure_ascii=False))
print("[link] occ", json.dumps(occ.most_common(20), ensure_ascii=False))
print("[link] sal", json.dumps({k: (len(v), statistics.median(v)) for k, v in sorted(sal.items(), key=lambda x: -len(x[1]))[:15]}, ensure_ascii=False))
print("[link] nsmall", len(small))
