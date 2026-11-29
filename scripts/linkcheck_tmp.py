import re, ssl, urllib.request
URLS = """https://health99.hpa.gov.tw/
https://www.hpa.gov.tw/
https://consumer.fda.gov.tw/
https://epaper.ntuh.gov.tw/health/
https://www.ntuh.gov.tw/
https://www.vghtpe.gov.tw/nutr/
https://www.vghtpe.gov.tw/Index.action
https://www1.cgmh.org.tw/
https://www.cgmh.org.tw/
https://www.mmh.org.tw/
https://www.cgh.org.tw/
https://www.mohw.gov.tw/fp-3792-40152-1.html
https://www.tzuchi.com.tw/
https://www.vghtc.gov.tw/
https://www.vghks.gov.tw/""".split()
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
