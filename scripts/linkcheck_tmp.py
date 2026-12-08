import urllib.request,re,collections
U="""https://gilded-kulfi-8520d9.netlify.app
https://superlative-faun-a1ffbd.netlify.app
https://serene-dieffenbachia-9d4fb8.netlify.app
https://lifestyle1208promotion.netlify.app
https://lifestyle1212promotion.netlify.app/?v=5
https://shopeefashion2612prehype.netlify.app
https://shopeefashion2612spike.netlify.app
https://cozy-rugelach-d9f3e7.netlify.app/
https://vermillion-manatee-58a124.netlify.app/""".split()
for u in U:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30);h=r.read().decode("utf-8","ignore")
    except Exception as ex: print("[link] ERR",u,str(ex)[:80]);continue
    t=re.findall(r"<title[^>]*>(.*?)</title>",h,re.S)
    links=re.findall(r'href=["\\']([^"\\']+)',h)
    hosts=collections.Counter(re.sub(r"^https?://([^/]+).*",r"\1",l) for l in links if l.startswith("http"))
    txt=re.sub(r"<script.*?</script>|<style.*?</style>","",h,flags=re.S);txt=re.sub(r"<[^>]+>"," ",txt);txt=re.sub(r"\s+"," ",txt)
    scripts=re.findall(r'<script[^>]*src=["\\']([^"\\']+)',h)
    print("[link]",r.status,u,"| title",t[:1],"| len",len(h))
    print("[link]   hosts",dict(hosts.most_common(6)),"| scripts",scripts[:5])
    print("[link]   shopee sample",[l for l in links if "shopee" in l or "shp.ee" in l][:3])
    print("[link]   text",txt[:400])
