"""連結巡檢：檢查線上網站的站內連結與外部連結是否失效。

重要原則
- 絕不連線到聯盟追蹤連結（蝦皮、通路王等）：程式點擊會被算成無效流量，可能讓聯盟帳號被停權。
  這類連結只檢查格式；一般連結若中途轉址到聯盟網域，也會立刻停下。
- 遵守各網站的 robots.txt，同一網站每次請求間隔 1 秒，每週有數量上限，超過的分週輪流檢查。
- 被網站擋下（403、429、逾時等）只列為「無法自動確認」，不當成失效，也不會自動刪除任何連結。
"""
import re
import socket
import time
import urllib.error
import urllib.request
import urllib.robotparser
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import parse_qsl, quote, urldefrag, urljoin, urlsplit

AGENT = "YoursNewsLinkCheck"
UA = "Mozilla/5.0 (compatible; %s/1.0; +https://www.yours-news.com/about.html)" % AGENT
MAX_BYTES = 200000

# 聯盟追蹤網域：一律不連線
AFF_HOSTS = ("s.shopee.tw", "shope.ee", "affiliate.shopee.tw", "ibestfun.net", "buyforfun.biz", "oeya.com",
             "ichannels.com.tw", "affiliates.one", "amzn.to")
# 標成 sponsored、但目前只是一般商店頁的網域；其他 sponsored 連結一律當成追蹤連結，不連線
PLAIN_SPONSORED = ("apple.com", "momoshop.com.tw", "books.com.tw", "twse.com.tw")
TRACK_PARAMS = {"at", "ct", "itsct", "itscg", "tag", "memid", "cid", "oid", "ecid", "utm_source", "utm_medium", "utm_campaign"}
TRACK_PATHS = ("/universal-link", "/assp.php", "/exep/assp")
# 依關鍵字組出來的搜尋頁：同一種只抽查一條
SEARCH_PATHS = ("/search", "/results", "/maps/search", "/intent/")
SOFT_404 = re.compile(r"(?:^|\b)404(?:\b|$)|not found|找不到(?:網頁|頁面|此頁)|頁面不存在|網頁不存在", re.I)


def in_domain(host, domains):
    host = (host or "").lower()
    return any(host == d or host.endswith("." + d) for d in domains)


def is_affiliate(url, sponsored=False):
    """是否為（或可能是）聯盟追蹤連結。寧可誤判成追蹤連結，也不要誤點。"""
    p = urlsplit(url)
    if in_domain(p.hostname, AFF_HOSTS) or any(x in p.path for x in TRACK_PATHS):
        return True
    if not sponsored:
        return False
    if not in_domain(p.hostname, PLAIN_SPONSORED):
        return True
    return any(k.lower() in TRACK_PARAMS for k, _ in parse_qsl(p.query))


def is_search(url):
    p = urlsplit(url)
    return p.path.startswith(SEARCH_PATHS) or p.path.endswith("searchShop.jsp")


def ascii_url(url):
    return quote(url, safe="%/:=&?~#+!$,;'@()*[]")


class Page(HTMLParser):
    """取出 <a href> 與 id，另外記錄標題。"""

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.links, self.title, self._t, self._a = [], "", False, None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self._a = {"href": a["href"].strip(), "sponsored": "sponsored" in (a.get("rel") or ""),
                       "text": a.get("aria-label") or a.get("title") or ""}
            self.links.append(self._a)
        elif tag == "img" and self._a is not None and not self._a["text"]:
            self._a["text"] = a.get("alt") or ""
        elif tag == "title" and not self.title:
            self._t = True

    def handle_endtag(self, tag):
        if tag == "a":
            self._a = None
        elif tag == "title":
            self._t = False

    def handle_data(self, data):
        if self._t:
            self.title += data
        elif self._a is not None and len(self._a["text"]) < 60:
            self._a["text"] = (self._a["text"] + " " + data.strip()).strip()


class AffiliateRedirect(Exception):
    pass


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        newurl = ascii_url(newurl)
        if is_affiliate(newurl):
            raise AffiliateRedirect(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_Redirect)


def get(url, timeout=20):
    """回傳 (最後網址, 內容文字)。拒絕連線到聯盟追蹤連結。"""
    if is_affiliate(url):
        raise AffiliateRedirect(url)
    req = urllib.request.Request(ascii_url(url), headers={"User-Agent": UA, "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.7",
                                                          "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
    with _opener.open(req, timeout=timeout) as r:
        cs = r.headers.get_content_charset() or "utf-8"
        raw = r.read() if timeout > 20 else r.read(MAX_BYTES)
        try:
            return r.geturl(), raw.decode(cs, "replace")
        except LookupError:
            return r.geturl(), raw.decode("utf-8", "replace")


def youtube_id(url):
    p = urlsplit(url)
    if p.hostname == "youtu.be":
        return p.path.strip("/") or None
    if in_domain(p.hostname, ("youtube.com",)) and p.path == "/watch":
        return dict(parse_qsl(p.query)).get("v")
    return None


def probe(url):
    """檢查一條連結，回傳 (狀態, 說明)。狀態：ok / broken / moved / unknown。"""
    vid = youtube_id(url)
    try:
        if vid:  # 影片被刪時 YouTube 頁面仍回 200，改問官方 oEmbed（免費、免金鑰）
            get("https://www.youtube.com/oembed?format=json&url=" + quote("https://www.youtube.com/watch?v=" + vid, safe=""))
            return "ok", ""
        final, body = get(url)
    except AffiliateRedirect:
        return "unknown", "會轉到聯盟追蹤連結，為避免假點擊已停止"
    except urllib.error.HTTPError as ex:
        if ex.code in (404, 410) or (vid and ex.code == 400):
            return "broken", "影片已移除" if vid else "HTTP %d，頁面不存在" % ex.code
        return "unknown", "HTTP %d" % ex.code
    except urllib.error.URLError as ex:
        if isinstance(ex.reason, socket.gaierror) and ex.reason.errno == socket.EAI_NONAME:
            return "broken", "網域不存在"
        return "unknown", "連線失敗（%s）" % type(ex.reason).__name__
    except Exception as ex:  # noqa: BLE001
        return "unknown", "連線失敗（%s）" % type(ex).__name__
    a, b = urlsplit(url), urlsplit(final)
    if a.path.strip("/") and not b.path.strip("/") and not b.query:
        return "moved", "被導回首頁 %s，原頁可能已下架" % b.netloc
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
    if m and SOFT_404.search(m.group(1)):
        return "moved", "頁面標題顯示找不到內容"
    return "ok", ""


def load_robots(base):
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.parse(get(base + "/robots.txt")[1].splitlines())
    except urllib.error.HTTPError as ex:
        if ex.code in (401, 403, 429) or ex.code >= 500:
            return None  # 不確定是否允許：不檢查
        rp.parse([])
    except Exception:  # noqa: BLE001
        return None
    return rp


def check_host(base, urls, delay):
    rp, out = load_robots(base), {}
    for u in urls:
        time.sleep(delay)
        if rp is None:
            out[u] = ("unknown", "讀不到 robots.txt，未檢查")
        elif not rp.can_fetch(AGENT, u):
            out[u] = ("unknown", "網站不允許程式檢查")
        else:
            out[u] = probe(u)
    return out


def crawl(base):
    """讀 sitemap 的每一頁（加上沒放進 sitemap 的支持本站頁），回傳 (頁面內容, 讀不到的頁面)。"""
    base = base.rstrip("/")
    _, xml = get(base + "/sitemap.xml", timeout=30)
    urls = [u.replace("&amp;", "&") for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml)]
    urls = list(dict.fromkeys(urls + [base + "/support.html"]))
    pages, bad = {}, []
    for u in urls:
        for attempt in (1, 2):
            try:
                pages[u] = Page(get(u, timeout=30)[1])
                break
            except Exception as ex:  # noqa: BLE001
                if attempt == 2:
                    bad.append((u, "HTTP %d" % ex.code if isinstance(ex, urllib.error.HTTPError) else type(ex).__name__))
                else:
                    time.sleep(3)
    return pages, bad


def collect(base, pages):
    """回傳 {網址: {"pages", "text", "sponsored"}}，分成站內與站外。"""
    host = urlsplit(base).hostname
    inner, outer = {}, {}
    for page, doc in pages.items():
        for a in doc.links:
            u = urldefrag(urljoin(page, a["href"]))[0]
            if not u.startswith(("http://", "https://")) or "${" in u:
                continue
            box = inner if urlsplit(u).hostname == host else outer
            x = box.setdefault(u, {"pages": [], "text": a["text"][:60], "sponsored": False})
            x["sponsored"] = x["sponsored"] or a["sponsored"]
            if page not in x["pages"]:
                x["pages"].append(page)
    return inner, outer


def rotate(urls, cap, week):
    """每週取不同的一段，幾週後全部輪過一次。"""
    urls = sorted(urls)
    if len(urls) <= cap:
        return urls
    k = week * cap % len(urls)
    return (urls + urls)[k:k + cap]


def run(base, week, cap=60, delay=1.0, workers=12, recheck_wait=60):
    pages, bad_pages = crawl(base)
    if not pages:
        raise RuntimeError("網站所有頁面都讀不到")
    inner, outer = collect(base, pages)
    problems = [{"url": u, "status": "broken", "why": "網站頁面讀不到（%s）" % why, "text": "", "pages": []} for u, why in bad_pages]
    aff = {u: x for u, x in outer.items() if is_affiliate(u, x["sponsored"])}
    for u, x in list(aff.items()) + list(outer.items()):
        if in_domain(urlsplit(u).hostname, ("example.com",)):
            problems.append(dict(x, url=u, status="broken", why="還是範例網址，沒有換成真實連結"))
            aff.pop(u, None)
    problems = list({p["url"]: p for p in problems}.values())
    for u, x in aff.items():
        p = urlsplit(u)
        if p.scheme != "https" or not p.path.strip("/"):
            problems.append(dict(x, url=u, status="broken", why="聯盟連結格式不完整"))

    groups, searches = defaultdict(list), {}
    for u in inner:
        if u not in pages and u not in dict(bad_pages):
            groups[u.split("/", 3)[0] + "//" + urlsplit(u).netloc].append(u)
    plain = [u for u in outer if u not in aff and not in_domain(urlsplit(u).hostname, ("example.com",))]
    for u in sorted(plain):
        p = urlsplit(u)
        if is_search(u):
            if (p.netloc, p.path.split("/")[1]) in searches:
                continue
            searches[(p.netloc, p.path.split("/")[1])] = u
        groups["%s://%s" % (p.scheme, p.netloc)].append(u)
    todo = {b: rotate(us, cap, week) for b, us in groups.items()}
    results = {}
    with ThreadPoolExecutor(workers) as ex:
        for r in ex.map(lambda kv: check_host(kv[0], kv[1], delay), todo.items()):
            results.update(r)
    # 有問題的隔一會兒再查一次，兩次都有問題才列出，減少誤報
    suspects = [u for u, (s, _) in results.items() if s in ("broken", "moved")]
    if suspects:
        time.sleep(recheck_wait)
        for u in suspects:
            time.sleep(delay)
            results[u] = probe(u)
    info = dict(outer, **inner)
    for u, (s, why) in results.items():
        if s in ("broken", "moved"):
            problems.append(dict(info[u], url=u, status=s, why=why))
    unknown = defaultdict(list)
    for u, (s, why) in results.items():
        if s == "unknown":
            unknown[(urlsplit(u).netloc, why)].append(u)
    n_search = sum(1 for u in plain if is_search(u))
    return {"pages": len(pages), "links": len(inner) + len(outer), "checked": len(results),
            "ok": sum(1 for s, _ in results.values() if s == "ok"),
            "rotated": sum(len(g) for g in groups.values()) - sum(len(g) for g in todo.values()),
            "search_skipped": n_search - len(searches),
            "affiliate": sorted(({"url": u, "text": x["text"], "pages": x["pages"]} for u, x in aff.items()), key=lambda x: x["url"]),
            "problems": sorted(problems, key=lambda x: (x["status"] != "broken", x["url"])),
            "unknown": sorted(((h, why, len(us)) for (h, why), us in unknown.items()), key=lambda x: -x[2])}
