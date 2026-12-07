import urllib.request,time
h=urllib.request.urlopen(urllib.request.Request("https://yours-news.com/?t=%d"%time.time(),headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"}),timeout=30).read().decode()
print("[link] slides",h.count('<div class="slide '),"chips",h.count('百萬觀看'),"fullrank",h.count("看完整榜單"))
