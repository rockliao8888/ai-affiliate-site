import urllib.request
UA = {"Mozilla": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "iPhone": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"}
urls = ["https://itunes.apple.com/tw/movie/id1474599272?uo=2",
        "https://itunes.apple.com/tw/movie/id1474599272",
        "https://tv.apple.com/tw/movie/id1474599272",
        "https://tv.apple.com/tw",
        "https://itunes.apple.com/tw/movie/id1733210853"]
for u in urls:
    for n, ua in UA.items():
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua, "Accept": "text/html", "Accept-Language": "zh-TW"}), timeout=30)
            b = r.read(400000).decode("utf-8", "ignore")
            t = b[b.find("<title>"):b.find("</title>")+8] if "<title>" in b else b[:150].replace("\n", " ")
            print("[link]", n, u, "->", r.status, r.geturl(), "|", t[:160], "| plist" if "plist" in b[:300] else "", "| 沒有" if "沒有你要求" in b else "")
        except Exception as ex:
            print("[link]", n, u, "ERR", ex)
