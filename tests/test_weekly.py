"""連結巡檢與每週報表的測試，只用本機伺服器，不連外。執行：python -m unittest discover -s tests"""
import os
import sys
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import linkcheck as L  # noqa: E402
import weekly as W  # noqa: E402

HITS = []


class Site(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        HITS.append(self.path)
        base = "http://127.0.0.1:%d" % self.server.server_port
        other = base.replace("127.0.0.1", "localhost")
        pages = {
            "/sitemap.xml": "<urlset><url><loc>%s/</loc></url></urlset>" % base,
            "/support.html": "<title>s</title>",
            "/": "<title>home</title><a href='/ok.html'>好</a><a href='/gone.html'>壞</a><a href='%s/x/ok'>外</a>"
                 "<a href='%s/x/gone'>外壞</a><a href='%s/x/home'>下架</a><a href='%s/x/soft'>軟</a><a href='%s/x/block'>擋</a>"
                 "<a href='%s/private/a'>禁</a><a href='%s/x/aff'>轉聯盟</a>"
                 "<a href='https://s.shopee.tw/abc' rel='sponsored'>蝦皮</a><a href='https://example.com/x' rel='sponsored'>範例</a>"
                 % ((other,) * 7),
            "/ok.html": "<title>ok</title>", "/x/ok": "<title>ok</title>", "/x/soft": "<title>404 Not Found</title>",
            "/robots.txt": "User-agent: *\nDisallow: /private/\n"}
        redirect = {"/x/home": "/", "/x/aff": "https://s.shopee.tw/zzz"}
        if self.path in redirect:
            self.send_response(302)
            self.send_header("Location", redirect[self.path])
            self.end_headers()
            return
        self.send_response(403 if self.path == "/x/block" else 200 if self.path in pages else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(pages.get(self.path, "").encode())


class LinkTests(unittest.TestCase):
    def test_affiliate_rules(self):
        for u in ("https://s.shopee.tw/a", "https://ibestfun.net/a", "https://buyforfun.biz/a"):
            self.assertTrue(L.is_affiliate(u))
        self.assertTrue(L.is_affiliate("https://unknown-shop.tw/a", True))
        self.assertTrue(L.is_affiliate("https://music.apple.com/tw/album/1?at=TOKEN", True))
        self.assertFalse(L.is_affiliate("https://music.apple.com/tw/album/1?i=2", True))
        self.assertFalse(L.is_affiliate("https://zh.wikipedia.org/wiki/A"))
        self.assertFalse(L.in_domain("notapple.com", ("apple.com",)))

    def test_affiliate_never_requested(self):
        with mock.patch.object(L._opener, "open") as o:
            self.assertEqual(L.probe("https://s.shopee.tw/a")[0], "unknown")
            o.assert_not_called()

    def test_rotation_covers_all(self):
        urls = ["u%03d" % i for i in range(130)]
        seen = set()
        for w in range(3):
            seen |= set(L.rotate(urls, 60, w))
        self.assertEqual(seen, set(urls))

    def test_run(self):
        srv = ThreadingHTTPServer(("", 0), Site)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            r = L.run("http://127.0.0.1:%d" % srv.server_port, 1, delay=0, recheck_wait=0)
        finally:
            srv.shutdown()
            srv.server_close()
        got = {L.urlsplit(p["url"]).path: p["status"] for p in r["problems"]}
        self.assertEqual(got, {"/gone.html": "broken", "/x/gone": "broken", "/x/home": "moved", "/x/soft": "moved", "/x": "broken"})
        self.assertEqual([x["url"] for x in r["affiliate"]], ["https://s.shopee.tw/abc"])
        self.assertEqual(sum(n for _, _, n in r["unknown"]), 3)
        self.assertNotIn("/private/a", HITS)


class ReportTests(unittest.TestCase):
    def test_periods(self):
        for d in (date(2026, 12, 28), date(2026, 12, 29), date(2027, 1, 3)):
            self.assertEqual(W.periods(d), ((date(2026, 12, 21), date(2026, 12, 27)), (date(2026, 12, 14), date(2026, 12, 20))))

    def test_ga_and_html(self):
        def call(b):
            if len(b["metrics"]) == 3:
                return [([], [10, 20, 200])]
            if "dimensions" not in b:
                return [([], [4])]
            return [(["/a<b>"], [120]), (["/health.html"], [60])] if "dimensionFilter" not in b else [(["/a<b>"], [4])]
        this, last = W.periods(date(2026, 12, 29))
        ga = W.ga_stats(call, this, last)
        links = {"pages": 1, "links": 1, "checked": 1, "ok": 0, "rotated": 0, "search_skipped": 0, "unknown": [],
                 "affiliate": [{"url": "https://s.shopee.tw/a", "text": "耳機", "pages": ["https://x.tw/health.html"]}],
                 "problems": [{"url": "https://e.tw/?a='><script>", "status": "broken", "why": "x", "text": "<b>", "pages": []}]}
        site = {"name": "站", "base_url": "https://x.tw"}
        _, text, html = W.build(site, this, links, ga, None, None, [])
        self.assertIn("/health.html（60 次瀏覽）", text)
        self.assertNotIn("<script>", html)
        self.assertNotIn("/a<b>", html)
        self.assertNotIn("s.shopee.tw", html)
        W.build(site, this, None, None, None, None, [])


if __name__ == "__main__":
    unittest.main()
