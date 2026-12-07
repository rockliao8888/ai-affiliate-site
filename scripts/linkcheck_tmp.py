import urllib.request
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
class R(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        print("[link] redirect", code, newurl[:200]); return super().redirect_request(req, fp, code, msg, hdrs, newurl)
op=urllib.request.build_opener(R)
for u in ["https://www1.oeya.com.tw/3aqGk","https://img.oeya.com/images/202103/1614913962823731644.png"]:
    try:
        r=op.open(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=40); b=r.read(300000)
        print("[link]", u, r.status, r.headers.get("Content-Type"), len(b), b[:24] if b[:4]==b"\x89PNG" else "")
        if b[:4]==b"\x89PNG":
            import struct; w,h=struct.unpack(">II",b[16:24]); print("[link] size",w,h)
            open("/tmp/x.png","wb").write(b)
    except Exception as ex: print("[link] ERR",u,ex)
