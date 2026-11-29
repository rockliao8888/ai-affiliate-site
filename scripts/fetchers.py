"""各類公開資料抓取。每個 fetcher 失敗時回傳 None，由 build.py 改用上次快照。"""
import csv
import io
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode

from util import http_get, http_json, to_float

APPLE = "https://rss.applemarketingtools.com/api/v2/{cc}/{kind}/{chart}/{n}/{typ}.json"


# ---------------------------------------------------------------- 理財 ----
def fetch_etf_premium():
    """證交所 ETF 即時預估折溢價（每 15 秒更新，收盤後為最終值）。"""
    raw = http_json("https://mis.twse.com.tw/stock/data/all_etf.txt")
    rows = []
    for grp in raw.get("a1", []):
        for m in grp.get("msgArray", []) or []:
            prem, price, nav = to_float(m.get("g")), to_float(m.get("e")), to_float(m.get("f"))
            if prem is None or not price or not nav:
                continue
            rows.append({
                "code": m.get("a"), "name": m.get("b"), "price": price, "nav": nav,
                "premium": prem, "prev_nav": to_float(m.get("h")),
                "units": to_float(m.get("c")), "units_chg": to_float(m.get("d")),
                "time": "%s %s" % (m.get("i", ""), m.get("j", "")),
            })
    if not rows:
        return None
    rows.sort(key=lambda r: r["premium"], reverse=True)
    return {
        "updated": rows[0]["time"],
        "count": len(rows),
        "top_premium": rows[:20],
        "top_discount": sorted(rows, key=lambda r: r["premium"])[:20],
        "inflow": sorted([r for r in rows if r["units_chg"]], key=lambda r: -(r["units_chg"] or 0))[:10],
    }


def fetch_stock_screen():
    """量化篩選：高殖利率 + 合理本益比 + 低股價淨值比 + 足夠成交值。"""
    val = http_json("https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL")
    day = {d["Code"]: d for d in http_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL")}
    picks = []
    for v in val:
        code = v.get("Code", "")
        if not (len(code) == 4 and code.isdigit()):
            continue  # 排除 ETF / 權證
        pe, dy, pb = to_float(v.get("PEratio")), to_float(v.get("DividendYield")), to_float(v.get("PBratio"))
        d = day.get(code)
        if not d or pe is None or dy is None or pb is None:
            continue
        close, chg = to_float(d.get("ClosingPrice")), to_float(d.get("Change"), 0)
        tv = to_float(d.get("TradeValue"), 0)
                # 本益比 <5 或殖利率 >12% 多半是一次性業外收益或股價崩跌，排除以免誤導
        if not close or tv < 5e7 or not (5 <= pe <= 18) or not (4 <= dy <= 12) or pb > 2:
            continue
        # 分數：殖利率越高、本益比與淨值比越低越好；成交值給少量加分
        score = dy * 2.0 + (18 - pe) * 0.6 + (2 - pb) * 3 + min(tv / 1e9, 3)
        picks.append({
            "code": code, "name": v.get("Name"), "close": close,
            "chg_pct": round(chg / (close - chg) * 100, 2) if close != chg else 0,
            "pe": pe, "yield": dy, "pb": pb, "value_m": round(tv / 1e6), "score": round(score, 1),
        })
    picks.sort(key=lambda r: -r["score"])
    if not picks:
        return None
    date = val[0].get("Date", "")
    return {"date": roc_to_iso(date), "picks": picks[:20], "universe": len(val)}


def fetch_fx():
    j = http_json("https://open.er-api.com/v6/latest/TWD")
    r = j.get("rates", {})
    out = []
    for cur, name in [("USD", "美元"), ("JPY", "日圓"), ("EUR", "歐元"), ("CNY", "人民幣"),
                      ("HKD", "港幣"), ("KRW", "韓元"), ("GBP", "英鎊"), ("AUD", "澳幣")]:
        if r.get(cur):
            out.append({"cur": cur, "name": name, "twd_per": round(1 / r[cur], 4 if cur in ("JPY", "KRW") else 3)})
    return {"updated": j.get("time_last_update_utc"), "rates": out} if out else None


def roc_to_iso(s):
    s = str(s)
    if len(s) == 7 and s.isdigit():
        return "%d-%s-%s" % (int(s[:3]) + 1911, s[3:5], s[5:])
    return s


# ---------------------------------------------------------- 生活排行 ----
def _apple(cc, kind, chart, typ, n=25):
    j = http_json(APPLE.format(cc=cc, kind=kind, chart=chart, n=n, typ=typ))
    seen, res = set(), []
    for x in j.get("feed", {}).get("results", []):  # 去除同名重複（不同版本）
        if x.get("name") not in seen:
            seen.add(x.get("name"))
            res.append(x)
    return [{
        "rank": i + 1, "name": x.get("name"), "artist": x.get("artistName"),
        "img": (x.get("artworkUrl100") or "").replace("100x100", "200x200"),
        "url": x.get("url"), "genre": (x.get("genres") or [{}])[0].get("name", ""),
    } for i, x in enumerate(res)]


def fetch_music():
    zh = _apple("tw", "music", "most-played", "songs")
    en = _apple("us", "music", "most-played", "songs")
    return {"zh": zh, "en": en} if (zh or en) else None


def fetch_books():
    for cc, chart in [("tw", "top-paid"), ("tw", "top-free"), ("us", "top-paid")]:
        try:
            items = _apple(cc, "books", chart, "books")
        except RuntimeError:
            continue
        if items:
            return {"source": "Apple Books %s %s" % (cc.upper(), chart), "items": items}
    return None


def fetch_movies():
    j = http_json("https://itunes.apple.com/tw/rss/topmovies/limit=25/json")
    out = []
    for i, e in enumerate(j.get("feed", {}).get("entry", [])):
        imgs = e.get("im:image", [])
        out.append({
            "rank": i + 1, "name": e.get("im:name", {}).get("label"),
            "genre": e.get("category", {}).get("attributes", {}).get("label", ""),
            "img": imgs[-1]["label"] if imgs else "",
            "url": e.get("id", {}).get("label"),
            "summary": (e.get("summary", {}).get("label") or "")[:120],
        })
    return {"items": out} if out else None


def fetch_apps_podcasts():
    apps = _apple("tw", "apps", "top-free", "apps")
    pods = _apple("tw", "podcasts", "top", "podcasts")
    return {"apps": apps, "podcasts": pods} if (apps or pods) else None


# ---------------------------------------------------------- 10 大熱門 ----
def _yt(category=None, n=10):
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return []
    q = {"part": "snippet,statistics", "chart": "mostPopular", "regionCode": "TW", "hl": "zh-TW",
         "maxResults": n, "key": key}
    if category:
        q["videoCategoryId"] = category
    j = http_json("https://www.googleapis.com/youtube/v3/videos?" + urlencode(q))
    out = []
    for i, v in enumerate(j.get("items", [])):
        sn, st = v.get("snippet", {}), v.get("statistics", {})
        th = sn.get("thumbnails", {})
        out.append({"rank": i + 1, "name": (sn.get("localized") or {}).get("title") or sn.get("title"),
                    "artist": sn.get("channelTitle", ""), "views": int(st.get("viewCount") or 0),
                    "img": (th.get("medium") or th.get("default") or {}).get("url", ""),
                    "url": "https://www.youtube.com/watch?v=" + v.get("id", "")})
    return out


def fetch_youtube():
    """YouTube 台灣發燒影片與熱門音樂影片（需要 YOUTUBE_API_KEY，免費額度即可）。"""
    videos = _yt()
    try:
        music = _yt("10")
    except RuntimeError:  # 少數地區不支援依類別取熱門，影片榜仍可用
        music = []
    return {"videos": videos, "music": music} if (videos or music) else None


def fetch_drama():
    """Netflix 官方每週 Top 10：台灣影集榜（免金鑰）。"""
    tsv = http_get("https://www.netflix.com/tudum/top10/data/all-weeks-countries.tsv", timeout=90)
    rows = [r for r in csv.DictReader(io.StringIO(tsv), delimiter="\t")
            if r.get("country_iso2") == "TW" and r.get("category") == "TV"]
    if not rows:
        return None
    week = max(r["week"] for r in rows)
    cur = sorted((r for r in rows if r["week"] == week), key=lambda r: int(r.get("weekly_rank") or 99))
    out = []
    for r in cur[:10]:
        title = r.get("show_title") or ""
        season = r.get("season_title") or ""
        if season in ("N/A", title):
            season = ""
        out.append({"rank": int(r["weekly_rank"]), "name": title, "season": season,
                    "weeks": int(r.get("cumulative_weeks_in_top_10") or 1), "img": "",
                    "url": "https://www.netflix.com/search?q=" + quote(title)})
    return {"week": week, "items": out}


# ------------------------------------------------- 美食・運動・旅遊排行 ----
def _find_csv_urls(obj):
    out = []
    if isinstance(obj, dict):
        url = obj.get("resourceDownloadUrl")
        fmt = str(obj.get("resourceFormat") or obj.get("format") or "")
        if url and ("csv" in fmt.lower() or str(url).lower().split("?")[0].endswith(".csv")):
            out.append((str(obj.get("resourceDescription") or ""), url))
        for v in obj.values():
            out += _find_csv_urls(v)
    elif isinstance(obj, list):
        for v in obj:
            out += _find_csv_urls(v)
    return out


def _num(v):
    try:
        return int(float(str(v).replace(",", "").strip() or 0))
    except ValueError:
        return 0


def parse_spots_csv(raw):
    """交通部觀光署「歷年國內主要觀光遊憩據點遊客人數月別統計」：取最新年度，依全年遊客人次排序。"""
    for enc in ("utf-8-sig", "cp950", "big5"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        return None
    cols = list(rows[0].keys())
    pick = lambda *keys: next((c for c in cols if any(k in c for k in keys)), None)  # noqa: E731
    c_year, c_name, c_sub = pick("年別", "年"), pick("遊憩區", "據點"), pick("細分")
    c_city, c_type, c_total = pick("縣市"), pick("類型"), pick("合計", "總計")
    if not (c_year and c_name and c_total):
        return None
    year = max(_num(r[c_year]) for r in rows if _num(r[c_year]))
    groups = {}
    for r in rows:
        if _num(r[c_year]) != year or not (r.get(c_name) or "").strip():
            continue
        name = r[c_name].strip()
        g = groups.setdefault(name, {"whole": None, "parts": 0, "city": (r.get(c_city) or "").strip() if c_city else "",
                                     "type": (r.get(c_type) or "").strip() if c_type else ""})
        sub = (r.get(c_sub) or "").strip() if c_sub else ""
        if sub in ("", "-", "－", name):
            g["whole"] = max(g["whole"] or 0, _num(r[c_total]))
        else:
            g["parts"] += _num(r[c_total])
    items = [{"name": n, "city": g["city"], "type": g["type"], "visitors": g["whole"] if g["whole"] is not None else g["parts"]}
             for n, g in groups.items()]
    items = sorted([x for x in items if x["visitors"] > 0], key=lambda x: -x["visitors"])[:10]
    for i, x in enumerate(items):
        x["rank"] = i + 1
        x["url"] = "https://www.google.com/maps/search/?api=1&query=" + quote("%s %s" % (x["city"], x["name"]))
    return {"year": year + 1911 if year < 1911 else year, "items": items} if items else None


def fetch_travel_spots():
    """觀光署開放資料（政府資料開放授權條款第 1 版，可商用，需標示出處），免金鑰。"""
    meta = http_json("https://data.gov.tw/api/v2/rest/dataset/8116")
    urls = _find_csv_urls(meta)
    if not urls:
        raise RuntimeError("dataset 8116 has no CSV resource")
    best = None
    for _desc, url in urls[:6]:
        url = quote(url.strip(), safe=":/?&=%#+,;@~")  # 下載網址可能含中文檔名，需轉成 %XX
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; DailyRankBot/1.0)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            for enc in ("utf-8-sig", "cp950"):
                try:
                    txt = raw.decode(enc); break
                except UnicodeDecodeError:
                    txt = None
            print("[debug] url:", url, "bytes:", len(raw), "enc:", enc)
            ls = (txt or "").splitlines()
            ys = [l for l in ls if l.startswith(("2024", "2025", "113", "114"))]
            print("[debug] total lines", len(ls), "recent", len(ys))
            for line in ys[:8] + ys[-4:]:
                print("[debug] %s" % line[:300].replace("\n", "\\n"))
            import collections
            print("[debug] years:", sorted(collections.Counter(l.split(",")[0] for l in ls[1:]).items())[-5:])
            got = parse_spots_csv(raw)
        if got and (not best or got["year"] > best["year"]):
            best = got
    return best


def _yt_search(q, days=7, n=10):
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return []
    after = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    j = http_json("https://www.googleapis.com/youtube/v3/search?" + urlencode({
        "part": "id", "type": "video", "q": q, "regionCode": "TW", "relevanceLanguage": "zh-Hant",
        "order": "viewCount", "publishedAfter": after, "maxResults": n, "safeSearch": "strict", "key": key}))
    ids = [x["id"]["videoId"] for x in j.get("items", []) if x.get("id", {}).get("videoId")]
    if not ids:
        return []
    v = http_json("https://www.googleapis.com/youtube/v3/videos?" + urlencode(
        {"part": "snippet,statistics", "id": ",".join(ids), "hl": "zh-TW", "key": key}))
    out = []
    for x in sorted(v.get("items", []), key=lambda x: -int(x.get("statistics", {}).get("viewCount") or 0)):
        sn, th = x.get("snippet", {}), x.get("snippet", {}).get("thumbnails", {})
        out.append({"rank": len(out) + 1, "name": (sn.get("localized") or {}).get("title") or sn.get("title"),
                    "artist": sn.get("channelTitle", ""), "views": int(x.get("statistics", {}).get("viewCount") or 0),
                    "img": (th.get("medium") or th.get("default") or {}).get("url", ""),
                    "url": "https://www.youtube.com/watch?v=" + x.get("id", "")})
    return out


def fetch_lifestyle_videos():
    """YouTube：美食、旅遊近 7 天最多觀看的台灣影片，運動為台灣運動類發燒影片（需要 YOUTUBE_API_KEY）。"""
    if not os.environ.get("YOUTUBE_API_KEY"):
        return None
    out = {}
    for k, fn in (("food", lambda: _yt_search("美食")), ("travel", lambda: _yt_search("旅遊 景點")),
                  ("sports", lambda: _yt("17"))):
        try:
            out[k] = fn()
        except RuntimeError as ex:
            print("[fetch] lifestyle %s failed: %s" % (k, ex))
            out[k] = []
    return out if any(out.values()) else None


ALL = {
    "etf": fetch_etf_premium,
    "stocks": fetch_stock_screen,
    "fx": fetch_fx,
    "music": fetch_music,
    "books": fetch_books,
    "movies": fetch_movies,
    "apps": fetch_apps_podcasts,
    "youtube": fetch_youtube,
    "drama": fetch_drama,
    "spots": fetch_travel_spots,
    "lifestyle": fetch_lifestyle_videos,
}
