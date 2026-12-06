import json, urllib.request, urllib.parse
UA={"User-Agent":"yours-news-bot/1.0"}
def q(lang, titles):
    u="https://%s.wikipedia.org/w/api.php?action=query&format=json&redirects=1&titles=%s"%(lang,urllib.parse.quote("|".join(titles)))
    j=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read())
    pages=j["query"]["pages"]; red={r["from"]:r["to"] for r in j["query"].get("redirects",[])}; norm={n["from"]:n["to"] for n in j["query"].get("normalized",[])}
    for t in titles:
        tt=norm.get(t,t); tt=red.get(tt,tt)
        ok=any(p.get("title")==tt and "missing" not in p for p in pages.values())
        print("[link]",lang,ok,t,"->",tt)
q("en",["SPDR S&P 500 Trust ETF","SPDR S&P 500 ETF Trust","Vanguard S&P 500 ETF","Invesco QQQ","Vanguard Total Stock Market Index Fund","Vanguard Total Stock Market ETF","IShares Core S&P 500 ETF","ARK Innovation ETF","SPDR Gold Shares","IShares Bitcoin Trust","Vanguard Total World Stock ETF","Schwab U.S. Dividend Equity ETF","IShares MSCI EAFE ETF","Financial Select Sector SPDR Fund","Technology Select Sector SPDR Fund","Invesco QQQ Trust","IShares Russell 2000 ETF","Grayscale Bitcoin Trust","Vanguard Total Bond Market Index Fund","SPDR Dow Jones Industrial Average ETF Trust"])
q("zh",["元大台灣卓越50證券投資信託基金","元大台灣50","元大台灣高股息證券投資信託基金","元大高股息","國泰台灣ESG永續高股息ETF證券投資信託基金","國泰永續高股息","群益台灣精選高息ETF證券投資信託基金","復華台灣科技優息ETF證券投資信託基金","富邦台灣采吉50證券投資信託基金","富邦台50","元大台灣高息低波ETF證券投資信託基金","元大美國政府20年期(以上)債券證券投資信託基金","台灣50指數","元大寶來台灣卓越50證券投資信託基金","臺灣50指數","台灣高股息指數"])
