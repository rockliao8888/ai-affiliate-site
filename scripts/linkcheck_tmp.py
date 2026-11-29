import re, ssl, urllib.request
URLS = """https://mis.twse.com.tw/stock/various-areas/etf-price/indicator-disclosure-etf?lang=zhHant
https://tw.stock.yahoo.com/quote/2330.TW/broker-trading
""".split()
for u in URLS:
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; DailyRankBot/1.0; +https://www.yours-news.com/about.html)"})
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read(200000)
            final, code = r.geturl(), r.status
        enc = "utf-8"
        m = re.search(rb'charset=["\']?([\w-]+)', body[:3000], re.I)
        if m: enc = m.group(1).decode()
        t = re.search(rb"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        title = t.group(1).decode(enc, "replace").strip()[:80] if t else "-"
        print("[link] %s | %s | %s | %s" % (code, u, final, " ".join(title.split())))
    except Exception as ex:
        print("[link] ERR | %s | %s" % (u, str(ex)[:120]))
