import urllib.request,time
h=urllib.request.urlopen(urllib.request.Request("https://yours-news.com/?t=%d"%time.time(),headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"}),timeout=30).read().decode()
print("[link] affiliate_click",h.count("affiliate_click"),"video_click",h.count("video_click"),"ranking_click",h.count("ranking_click"))
