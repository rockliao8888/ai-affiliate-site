"""百貨週年慶、量販與電商檔期的自動更新（不使用付費 AI）。

每次建置時：
1. 官網日期確認：設定了 verify_url 的活動，抓官方網頁（遵守 robots.txt），
   在關鍵字附近自動解讀「活動期間」（2026/12/01～2026/12/31、12/1(一)~12/13(日)、12月1日至12月13日…），
   讀到就更新日期並標示「官網確認」；結果存在 data/latest/calendar.json，下次抓不到時沿用。
2. 每年循環：週年慶等每年都有的活動，今年檔期結束後，自動依今年日期推估明年檔期，
   在開始前 45 天先列出並標示「預估」，官方公布後再以 sales_calendar.json 或官網確認覆蓋。
3. 固定購物節：雙 11、雙 12、618 每年自動產生（蝦皮、momo、PChome）。

不收集任何讀者資料；只讀取商家公開的活動頁。
"""
import hashlib
import re
import urllib.request
from datetime import date, timedelta

import deals as deals_mod
from util import load_json, save_json, DATA_DIR

import os

CACHE = os.path.join(DATA_DIR, "latest", "calendar.json")
AHEAD_DAYS = 45

FESTIVALS = [  # (月-日, 名稱) 每年固定的電商購物節
    ("06-18", "618 年中購物節"), ("11-11", "雙 11 購物節"), ("12-12", "雙 12 購物節")]
SHOPS = [("蝦皮購物", "https://shopee.tw/"), ("momo 購物網", "https://www.momoshop.com.tw/"),
         ("PChome 24h 購物", "https://24h.pchome.com.tw/")]


def _black_friday(y):
    """美國感恩節（11 月第 4 個星期四）的隔天。"""
    d = date(y, 11, 1)
    thu = d + timedelta(days=(3 - d.weekday()) % 7 + 21)
    return thu + timedelta(days=1)


def intl_festivals(y):
    """每年固定的國外購物節：(日期, 結束日, 名稱, 商家, 連結, 說明, 地區)"""
    bf = _black_friday(y)
    return [
        (date(y, 11, 11), date(y, 11, 11), "雙 11 全球購物節", "AliExpress 速賣通", "https://www.aliexpress.com/", "阿里巴巴旗下跨境電商的雙 11 折扣（以官網公告為準）", "全球"),
        (bf, bf, "黑色星期五 Black Friday", "Amazon（美國）", "https://www.amazon.com/", "美國感恩節隔天的年度折扣日，各大電商與百貨同步特價（以各店公告為準）", "美國"),
        (bf + timedelta(days=3), bf + timedelta(days=3), "網購星期一 Cyber Monday", "Amazon（美國）", "https://www.amazon.com/", "黑色星期五後的星期一，以線上折扣為主（以各店公告為準）", "美國"),
        (date(y, 12, 26), date(y, 12, 26), "節禮日 Boxing Day 折扣", "英國・加拿大・澳洲", "https://en.wikipedia.org/wiki/Boxing_Day",
         "聖誕節隔天的傳統折扣日，各大百貨與商場開始年末特賣；連結為節日介紹（維基百科）", "英國等"),
    ]


def item_id(x):
    return x.get("id") or hashlib.md5(("%s|%s" % (x.get("store"), x.get("title"))).encode("utf-8")).hexdigest()[:10]


# ------------------------------------------------------------ 日期解讀 ----
_SEP = r"\s*(?:~|～|〜|－|-|—|–|至|到)\s*"
_WD = r"(?:\s*[（(][一二三四五六日天][)）])?"
_FULL = r"(20\d\d)\s*[/.\-年]\s*(\d{1,2})\s*[/.\-月]\s*(\d{1,2})\s*日?" + _WD
_MD = r"(\d{1,2})\s*[/月]\s*(\d{1,2})\s*日?" + _WD
PATTERNS = [
    re.compile(_FULL + _SEP + _FULL),                       # 2026/12/01 ~ 2027/01/05
    re.compile(_FULL + _SEP + _MD),                         # 2026/12/01 ~ 12/31
    re.compile(r"(?<![\d/.])" + _MD + _SEP + _MD + r"(?![\d/])"),  # 12/1(一)～12/13(日)、12月1日至12月13日
]


def _mk(y, m, d):
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None


def parse_range(text, year):
    """從一段文字找出第一個日期區間，回傳 (start, end) ISO 字串；找不到回傳 None。"""
    for i, pat in enumerate(PATTERNS):
        for m in pat.finditer(text):
            g = m.groups()
            if i == 0:
                s, e = _mk(g[0], g[1], g[2]), _mk(g[3], g[4], g[5])
            elif i == 1:
                s = _mk(g[0], g[1], g[2])
                e = _mk(g[0], g[3], g[4]) if s else None
                if s and e and e < s:
                    e = _mk(int(g[0]) + 1, g[3], g[4])
            else:
                s, e = _mk(year, g[0], g[1]), _mk(year, g[2], g[3])
                if s and e and e < s:
                    e = _mk(year + 1, g[2], g[3])
            if s and e and timedelta(0) <= e - s <= timedelta(days=120):
                return s.isoformat(), e.isoformat()
    return None


def _text(html):
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    t = re.sub(r"<[^>]+>", " ", html)
    t = re.sub(r"&nbsp;|&#160;", " ", t)
    return re.sub(r"\s+", " ", t)


def fetch_text(url):
    if deals_mod.check(url) != "ok":  # 內含 robots.txt 檢查；不允許或打不開就略過
        return None
    req = urllib.request.Request(url, headers={"User-Agent": deals_mod.UA, "Accept-Language": "zh-TW"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return _text(r.read(800000).decode(r.headers.get_content_charset() or "utf-8", "ignore"))


def verify(x, year):
    """在官網頁面關鍵字附近解讀活動期間。"""
    t = fetch_text(x["verify_url"])
    if not t:
        return None
    kws = x.get("keyword") or ["週年慶", "活動日期", "活動期間"]
    for kw in ([kws] if isinstance(kws, str) else kws):
        for m in re.finditer(re.escape(kw), t):
            r = parse_range(t[max(0, m.start() - 80): m.end() + 220], year)
            if r:
                return r
    return None


# ------------------------------------------------------------ 主流程 ----
def _shift_year(iso, n=1):
    d = date.fromisoformat(iso)
    try:
        return d.replace(year=d.year + n).isoformat()
    except ValueError:  # 2/29
        return (d.replace(day=28, year=d.year + n)).isoformat()


def build(items, today, do_network=True):
    """回傳要顯示的活動清單（含官網確認、預估與固定購物節）。"""
    cache = load_json(CACHE) or {}
    out = []
    for x in items:
        x = dict(x, id=item_id(x), curated=True)
        if do_network and x.get("verify_url") and (not x.get("end") or x["end"] >= today.isoformat()):
            try:
                r = verify(x, int((x.get("start") or today.isoformat())[:4]))
            except Exception as ex:  # noqa: BLE001
                print("[calendar] verify fail", x["title"], ex)
                r = None
            if r and x.get("start") and abs((date.fromisoformat(r[0]) - date.fromisoformat(x["start"])).days) > 30:
                print("[calendar] 官網日期與整理資料差太多，略過", x["title"], r)  # 防止讀到頁面上其他活動的日期
                r = None
            if r:
                cache[x["id"]] = {"start": r[0], "end": r[1], "checked": today.isoformat()}
                print("[calendar] 官網確認", x["title"], r)
        c = cache.get(x["id"])
        if c and c["start"][:4] == (x.get("start") or c["start"])[:4]:
            x.update(start=c["start"], end=c["end"], verified=c["checked"])
        out.append(x)

    keys = {(x.get("store"), (x.get("start") or "")[:4]) for x in out if x.get("cat") == "anniversary"}
    keys |= {(x.get("store"), x.get("start")) for x in out if x.get("cat") == "online"}
    lim = (today + timedelta(days=AHEAD_DAYS)).isoformat()
    t = today.isoformat()

    # 每年循環：今年檔期結束後，依今年日期推估明年
    for x in list(out):
        if x.get("cat") != "anniversary" or not (x.get("start") and x.get("end")) or x["end"] >= t or x.get("recur") is False:
            continue
        ns, ne = _shift_year(x["start"]), _shift_year(x["end"])
        if (x.get("store"), ns[:4]) in keys or not (ns <= lim and ne >= t):
            continue
        keys.add((x.get("store"), ns[:4]))
        out.append(dict(x, id=x["id"] + "-" + ns[:4], start=ns, end=ne, estimate=True, verified=None,
                        desc=(x.get("desc") or "") + "（預估：依前一年檔期推算，以官方公布為準）"))

    # 固定電商購物節：今年與明年
    for y in (today.year, today.year + 1):
        for md, name in FESTIVALS:
            d = "%d-%s" % (y, md)
            if not (t <= d <= lim):
                continue
            for store, url in SHOPS:
                if (store, d) in keys:
                    continue
                out.append({"id": "fest-%s-%s" % (d, item_id({"store": store, "title": name})), "cat": "online", "curated": True,
                            "store": store, "title": "%s %s" % (store.split(" ")[0], name), "start": d, "end": d, "url": url,
                            "desc": "每年固定的電商購物節，當天優惠以 %s 官方公告為準" % store})
    # 每年固定的國外購物節（黑五、網購星期一、雙 11、節禮日）
    for y in (today.year, today.year + 1):
        for s0, e0, name, store, url, desc, region in intl_festivals(y):
            if not (t <= e0.isoformat() and s0.isoformat() <= lim):
                continue
            out.append({"id": "intl-%s-%s" % (s0.isoformat(), item_id({"store": store, "title": name})), "cat": "intl", "curated": True,
                        "store": store, "title": name, "start": s0.isoformat(), "end": e0.isoformat(), "url": url, "desc": desc, "region": region})
    if do_network:
        save_json(CACHE, cache)
    return out


if __name__ == "__main__":  # 自我測試日期解讀
    Y = 2026
    for s, want in [("週年慶 2026/12/01 ~ 2026/12/31", ("2026-12-01", "2026-12-31")),
                    ("活動日期：2026-12-01 ~ 2026-12-31", ("2026-12-01", "2026-12-31")),
                    ("週年慶 11/26(四)～12/13(日) 全館", ("2026-11-26", "2026-12-13")),
                    ("週年慶 12月16日至12月31日", ("2026-12-16", "2026-12-31")),
                    ("活動期間：2026.12.20-2027.01.05", ("2026-12-20", "2027-01-05")),
                    ("跨年 12/28～1/3", ("2026-12-28", "2027-01-03")),
                    ("電話 02-2345-6789", None)]:
        got = parse_range(s, Y)
        print("OK " if got == want else "BAD", s, got)
