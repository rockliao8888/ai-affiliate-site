import urllib.request, re, ssl
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
urls="""https://www.skm.com.tw/
https://www.skm.com.tw/store_branch/2
https://www.sogo.com.tw/
https://www.feds.com.tw/
https://www.breezecenter.com/
https://www.taipei-101.com.tw/
https://www.qsquare.com.tw/event-list.php
https://www.hanshin.com.tw/
https://www.edamall.com.tw/
https://www.talee.com.tw/
https://www.chungyo.com.tw/
https://www.kssogo.com.tw/
https://www.dream-mall.com.tw/
https://www.miramar.com.tw/
https://www.dayeh-takashimaya.com.tw/
https://mitsui-shopping-park.com.tw/
https://www.tsrd.com.tw/
https://www.costco.com.tw/
https://www.pxmart.com.tw/
https://www.pxmart.com.tw/mega/campaign/latest-campaign/%202026.12%20%E7%A6%8F%E5%88%A9%E4%BB%BB%E5%8B%99
https://www.carrefour.com.tw/
https://online.carrefour.com.tw/
https://www.fe-amart.com.tw/
https://www.momoshop.com.tw/
https://shopee.tw/
https://24h.pchome.com.tw/
https://www.bigcity.com.tw/
https://www.mitsui-shopping-park.com.tw/lalaport/taichung/""".split()
ctx=ssl.create_default_context()
for u in urls:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept-Language":"zh-TW"}),timeout=30,context=ctx)
        b=r.read(300000).decode("utf-8","ignore"); t=re.findall(r"<title[^>]*>(.*?)</title>",b,re.S)
        print("[link]",r.status,u,"->",r.geturl(),"|",(t[0].strip()[:60] if t else ""))
    except Exception as ex:
        print("[link] ERR",u,str(ex)[:120])
