import urllib.request, struct
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
class R(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        print("[link] redirect", code, newurl[:200]); return super().redirect_request(req, fp, code, msg, hdrs, newurl)
op=urllib.request.build_opener(R)
for u in ["https://ibestfun.net/3aqGs","https://img.oeya.com/images/202103/1616576445558962468.jpg"]:
    try:
        r=op.open(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=40); b=r.read(400000)
        print("[link]", u, r.status, r.headers.get("Content-Type"), len(b))
    except Exception as ex: print("[link] ERR",u,str(ex)[:150])
