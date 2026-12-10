import urllib.request,time,re,collections
h=urllib.request.urlopen(urllib.request.Request("https://yours-news.com/etf.html?t=%d"%time.time(),headers={"User-Agent":"Mozilla/5.0","Cache-Control":"no-cache"}),timeout=30).read().decode()
print("[link] col",h.count("配息頻率"),dict(collections.Counter(re.findall(r'background:#[0-9a-f]{6}">([^<]+)</span>',h))),"待確認",h.count("待確認<"),"除息",len(re.findall(r'\d\d/\d\d 除息',h)))
