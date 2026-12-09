import urllib.request,time
for p in ("","health.html","rankings.html"):
    h=urllib.request.urlopen(urllib.request.Request("https://yours-news.com/%s?t=%d"%(p,time.time()),headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"}),timeout=30).read().decode()
    print("[link]",p or "index","每日一句",h.count("每日一句"),"health_cards",h.count('id="health_'),"排行入口",h.count("健康生活大小事"))
