import urllib.request, re, base64, gzip
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
class R(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        print("[link] redirect", code, newurl[:200]); return super().redirect_request(req, fp, code, msg, hdrs, newurl)
op=urllib.request.build_opener(R)
try:
    r=op.open(urllib.request.Request("https://ibestfun.net/3aqGw",headers={"User-Agent":UA}),timeout=40); b=r.read(300000).decode("utf-8","ignore")
    print("[link] final", r.status, r.geturl()[:200], re.findall(r"<title[^>]*>(.*?)</title>",b,re.S)[:1])
except Exception as ex: print("[link] ERR",str(ex)[:150])
try:
    img=urllib.request.urlopen(urllib.request.Request("https://img.oeya.com/images/202603/1773047734749925916.jpg",headers={"User-Agent":UA}),timeout=40).read()
    print("[link] img bytes",len(img))
    s=base64.b64encode(gzip.compress(img)).decode()
    for i in range(0,len(s),3000): print("[blob]",s[i:i+3000])
except Exception as ex: print("[link] IMGERR",str(ex)[:150])
