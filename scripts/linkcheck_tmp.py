import urllib.request,re,time
h=urllib.request.urlopen(urllib.request.Request("https://yours-news.com/?t=%d"%time.time(),headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"}),timeout=30).read().decode()
print("[link] maxres",h.count("maxresdefault"),"fgimg",h.count("fgimg"),"aspect",("aspect-ratio:16/9" in h))
