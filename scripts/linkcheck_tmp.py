import urllib.request, re
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
for u in ["https://www-yours--news-com.translate.goog/movies.html?_x_tr_sl=zh-TW&_x_tr_tl=en&_x_tr_hl=en&_x_tr_pto=wapp",
          "https://www-yours--news-com.translate.goog/?_x_tr_sl=zh-TW&_x_tr_tl=ja&_x_tr_hl=ja&_x_tr_pto=wapp"]:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=40); b=r.read().decode("utf-8","ignore")
        print("[link]",r.status,r.geturl()[:90],"len",len(b),"title",re.findall(r"<title>(.*?)</title>",b)[:1])
        print("[link] hrefs", [h for h in re.findall(r'href="(https?://[^"]+)"',b) if "apple" in h or "youtube" in h][:3])
    except Exception as ex: print("[link] ERR",u,ex)
