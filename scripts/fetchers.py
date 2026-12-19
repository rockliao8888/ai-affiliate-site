"""各類公開資料抓取。每個 fetcher 失敗時回傳 None，由 build.py 改用上次快照。"""
import csv
import io
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode

from util import http_get, http_json, to_float, tv_movie_url

APPLE = "https://rss.applemarketingtools.com/api/v2/{cc}/{kind}/{chart}/{n}/{typ}.json"


# ---------------------------------------------------------------- 理財 ----
def fetch_stock_screen():
    """量化篩選：高殖利率 + 合理本益比 + 低股價淨值比 + 足夠成交值。"""
    val = http_json("https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL")
    day_rows = http_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL")
    vdate = roc_to_iso((val[0] if val else {}).get("Date", ""))
    ddate = roc_to_iso((day_rows[0] if day_rows else {}).get("Date", ""))
    base = {d["Code"]: d for d in day_rows} if ddate == vdate else {}  # 與本益比同一天的收盤價，換算用
    # OpenAPI 常常隔天才更新；證交所官網的盤後資料當天下午就有，收盤價優先用官網的
    try:
        ndate, new_rows = twse_day_all()
    except Exception as ex:  # noqa: BLE001
        print("[stocks] 官網盤後資料取得失敗：%s" % ex)
        ndate, new_rows = "", {}
    if ndate and ndate > ddate:
        pdate, day = ndate, new_rows
    else:
        pdate, day = ddate, {d["Code"]: d for d in day_rows}
    if pdate != vdate and not base:
        print("[stocks] 本益比資料 %s 與收盤資料 %s 日期不同且無法換算，等下次更新" % (vdate, pdate))
        return None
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
        if close and pdate != vdate:
            # 每股盈餘、股利、淨值不變，用「今日收盤 ÷ 本益比當天收盤」把三個比率換算到今日收盤價
            close_v = to_float((base.get(code) or {}).get("ClosingPrice"))
            if not close_v:
                continue
            ratio = close / close_v
            pe, dy, pb = round(pe * ratio, 2), round(dy / ratio, 2), round(pb * ratio, 2)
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
    from util import now_tw
    return {"date": pdate, "val_date": vdate, "picks": picks[:20], "universe": len(val),
            "fetched_at": now_tw().strftime("%Y-%m-%d %H:%M")}


def twse_day_all():
    """證交所官網「每日收盤行情（全部）」，收盤後當天就有資料（OpenAPI 同一份資料常常隔天才更新）。
    回傳 (ISO 日期, {代號: {ClosingPrice, Change, TradeValue}})，欄位名稱比照 OpenAPI。"""
    import json as _json
    raw = http_get("https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY_ALL?response=json")
    try:
        j = _json.loads(raw)
    except ValueError:
        if raw.lstrip("\ufeff").startswith("日期,") or "證券代號" in raw[:200]:
            # 官網現在即使指定 response=json 也回傳 CSV（第一欄是民國日期），轉成 dict 列給下面共用
            j = list(csv.DictReader(io.StringIO(raw.lstrip("\ufeff"))))
        else:
            raise RuntimeError("回應不是 JSON 也不是 CSV（%d 字元）：%r" % (len(raw), raw[:160]))
    if isinstance(j, dict) and j.get("stat") not in (None, "OK"):
        return "", {}
    fields = [str(f).strip() for f in (j.get("fields") or [])] if isinstance(j, dict) else []
    rows = (j.get("data") or []) if isinstance(j, dict) else j
    top = str(j.get("date") or "") if isinstance(j, dict) else ""
    date = "%s-%s-%s" % (top[:4], top[4:6], top[6:8]) if len(top) == 8 and top.isdigit() else ""
    out = {}
    for r in rows:
        r = dict(zip(fields, r)) if isinstance(r, list) else {str(k).strip(): v for k, v in r.items()}
        code = str(r.get("證券代號") or r.get("Code") or "").strip()
        if not code:
            continue
        if r.get("日期"):
            date = roc_to_iso(str(r["日期"]).strip())
        chg = str(r.get("漲跌價差") if r.get("漲跌價差") is not None else r.get("Change", "")).strip()
        sign = str(r.get("漲跌(+/-)") or "")  # 舊格式把正負號放在另一欄（可能含 HTML）
        if "-" in sign and not chg.startswith("-"):
            chg = "-" + chg
        out[code] = {"ClosingPrice": r.get("收盤價", r.get("ClosingPrice")), "Change": chg,
                     "TradeValue": r.get("成交金額", r.get("TradeValue"))}
    return (date if out else ""), out


# ------------------------------------------------------------- ETF 折溢價排行 ----
SITCA_NAV = "https://www.sitca.org.tw/MemberK0000/F/03/nav.csv"  # 投信投顧公會「基金淨值」，政府資料開放平臺 11109（OGDL 第 1 版）
ETF_DIV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "latest", "etf_div.json")


def _etf_dividends(today):
    """證交所＋櫃買中心「除權除息預告表」（OpenAPI）裡的 ETF 現金配息，逐日累積成近一年的配息紀錄。"""
    import json
    from util import load_json, save_json
    hist = load_json(ETF_DIV) or {}
    rows = []
    try:
        for r in http_json("https://openapi.twse.com.tw/v1/exchangeReport/TWT48U_ALL"):
            rows.append((r.get("Code"), r.get("Date"), r.get("CashDividend")))
    except Exception as ex:  # noqa: BLE001
        print("[fetch] TWT48U failed: %s" % ex)
    try:
        for r in http_json("https://www.tpex.org.tw/openapi/v1/tpex_exright_prepost"):
            r = {str(k).strip(): v for k, v in r.items()}
            code = r.get("SecuritiesCompanyCode") or r.get("Code") or r.get("股票代號")
            dt = r.get("ExRrightsExDividendDate") or r.get("ExRightsExDividendDate") or r.get("Date") or r.get("除權息日期")
            cash = r.get("CashDividend") or r.get("現金股利") or r.get("CashDividendPerShare")
            rows.append((code, dt, cash))
    except Exception as ex:  # noqa: BLE001
        print("[fetch] tpex exright failed: %s" % ex)
    for code, dt, cash in rows:
        code, dt = str(code or "").strip(), roc_to_iso(str(dt or "").strip().replace("/", ""))
        c = to_float(cash)
        if not (code.startswith("00") and c and len(dt) == 10):
            continue
        hist.setdefault(code, {})[dt] = c
    cut = (today - timedelta(days=366)).isoformat()
    hist = {k: {d: c for d, c in v.items() if d >= cut} for k, v in hist.items()}
    hist = {k: v for k, v in hist.items() if v}
    save_json(ETF_DIV, hist)
    return hist


def fetch_etf():
    """ETF 收盤折溢價排行：投信投顧公會每日淨值 × 證交所／櫃買中心收盤價（同一天）計算，加上配息、成交值與定期定額人數。"""
    from util import now_tw
    raw = urllib.request.urlopen(urllib.request.Request(SITCA_NAV, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
    for enc in ("utf-8-sig", "cp950", "big5"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    nav_rows = [r for r in csv.DictReader(io.StringIO(text)) if (r.get("受益憑證代號") or "").strip()]
    nav = {}
    for r in nav_rows:  # 同一檔取最新日期
        code, dt = r["受益憑證代號"].strip(), r.get("日期", "").strip()
        v = to_float(r.get("基金淨值"))
        if v and (code not in nav or dt > nav[code]["date"]) and (r.get("幣別") or "TWD").strip() == "TWD":
            nav[code] = {"date": dt, "nav": v, "issuer": (r.get("公司名稱") or "").strip(), "fund": (r.get("基金名稱") or "").strip()}
    px = {}
    for r in http_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"):
        px[r.get("Code")] = (roc_to_iso(r.get("Date", "")).replace("-", ""), to_float(r.get("ClosingPrice")), to_float(r.get("Change"), 0),
                             to_float(r.get("TradeValue"), 0), r.get("Name"), "上市")
    try:
        for r in http_json("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"):
            c = r.get("SecuritiesCompanyCode", "")
            if c.startswith("00"):
                px[c] = (roc_to_iso(r.get("Date", "")).replace("-", ""), to_float(r.get("Close")), to_float(str(r.get("Change", "")).replace("+", ""), 0),
                         to_float(r.get("TransactionAmount"), 0), r.get("CompanyName"), "上櫃")
    except Exception as ex:  # noqa: BLE001
        print("[fetch] tpex close failed: %s" % ex)
    acct = {}  # 證交所「定期定額交易戶數統計排行月報表」前 20 名 ETF
    try:
        for r in http_json("https://openapi.twse.com.tw/v1/ETFReport/ETFRank"):
            acct[r.get("ETFsSecurityCode")] = int(to_float(r.get("ETFsNumberofTradingAccounts"), 0))
    except Exception as ex:  # noqa: BLE001
        print("[fetch] ETFRank failed: %s" % ex)
    today = now_tw().date()
    divs = _etf_dividends(today)
    items = []
    for code, n in nav.items():
        p = px.get(code)
        if not p or p[0] != n["date"] or not p[1]:
            continue  # 收盤價和淨值必須是同一天才能算折溢價
        close, chg, tv, name, mkt = p[1], p[2], p[3], p[4], p[5]
        d = divs.get(code, {})
        last = max(d) if d else None
        yr = round(sum(d.values()) / close * 100, 2) if d else None
        items.append({"code": code, "name": name or n["fund"], "issuer": n["issuer"], "market": mkt,
                      "close": close, "chg_pct": round(chg / (close - chg) * 100, 2) if close != chg else 0,
                      "nav": n["nav"], "premium": round((close / n["nav"] - 1) * 100, 2), "value_m": round(tv / 1e6),
                      "div_last": d.get(last) if last else None, "div_date": last, "div_n": len(d), "yield_12m": yr, "div_dates": sorted(d),
                      "accounts": acct.get(code)})
    if not items:
        return None
    liquid = [x for x in items if x["value_m"] >= 10]  # 單日成交值 ≥ 1,000 萬才列入折溢價排行，避免冷門檔的價格失真
    date = max(x for x in (n["date"] for n in nav.values()))
    return {"date": "%s-%s-%s" % (date[:4], date[4:6], date[6:]), "updated": now_tw().strftime("%Y-%m-%d %H:%M"), "universe": len(items),
            "top_premium": sorted(liquid, key=lambda x: -x["premium"])[:15],
            "top_discount": sorted(liquid, key=lambda x: x["premium"])[:15],
            "top_value": sorted(items, key=lambda x: -x["value_m"])[:20]}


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
    """國內＝Apple Books 台灣榜；國外＝Apple Books 美國付費榜。"""
    res = {}
    for cc, chart in [("tw", "top-paid"), ("tw", "top-free")]:
        try:
            items = _apple(cc, "books", chart, "books")
        except RuntimeError:
            continue
        if items:
            res = {"source": "Apple Books %s %s" % (cc.upper(), chart), "items": items}
            break
    try:
        res["world"] = _apple("us", "books", "top-paid", "books")
    except RuntimeError:
        pass
    return res if (res.get("items") or res.get("world")) else None


def _movies(cc):
    j = http_json("https://itunes.apple.com/%s/rss/topmovies/limit=25/json" % cc)
    out = []
    for i, e in enumerate(j.get("feed", {}).get("entry", [])):
        imgs = e.get("im:image", [])
        out.append({
            "rank": i + 1, "name": e.get("im:name", {}).get("label"),
            "genre": e.get("category", {}).get("attributes", {}).get("label", ""),
            "img": imgs[-1]["label"] if imgs else "",
            # 直接連 Apple TV 網頁版：舊的 itunes.apple.com 連結在裝了 iTunes／Apple TV App 的 Windows 電腦上
            # 會被交給 App 開啟，顯示「台灣商店目前沒有你要求的項目」。tv.apple.com 在瀏覽器裡就能看介紹與租借。
            "url": tv_movie_url(e.get("id", {}).get("label"), e.get("id", {}).get("attributes", {}).get("im:id"), cc),
            "summary": (e.get("summary", {}).get("label") or "")[:120],
        })
    return out


def fetch_movies():
    """國內＝Apple TV 台灣電影榜；國外＝美國電影榜。"""
    out = _movies("tw")
    try:
        world = _movies("us")
    except Exception as ex:  # noqa: BLE001
        print("[fetch] movies us failed: %s" % ex)
        world = []
    return {"items": out, "world": world} if (out or world) else None


def fetch_apps_podcasts():
    apps = _apple("tw", "apps", "top-free", "apps")
    pods = _apple("tw", "podcasts", "top", "podcasts")
    res = {"apps": apps, "podcasts": pods}
    for k, kind, chart, typ in (("apps_world", "apps", "top-free", "apps"), ("podcasts_world", "podcasts", "top", "podcasts")):
        try:
            res[k] = _apple("us", kind, chart, typ)  # 國外＝美國榜
        except Exception as ex:  # noqa: BLE001
            print("[fetch] %s failed: %s" % (k, ex))
    return res if (apps or pods) else None


# ---------------------------------------------------------- 10 大熱門 ----
def _yt(category=None, n=10, region="TW"):
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return []
    q = {"part": "snippet,statistics", "chart": "mostPopular", "regionCode": region, "hl": "zh-TW",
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
    res = {"videos": videos, "music": music}
    try:  # 國外＝YouTube 美國發燒榜（每次各 1 單位配額）
        res["videos_world"] = _yt(region="US")
        res["music_world"] = _yt("10", region="US")
    except RuntimeError as ex:
        print("[fetch] youtube us failed: %s" % ex)
    return res if (videos or music) else None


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
                    # netflix.com/search 需登入，改用 Google 搜尋，第一筆通常是 Netflix 公開影片頁
                    "url": "https://www.google.com/search?q=" + quote(title + " Netflix")})
    res = {"week": week, "items": out}
    try:  # 全球影集榜：英語＋非英語兩榜合併，依當週觀看次數排序
        g = http_get("https://www.netflix.com/tudum/top10/data/all-weeks-global.tsv", timeout=90)
        grows = [r for r in csv.DictReader(io.StringIO(g), delimiter="\t") if str(r.get("category", "")).startswith("TV")]
        gw = max(r["week"] for r in grows)
        cur = sorted((r for r in grows if r["week"] == gw), key=lambda r: -float(r.get("weekly_views") or r.get("weekly_hours_viewed") or 0))
        gl = []
        for r in cur[:10]:
            title, season = r.get("show_title") or "", r.get("season_title") or ""
            gl.append({"rank": len(gl) + 1, "name": title, "season": "" if season in ("N/A", title) else season,
                       "weeks": int(r.get("cumulative_weeks_in_top_10") or 1), "img": "",
                       "lang": "英語" if "(English)" in r.get("category", "") else "非英語",
                       "views": int(float(r.get("weekly_views") or 0)),
                       "url": "https://www.google.com/search?q=" + quote(title + " Netflix")})
        res.update(global_week=gw, global_items=gl)
    except Exception as ex:  # noqa: BLE001  全球榜失敗不影響台灣榜
        print("[fetch] drama global failed: %s" % ex)
    return res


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
        if _num(r[c_year]) != year:
            continue
        top = (r.get(c_name) or "").strip()
        sub = (r.get(c_sub) or "").strip() if c_sub else ""
        if top in ("", "-", "－"):  # 新格式：觀光遊憩區為「-」，據點名稱在「細分」
            top, sub = sub, ""
        if not top:
            continue
        city = ((r.get(c_city) or "").strip().splitlines() or [""])[0].strip() if c_city else ""  # 縣市可能是「屏東縣\nPingtung County」
        g = groups.setdefault((top, city), {"whole": None, "parts": 0, "city": city,
                                            "type": (r.get(c_type) or "").strip() if c_type else ""})
        if sub in ("", "-", "－", top):
            g["whole"] = max(g["whole"] or 0, _num(r[c_total]))
        else:
            g["parts"] += _num(r[c_total])
    items = [{"name": n, "city": g["city"], "type": g["type"], "visitors": g["whole"] if g["whole"] is not None else g["parts"]}
             for (n, _c), g in groups.items()]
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
            got = parse_spots_csv(r.read())
        if got and (not best or got["year"] > best["year"]):
            best = got
    return best


def _yt_search(q, days=7, n=10, region="TW", lang="zh-Hant", duration=None):
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return []
    after = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    j = http_json("https://www.googleapis.com/youtube/v3/search?" + urlencode({
        "part": "id", "type": "video", "q": q, "regionCode": region, "relevanceLanguage": lang,
        "order": "viewCount", "publishedAfter": after, "maxResults": n, "safeSearch": "strict", "key": key,
        **({"videoDuration": duration} if duration else {})}))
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


def _yt_shorts(region="TW", n=10, max_sec=180):
    """YouTube 發燒影片（mostPopular）中長度 ≤ 3 分鐘的短影音，依觀看次數排序；每次只花 1 單位配額。"""
    import re as _re
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return []
    v = http_json("https://www.googleapis.com/youtube/v3/videos?" + urlencode({
        "part": "snippet,statistics,contentDetails", "chart": "mostPopular", "regionCode": region,
        "hl": "zh-TW", "maxResults": 50, "key": key}))

    def secs(d):
        m = _re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
        return sum(int(x or 0) * k for x, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else 9999
    rows = [x for x in v.get("items", []) if 0 < secs(x.get("contentDetails", {}).get("duration")) <= max_sec]
    out = []
    for x in sorted(rows, key=lambda x: -int(x.get("statistics", {}).get("viewCount") or 0))[:n]:
        sn, th = x.get("snippet", {}), x.get("snippet", {}).get("thumbnails", {})
        out.append({"rank": len(out) + 1, "name": (sn.get("localized") or {}).get("title") or sn.get("title"),
                    "artist": sn.get("channelTitle", ""), "views": int(x.get("statistics", {}).get("viewCount") or 0),
                    "img": (th.get("medium") or th.get("default") or {}).get("url", ""),
                    "url": "https://www.youtube.com/watch?v=" + x.get("id", "")})
    return out


def fetch_lifestyle_videos():
    """YouTube：美食、旅遊近 7 天最多觀看的台灣影片，運動為台灣運動類發燒影片，英文學習影片，國內外短影音（Shorts）（需要 YOUTUBE_API_KEY）。"""
    if not os.environ.get("YOUTUBE_API_KEY"):
        return None
    out = {}
    for k, fn in (("food", lambda: _yt_search("美食")), ("travel", lambda: _yt_search("旅遊 景點")),
                  ("sports", lambda: _yt("17")),
                  # 英文學習：台灣觀眾近 14 天最多觀看
                  # 只留標題有「英文／英語／English」且像教學的影片，排除只是提到英語的時事節目
                  ("english", lambda: [dict(x, rank=i + 1) for i, x in enumerate(
                      [y for y in _yt_search("學英文", days=14, n=25)
                       if __import__("re").search(r"學(習)?英[文語]|練英[文語]|英[文語](口說|口語|聽力|單字|文法|發音|會話|句|課)|Learn(ing)? English|English (lesson|speaking|listening)",
                                                  y["name"] or "", __import__("re").I)][:10])]),
                  # 短影音：YouTube 發燒影片中 3 分鐘以內的影片，國內＝台灣發燒榜、國外＝美國發燒榜
                  ("shorts_tw", lambda: _yt_shorts("TW")), ("shorts_world", lambda: _yt_shorts("US")),
                  # 國外：美國近 7 天最多觀看的美食、旅遊影片，與美國運動類發燒影片
                  ("food_world", lambda: _yt_search("food", region="US", lang="en")),
                  ("travel_world", lambda: _yt_search("travel", region="US", lang="en")),
                  ("sports_world", lambda: _yt("17", region="US"))):
        try:
            out[k] = fn()
        except RuntimeError as ex:
            print("[fetch] lifestyle %s failed: %s" % (k, ex))
            out[k] = []
    return out if any(out.values()) else None


def fetch_mops_news():
    """證交所 OpenAPI「上市公司每日重大訊息」（開放資料授權，可商用、需標示出處）。
    每次只提供當日資料，所以和上次快照合併，保留各公司近 30 天、最多 5 則。"""
    from util import DATA_DIR, load_json
    rows = http_json("https://openapi.twse.com.tw/v1/opendata/t187ap04_L")
    old = load_json(os.path.join(DATA_DIR, "latest", "mops.json")) or {}
    hist = old.get("by_code", {})
    for r in rows if isinstance(rows, list) else []:
        r = {str(k).strip(): v for k, v in r.items()}  # 欄位名稱可能帶空白，例如「主旨 」
        code = str(r.get("公司代號") or "").strip()
        title = " ".join(str(r.get("主旨") or "").split())
        if not code or not title:
            continue
        date = roc_to_iso(str(r.get("發言日期") or "").strip())
        item = {"date": date, "time": str(r.get("發言時間") or "").strip(), "title": title[:120]}
        lst = hist.setdefault(code, [])
        if not any(x["date"] == item["date"] and x["title"] == item["title"] for x in lst):
            lst.append(item)
    cutoff = (datetime.now(timezone.utc) + timedelta(hours=8) - timedelta(days=30)).strftime("%Y-%m-%d")
    for code in list(hist):
        hist[code] = sorted([x for x in hist[code] if x["date"] >= cutoff], key=lambda x: (x["date"], x["time"]), reverse=True)[:5]
        if not hist[code]:
            del hist[code]
    return {"by_code": hist} if hist else None


# ---------------------------------------------------------- 熱門話題 ----
WIKI = "https://zh.wikipedia.org"
WIKI_SKIP = ("Wikipedia:", "Special:", "特殊:", "File:", "Template:", "Help:", "Portal:", "Category:", "維基百科:", "维基百科:", "Talk:")
WIKI_BLOCK = ("色情", "性交", "AV女優", "成人影片")


def _wiki_get(url):
    """維基媒體 API：要求繁體（臺灣）字詞轉換。"""
    ua = "YoursNewsBot/1.0 (https://www.yours-news.com/about.html; static site generator)"  # 維基媒體要求附聯絡網址
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "zh-tw", "Api-User-Agent": ua})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8")


def _strip(html):
    import re
    from html import unescape
    return " ".join(unescape(re.sub(r"<[^>]+>", "", html or "")).split())


def _wiki_url(title):
    return "%s/zh-tw/%s" % (WIKI, quote((title or "").replace(" ", "_")))


def _wiki_feed(day):
    import json
    return json.loads(_wiki_get("%s/api/rest_v1/feed/featured/%s" % (WIKI, day.strftime("%Y/%m/%d"))))


def _wiki_dyk():
    """中文維基百科首頁「你知道嗎？」：每則是一個冷知識提問，連到解答條目。"""
    import json
    import re
    h = json.loads(_wiki_get(WIKI + "/w/api.php?action=parse&page=Wikipedia:%E9%A6%96%E9%A1%B5&prop=text"
                             "&format=json&formatversion=2&variant=zh-tw"))["parse"]["text"]
    i = h.find("你知道嗎")
    if i < 0:
        return []
    seg = h[i:h.find("</ul>", i)]
    out = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", seg, re.S):
        q = _strip(li).replace("（圖）", "").strip()
        if len(q) < 8 or not q.endswith("？"):
            continue  # 略過「候選／存檔」等連結
        m = re.search(r'<b>\s*<a href="/(?:wiki|zh-tw|zh-hant)/([^"#?]+)', li) or re.search(r'<a href="/(?:wiki|zh-tw|zh-hant)/([^"#?]+)', li)
        out.append({"q": q, "url": "%s/zh-tw/%s" % (WIKI, m.group(1)) if m else WIKI})
    return out


def fetch_wiki_trends():
    """熱門話題：中文維基百科每日最多人閱讀的條目、首頁「你知道嗎？」與「歷史上的今天」（CC BY-SA 4.0）。"""
    from util import DATA_DIR, load_json
    old = load_json(os.path.join(DATA_DIR, "latest", "trends.json")) or {}
    today = datetime.now(timezone.utc)
    feed = _wiki_feed(today)
    mr = feed.get("mostread") or {}
    if not mr.get("articles"):  # 當天的閱讀榜還沒產生時，改用前一天
        feed = _wiki_feed(today - timedelta(days=1))
        mr = feed.get("mostread") or {}
    try:
        # 某天 feed 的閱讀榜是前一天的資料，所以用閱讀榜日期去抓，就能拿到再前一天的榜單做比較
        prev = _wiki_feed(datetime.strptime(mr["date"][:10], "%Y-%m-%d"))
        prev_titles = {a["titles"].get("canonical") for a in (prev.get("mostread") or {}).get("articles", [])}
    except Exception:  # noqa: BLE001
        prev_titles = set()
    hot = []
    for a in mr.get("articles", []):
        t = a.get("titles") or {}
        name = t.get("normalized") or _strip(t.get("display")) or ""
        if not name or name.startswith(WIKI_SKIP) or any(b in name for b in WIKI_BLOCK) or a.get("type") == "disambiguation":
            continue
        hot.append({"rank": len(hot) + 1, "q": name, "views": a.get("views") or 0, "desc": a.get("description") or "",
                    "url": _wiki_url(t.get("canonical") or name), "rising": bool(prev_titles) and t.get("canonical") not in prev_titles})
        if len(hot) >= 20:
            break
    try:
        dyk = _wiki_dyk()
    except Exception as ex:  # noqa: BLE001
        print("[fetch] wiki dyk failed:", ex)
        dyk = []
    seen, faq = set(), []
    for x in dyk + old.get("faq", []):  # 新的在前，保留最近 30 則
        if x.get("q") and x["q"] not in seen:
            seen.add(x["q"])
            faq.append(x)
    otd = []
    for x in (feed.get("onthisday") or [])[:8]:
        pages = [((pg.get("titles") or {}).get("canonical"), (pg.get("titles") or {}).get("normalized") or "") for pg in x.get("pages") or []]
        txt = x.get("text") or ""  # 優先連到內文最先提到的條目（通常是事件主角）
        pages = [c for c, n in sorted([p for p in pages if p[0] and p[1] and p[1] in txt], key=lambda p: txt.find(p[1]))]             or [c for c, n in pages if c and not c.endswith("年")]
        if x.get("text"):
            otd.append({"year": x.get("year"), "text": x["text"].replace("（圖）", ""), "url": _wiki_url(pages[0]) if pages else WIKI})
    if not (hot or faq):
        return None
    return {"date": (mr.get("date") or "")[:10], "hot": hot, "faq": faq[:30], "onthisday": otd, "hot_world": _wiki_en_hot(today)}


def _wiki_en_hot(today, n=20):
    """國外熱門話題：英文維基百科單日閱讀排行（CC BY-SA 4.0）。"""
    import json
    skip = ("Main_Page", "Special:", "Wikipedia:", "Portal:", "File:", "Help:", "Talk:", "Category:")
    for day in (today, today - timedelta(days=1)):
        try:
            mr = json.loads(_wiki_get("https://en.wikipedia.org/api/rest_v1/feed/featured/%s" % day.strftime("%Y/%m/%d"))).get("mostread") or {}
        except Exception as ex:  # noqa: BLE001
            print("[fetch] en wiki failed: %s" % ex)
            continue
        out = []
        for a in mr.get("articles", []):
            t = a.get("titles") or {}
            c = t.get("canonical") or ""
            if not c or c.startswith(skip) or a.get("type") == "disambiguation":
                continue
            out.append({"rank": len(out) + 1, "q": t.get("normalized") or c.replace("_", " "), "views": a.get("views") or 0,
                        "desc": a.get("description") or "", "url": "https://en.wikipedia.org/wiki/" + quote(c)})
            if len(out) >= n:
                break
        if out:
            return out
    return []


# ------------------------------------------------------------ 瀏覽人次 ----
VISITS_Q = """query($acct: string!, $f: AccountRumPageloadEventsAdaptiveGroupsFilter_InputObject!) {
  viewer { accounts(filter: {accountTag: $acct}) {
    days: rumPageloadEventsAdaptiveGroups(limit: 20, filter: $f, orderBy: [date_ASC]) { count dimensions { date } }
  } } }"""


# ------------------------------------------------------------- 人氣排行榜 ----
def _wiki_canonical(project, titles):
    """批次查詢條目的正式名稱（處理重新導向）；不存在的條目不回傳。"""
    import json
    import time
    out = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        url = "https://%s.wikipedia.org/w/api.php?%s" % (project, urlencode(
            {"action": "query", "titles": "|".join(chunk), "redirects": 1, "format": "json"}))
        for n in range(3):  # 被限流（429）時稍等再試
            try:
                j = json.loads(_wiki_get(url)).get("query", {})
                break
            except Exception:  # noqa: BLE001
                if n == 2:
                    raise
                time.sleep(10 * (n + 1))
        norm = {r["from"]: r["to"] for r in j.get("normalized", [])}
        red = {r["from"]: r["to"] for r in j.get("redirects", [])}
        ok = {p["title"] for p in j.get("pages", {}).values() if "missing" not in p and "invalid" not in p}
        for t in chunk:
            n = norm.get(t, t)
            n = red.get(n, n)
            if n in ok:
                out[t] = n
        time.sleep(1)
    return out


def _pageviews(project, title, start, end):
    import json
    import time
    from urllib.error import HTTPError
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/%s.wikipedia/all-access/user/%s/daily/%s00/%s00"
           % (project, quote(title.replace(" ", "_"), safe=""), start, end))
    for n in range(3):
        try:
            return sum(x.get("views", 0) for x in json.loads(_wiki_get(url)).get("items", []))
        except HTTPError as ex:
            if ex.code != 429 or n == 2:  # 404＝條目不存在；429＝被限流，稍等再試
                raise
            time.sleep(5 * (n + 1))


def fetch_rankings():
    """人氣排行榜：config/rankings.json 的候選清單，依維基百科近 30 天條目瀏覽次數排名（Wikimedia Pageviews API，CC0）。
    一天只更新一次；國內榜用中文維基，國外榜用英文維基。"""
    import time
    from util import DATA_DIR, config, load_json, now_tw
    today = now_tw().strftime("%Y-%m-%d")
    old = load_json(os.path.join(DATA_DIR, "latest", "rankings.json")) or {}
    cfg = config("rankings.json") or {}
    keys = [x["key"] for x in cfg.get("lists", [])]
    if old.get("date") == today and [x["key"] for x in old.get("lists", [])] == keys:
        return old
    end = now_tw() - timedelta(days=1)
    start = end - timedelta(days=29)
    s, t = start.strftime("%Y%m%d"), end.strftime("%Y%m%d")
    out, cache = [], dict(old.get("canon") or {})  # 條目正式名稱的快取：「專案|名稱」→ 正式名稱（空字串＝不存在）
    for lst in cfg.get("lists", []):
        proj = lst.get("project", "zh")
        items = [x for x in lst.get("items", []) if x.get("wiki") and x.get("name")]
        todo = [x["wiki"] for x in items if "%s|%s" % (proj, x["wiki"]) not in cache]
        if todo:
            try:
                found = _wiki_canonical(proj, todo)
                cache.update({"%s|%s" % (proj, w): found.get(w, "") for w in todo})
            except Exception as ex:  # noqa: BLE001  查不到正式名稱時先直接用原名稱
                print("[rankings] %s 查詢條目名稱失敗，改用原名稱：%s" % (lst["key"], ex))
        rows, seen = [], set()
        for x in items:
            title = cache.get("%s|%s" % (proj, x["wiki"]), x["wiki"])
            if not title or title in seen:
                continue
            seen.add(title)
            try:
                views = _pageviews(proj, title, s, t)
            except Exception:  # noqa: BLE001  單一條目失敗（多半是條目不存在）就略過
                continue
            time.sleep(0.3)
            wiki = ("https://zh.wikipedia.org/zh-tw/" if proj == "zh" else "https://en.wikipedia.org/wiki/") + quote(title.replace(" ", "_"))
            rows.append({"name": x["name"], "q": x.get("q") or "", "views": views, "wiki": wiki})
        rows.sort(key=lambda r: -r["views"])
        if len(rows) >= 3:
            for i, r in enumerate(rows[:10]):
                r["rank"] = i + 1
            out.append({"key": lst["key"], "title": lst["title"], "icon": lst.get("icon", ""), "project": proj, "items": rows[:10]})
    if not out:
        return None
    return {"date": today, "range": "%s～%s" % (start.strftime("%m/%d"), end.strftime("%m/%d")), "lists": out, "canon": cache}


# ------------------------------------------------------------- 熱門工作排行 ----
# 勞動部勞動力發展署「台灣就業通網站職缺清單」開放資料（政府資料開放授權條款第 1 版，可商業使用，需標示來源）。
# 每次查詢最多 1000 筆，所以先依縣市查詢，筆數到上限的縣市再改用 3 碼郵遞區號逐區查詢。
TWJ = "https://free.taiwanjobs.gov.tw/WebService_Taipei/Webservice.ashx?T=CSV&count=1000&"
TWJ_CITY = {
    "01": "100 103 104 105 106 108 110 111 112 114 115 116",
    "02": "800 801 802 803 804 805 806 807 811 812 813 814 815 820 821 822 823 824 825 826 827 828 829 830 831 832 833 840 842 843 844 845 846 847 848 849 851 852",
    "11": "200 201 202 203 204 205 206", "12": "300",
    "13": "400 401 402 403 404 406 407 408 411 412 413 414 420 421 422 423 424 426 427 428 429 432 433 434 435 436 437 438 439",
    "14": "600",
    "15": "700 701 702 704 708 709 710 711 712 713 714 715 716 717 718 719 720 721 722 723 724 725 726 727 730 731 732 733 734 735 736 737 741 742 743 744 745",
    "23": "890 891 892 893 894 896", "24": "209 210 211 212",
    "31": "207 208 220 221 222 223 224 226 227 228 231 232 233 234 235 236 237 238 239 241 242 243 244 247 248 249 251 252 253",
    "32": "260 261 262 263 264 265 266 267 268 269 270 272",
    "33": "320 324 325 326 327 328 330 333 334 335 336 337 338",
    "34": "302 303 304 305 306 307 308 310 311 312 313 314 315",
    "35": "350 351 352 353 354 356 357 358 360 361 362 363 364 365 366 367 368 369",
    "37": "500 502 503 504 505 506 507 508 509 510 511 512 513 514 515 516 520 521 522 523 524 525 526 527 528 530",
    "38": "540 541 542 544 545 546 551 552 553 555 556 557 558",
    "39": "630 631 632 633 634 635 636 637 638 640 643 646 647 648 649 651 652 653 654 655",
    "40": "602 603 604 605 606 607 608 611 612 613 614 615 616 621 622 623 624 625",
    "43": "900 901 902 903 904 905 906 907 908 909 911 912 913 920 921 922 923 924 925 926 927 928 929 931 932 940 941 942 943 944 945 946 947",
    "44": "880 881 882 883 884 885", "45": "970 971 972 973 974 975 976 977 978 979 981 982 983",
    "46": "950 951 952 953 954 955 956 957 958 959 961 962 963 964 965 966",
}


def _twj(q):
    req = urllib.request.Request(TWJ + q, headers={"User-Agent": "Mozilla/5.0 (compatible; YoursNewsBot/1.0; +https://www.yours-news.com/about.html)"})
    for n in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                rows = list(csv.reader(io.StringIO(r.read().decode("utf-8-sig", errors="replace"))))
            return [x for x in rows[1:] if len(x) >= 19]
        except Exception:  # noqa: BLE001
            if n == 2:
                raise
            import time
            time.sleep(3 * (n + 1))


def _wan(v):
    """月薪換成「3.2 萬」的寫法。"""
    return ("%.1f" % (v / 10000)).rstrip("0").rstrip(".") + " 萬"


def _median(v):
    v = sorted(v)
    return v[len(v) // 2] if v else None


def fetch_jobs():
    """熱門工作排行：台灣就業通全國職缺，統計各職務的徵才人數、起薪中位數、兼職時薪與縣市分布。一天更新一次。"""
    import collections
    from concurrent.futures import ThreadPoolExecutor
    from util import DATA_DIR, load_json, now_tw
    now = now_tw()
    today = now.strftime("%Y-%m-%d")
    old = load_json(os.path.join(DATA_DIR, "latest", "jobs.json")) or {}
    if old.get("date") == today:
        return old
    rows, fails = {}, 0
    zips = []
    for city, zs in TWJ_CITY.items():
        try:
            got = _twj("city=" + city)
        except Exception as ex:  # noqa: BLE001
            print("[jobs] city %s 失敗：%s" % (city, ex))
            got, fails = [], fails + 1
        for x in got:
            rows[x[16]] = x
        if len(got) >= 1000 or not got:
            zips += zs.split()
    def one(z):
        try:
            return _twj("zipno=" + z)
        except Exception as ex:  # noqa: BLE001
            print("[jobs] zip %s 失敗：%s" % (z, ex))
            return None
    with ThreadPoolExecutor(4) as pool:
        for got in pool.map(one, zips):
            if got is None:
                fails += 1
                continue
            for x in got:
                rows[x[16]] = x
    cut, tdy = (now - timedelta(days=120)).strftime("%Y%m%d"), now.strftime("%Y%m%d")
    live = [x for x in rows.values() if x[18] >= cut and (not x[7].strip() or x[7] >= tdy)]
    print("[jobs] 取得 %d 筆，有效 %d 筆，失敗查詢 %d 次" % (len(rows), len(live), fails))
    if len(live) < 3000 or fails > 30:
        return None  # 資料明顯不完整就沿用上次快照
    cats = {}
    bigp, cityp = collections.Counter(), collections.Counter()
    total_p = 0
    for x in live:
        name = x[5].strip() or x[0].strip()
        try:
            p = max(1, min(50, int(x[6] or 1)))
        except ValueError:
            p = 1
        c = cats.setdefault(name, {"name": name, "big": x[3].strip(), "n": 0, "p": 0, "lo": [], "hi": [], "pt": 0, "hr": [], "city": collections.Counter(), "new": None, "newpt": None})
        c["n"] += 1
        c["p"] += p
        total_p += p
        bigp[x[3].strip() or "其他職類"] += p
        cityp[x[9][:3]] += p
        c["city"][x[9][:3]] += p
        lo, hi = to_float(x[13]), to_float(x[14])
        if x[12].strip() == "月薪" and lo and 20000 <= lo <= 500000:
            c["lo"].append(lo)
            if hi and lo <= hi <= 1000000:
                c["hi"].append(hi)
        if x[1].strip() == "兼職":
            c["pt"] += 1
            if x[12].strip() == "時薪" and lo and 150 <= lo <= 2000:
                c["hr"].append(lo)
        sal = ""
        if lo and x[12].strip() in ("月薪", "時薪", "日薪"):
            sal = "%s %s%s" % (x[12].strip(), "{:,}".format(int(lo)), ("～" + "{:,}".format(int(hi))) if hi and hi > lo else "")
        info = {"title": x[0].strip()[:40], "city": x[9].strip()[:12], "sal": sal, "url": x[16].strip(), "d": x[18]}
        if not c["new"] or x[18] > c["new"]["d"]:
            c["new"] = info
        if x[1].strip() == "兼職" and (not c["newpt"] or x[18] > c["newpt"]["d"]):
            c["newpt"] = info

    def row(c, i):
        lo, hi = _median(c["lo"]), _median(c["hi"])
        return {"rank": i + 1, "name": c["name"], "big": c["big"], "n": c["n"], "p": c["p"],
                "lo": _wan(lo) if lo and len(c["lo"]) >= 3 else "", "hi": _wan(hi) if hi and len(c["hi"]) >= 3 else "",
                "hr": int(_median(c["hr"])) if len(c["hr"]) >= 3 else None, "pt": c["pt"],
                "cities": [k for k, _ in c["city"].most_common(3)], "new": c["new"], "newpt": c["newpt"]}
    allc = list(cats.values())
    demand = sorted([c for c in allc if c["name"] != "兼職人員"], key=lambda c: -c["p"])[:10]
    pay = sorted([c for c in allc if len(c["lo"]) >= 15], key=lambda c: -_median(c["lo"]))[:10]
    part = sorted([c for c in allc if c["pt"] >= 5], key=lambda c: -c["pt"])[:10]
    return {"date": today, "n": len(live), "p": total_p,
            "demand": [row(c, i) for i, c in enumerate(demand)],
            "pay": [row(c, i) for i, c in enumerate(pay)],
            "part": [row(c, i) for i, c in enumerate(part)],
            "big": [{"rank": i + 1, "name": k, "p": v, "pct": round(v * 100 / total_p, 1)} for i, (k, v) in enumerate(bigp.most_common(10))],
            "city": [{"rank": i + 1, "name": k, "p": v, "pct": round(v * 100 / total_p, 1)} for i, (k, v) in enumerate(cityp.most_common(10))]}


# ------------------------------------------------------------- 預售屋建案排行 ----
LVR = "https://plvr.land.moi.gov.tw/"  # 內政部不動產交易實價查詢服務網（政府資料開放授權條款）


def _lvr_zip(url):
    import zipfile
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; YoursNewsBot/1.0; +https://www.yours-news.com/about.html)"})
    with urllib.request.urlopen(req, timeout=240) as r:
        return zipfile.ZipFile(io.BytesIO(r.read()))


def _roc_date(v):
    v = (v or "").strip()
    return "%d/%s/%s" % (int(v[:-4]), v[-4:-2], v[-2:]) if len(v) >= 6 and v.isdigit() else ""


def _presale_rank(z, k):
    """統計壓縮檔內各縣市「預售屋買賣」（*_lvr_land_b.csv）各建案的成交筆數，排除已解約的交易。"""
    cities = {}
    if "manifest.csv" in z.namelist():
        for r in csv.reader(io.StringIO(z.read("manifest.csv").decode("utf-8-sig"))):
            if len(r) >= 3 and r[0].endswith("_lvr_land_b.csv"):
                cities[r[0][0]] = r[2].replace("預售屋買賣", "").replace("不動產買賣", "").strip()
    agg, dates = {}, []
    for n in z.namelist():
        if not n.endswith("_lvr_land_b.csv"):
            continue
        rows = list(csv.reader(io.StringIO(z.read(n).decode("utf-8-sig", errors="replace"))))
        if not rows:
            continue
        h = {c: i for i, c in enumerate(rows[0])}
        need = ("建案名稱", "解約情形", "鄉鎮市區", "交易年月日", "單價元平方公尺", "總價元")
        if any(c not in h for c in need):
            continue
        for r in rows[2:]:
            if len(r) < len(h):
                continue
            case = r[h["建案名稱"]].strip()
            if not case or r[h["解約情形"]].strip() or "?" in case:
                continue
            city = cities.get(n[0], "")
            key = (city, case)
            a = agg.setdefault(key, {"case": case, "city": city, "district": r[h["鄉鎮市區"]].strip(), "n": 0, "up": [], "tp": []})
            a["n"] += 1
            up, tp = to_float(r[h["單價元平方公尺"]]), to_float(r[h["總價元"]])
            if up:
                a["up"].append(up)
            if tp:
                a["tp"].append(tp)
            dates.append(r[h["交易年月日"]])
    top = sorted(agg.values(), key=lambda a: -a["n"])[:k]
    out = []
    for i, a in enumerate(top):
        out.append({"rank": i + 1, "case": a["case"], "city": a["city"], "district": a["district"], "n": a["n"],
                    "ping": round(sum(a["up"]) / len(a["up"]) * 3.305785 / 10000, 1) if a["up"] else None,
                    "total": round(sorted(a["tp"])[len(a["tp"]) // 2] / 10000) if a["tp"] else None})
    span = "%s～%s" % (_roc_date(min(dates)), _roc_date(max(dates))) if dates else ""
    return out, span


def fetch_presale():
    """新建案（預售屋）成交排行：內政部實價登錄。最近一季的季資料一週更新一次，最新一期（約 10 天）每天更新。"""
    from util import DATA_DIR, load_json, now_tw
    old = load_json(os.path.join(DATA_DIR, "latest", "presale.json")) or {}
    today = now_tw()
    out = {"date": today.strftime("%Y-%m-%d")}
    if old.get("date") == out["date"] and old.get("period"):
        return old
    try:
        top, span = _presale_rank(_lvr_zip(LVR + "Download?type=zip&fileName=lvr_landcsv.zip"), 10)
        if top:
            out.update(period=top, period_span=span)
    except Exception as ex:  # noqa: BLE001
        print("[presale] 本期資料失敗：%s" % ex)
    fresh = old.get("season_at") and (today - datetime.strptime(old["season_at"], "%Y-%m-%d").replace(tzinfo=today.tzinfo)).days < 7
    if fresh and old.get("season_top"):
        out.update({k: old[k] for k in ("season", "season_span", "season_top", "season_at")})
    else:
        roc, q = today.year - 1911, (today.month - 1) // 3 + 1
        for _ in range(4):  # 由最近的季別往回找，第一個有資料的就是最新一季
            season = "%dS%d" % (roc, q)
            try:
                top, span = _presale_rank(_lvr_zip(LVR + "DownloadSeason?season=%s&type=zip&fileName=lvr_landcsv.zip" % season), 15)
                if top:
                    out.update(season=season, season_span=span, season_top=top, season_at=out["date"])
                    break
            except Exception:  # noqa: BLE001  該季還沒發布
                pass
            roc, q = (roc, q - 1) if q > 1 else (roc - 1, 4)
        else:
            if old.get("season_top"):
                out.update({k: old[k] for k in ("season", "season_span", "season_top", "season_at")})
    return out if (out.get("period") or out.get("season_top")) else None


# ------------------------------------------------------------- 即時新聞跑馬燈 ----
EY_RSS = "https://www.ey.gov.tw/RSS_Content.aspx?ModuleType=3"  # 行政院「本院新聞」RSS（政府網站資料開放宣告）


def _wiki_news():
    """中文維基百科首頁「新聞動態」：國內外重大新聞，各則連到相關條目（CC BY-SA 4.0）。"""
    import json
    import re
    h = json.loads(_wiki_get(WIKI + "/w/api.php?action=parse&page=Wikipedia:%E9%A6%96%E9%A1%B5&prop=text"
                             "&format=json&formatversion=2&variant=zh-tw"))["parse"]["text"]
    i = h.find("新聞動態")
    if i < 0:
        return []
    seg = h[i:h.find("</ul>", i)]
    out = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", seg, re.S):
        t = _strip(li).replace("（圖）", "").strip()
        if len(t) < 12 or t.startswith(("正在發生", "最近逝世", "候選", "訃聞", "更多")):
            continue
        m = re.search(r'<b>\s*<a href="/(?:wiki|zh-tw|zh-hant)/([^"#?]+)', li) or re.search(r'<a href="/(?:wiki|zh-tw|zh-hant)/([^"#?]+)', li)
        out.append({"t": t, "u": "%s/zh-tw/%s" % (WIKI, m.group(1)) if m else WIKI + "/zh-tw/Portal:新聞動態", "src": "維基百科"})
    return out[:8]


def _ey_news():
    raw = http_get(EY_RSS, timeout=25)
    root = ET.fromstring(raw.lstrip("\ufeff").encode("utf-8") if isinstance(raw, str) else raw)
    out = []
    for it in root.iter("item"):
        t, u = (it.findtext("title") or "").strip(), (it.findtext("link") or "").strip()
        if t and u.startswith("https://www.ey.gov.tw/"):
            out.append({"t": t, "u": u, "src": "行政院"})
    return out[:6]


def fetch_news():
    """跑馬燈新聞：維基百科「新聞動態」（國內外）＋行政院新聞（國內）。只取標題與連結，點擊前往原出處。"""
    items = []
    for fn in (_wiki_news, _ey_news):
        try:
            items += fn()
        except Exception as ex:  # noqa: BLE001  其中一個來源失敗不影響另一個
            print("[news] %s 失敗：%s" % (fn.__name__, ex))
    if not items:
        return None
    from util import now_tw
    wk, ey = [x for x in items if x["src"] == "維基百科"], [x for x in items if x["src"] == "行政院"]
    mixed = [x for pair in zip(wk, ey) for x in pair] + wk[len(ey):] + ey[len(wk):]  # 國內外交錯
    return {"updated": now_tw().strftime("%Y-%m-%d %H:%M"), "items": mixed}


def fetch_visits():
    """累計瀏覽人次：讀 Cloudflare Web Analytics 的每日瀏覽次數（只有匯總數字，不含任何訪客個人資料）。
    Cloudflare 只保留近期資料，所以每天的數字存進快照，超過 10 天的併入 base，累計 = base + 近幾天加總。
    沒設定 CF_API_TOKEN / CF_ACCOUNT_ID 時回傳 None（網站就不顯示計數）。"""
    tok, acct = os.environ.get("CF_API_TOKEN"), os.environ.get("CF_ACCOUNT_ID")
    if not (tok and acct):
        return None
    import report
    from util import DATA_DIR, config, load_json, now_tw
    site = config("site.json")
    host = site.get("custom_domain") or site["base_url"].split("//")[-1].split("/")[0]
    tag = os.environ.get("CF_SITE_TAG") or report.find_site_tag(tok, acct, host)
    if not tag:
        raise RuntimeError("找不到 %s 的 Web Analytics 網站" % host)
    now = datetime.now(timezone.utc)
    f = {"siteTag": tag, "datetime_geq": (now - timedelta(days=8)).strftime("%Y-%m-%dT00:00:00Z"),
         "datetime_lt": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    j = report._req(report.CF_GQL, {"query": VISITS_Q, "variables": {"acct": acct, "f": f}},
                    headers={"Authorization": "Bearer " + tok})
    if j.get("errors"):
        raise RuntimeError("; ".join(x.get("message", "") for x in j["errors"]))
    rows = j["data"]["viewer"]["accounts"][0].get("days") or []
    return merge_visits(load_json(os.path.join(DATA_DIR, "latest", "visits.json")) or {},
                        [(x["dimensions"]["date"], int(x.get("count") or 0)) for x in rows],
                        now.date(), now_tw().strftime("%Y-%m-%d %H:%M"))


def merge_visits(old, rows, today, stamp, keep_days=10):
    days = dict(old.get("days") or {})
    base = int(old.get("base") or 0)
    for d, c in rows:
        days[d] = max(int(days.get(d) or 0), c)  # 取樣數字偶爾會小幅變動，只增不減
    cut = (today - timedelta(days=keep_days)).isoformat()
    for d in sorted(days):
        if d < cut:
            base += days.pop(d)
    since = old.get("since") or (min(days) if days else today.isoformat())
    return {"total": base + sum(days.values()), "base": base, "days": days, "since": since, "updated": stamp}


# ------------------------------------------------------------- 近期假日熱門活動 ----
EVENTS_ZIP = "https://media.taiwan.net.tw/XMLReleaseAll_public/v2.0/Zh_tw/Event-json.zip"  # 觀光署 活動－觀光資訊資料庫（OGDL 第 1 版）


def fetch_events():
    """近期國內外假日熱門活動：國內取觀光署活動資料庫中 30 天內開始或進行中、為期 60 天以內的活動；
    國外取 config/events_world.json 人工整理（官方日期、官方連結）。合計 10 個。"""
    import zipfile
    from util import config, now_tw
    today = now_tw().date()
    t, lim = today.isoformat(), (today + timedelta(days=30)).isoformat()
    dom = []
    try:
        import json
        from util import UA
        with urllib.request.urlopen(urllib.request.Request(EVENTS_ZIP, headers={"User-Agent": UA}), timeout=120) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        j = json.loads(z.read("EventList.json").decode("utf-8-sig", "ignore"))
        rows = j.get("Events") if isinstance(j, dict) else j
        if not isinstance(rows, list):
            rows = next((v for v in (j.values() if isinstance(j, dict) else []) if isinstance(v, list)), [])
        for x in rows:
            s0, e0 = str(x.get("StartDateTime") or "")[:10], str(x.get("EndDateTime") or "")[:10]
            if not (s0 and e0) or e0 < t or s0 > lim or x.get("EventStatus") not in (None, "", "EventScheduled"):
                continue
            try:
                days = (datetime.fromisoformat(e0) - datetime.fromisoformat(s0)).days
            except ValueError:
                continue
            if days > 60:  # 長期展覽、全年優惠不算「近期活動」
                continue
            name = (x.get("EventName") or "").strip()
            city = ((x.get("PostalAddress") or {}).get("City") or "").strip()
            web = (x.get("WebsiteURL") or "").strip()
            dom.append({"name": name, "place": city, "start": s0, "end": e0, "intl": False,
                        "desc": " ".join(str(x.get("Description") or "").split())[:70],
                        "url": web if web.startswith("https://") else "https://www.google.com/search?q=" + quote(name + " " + city),
                        "official": web.startswith("https://")})
    except Exception as ex:  # noqa: BLE001
        print("[fetch] events domestic failed: %s" % ex)
    # 依開始日接近今天排序（進行中、即將開始的優先），同名只留一筆
    seen, dom2 = set(), []
    for x in sorted(dom, key=lambda x: (max(x["start"], t), x["end"])):
        if x["name"] and x["name"] not in seen:
            seen.add(x["name"])
            dom2.append(x)
    lim2 = (today + timedelta(days=75)).isoformat()
    intl = [dict(x, intl=True, official=True) for x in (config("events_world.json") or {}).get("items", [])
            if x.get("end", "") >= t and x.get("start", "") <= lim2 and str(x.get("url", "")).startswith("https://")]
    intl.sort(key=lambda x: (max(x["start"], t), x["end"]))
    n_int = min(len(intl), 4)
    items = dom2[:10 - n_int] + intl[:n_int]
    items = items[:10]
    if not items:
        return None
    for i, x in enumerate(items):
        x["rank"] = i + 1
    return {"date": t, "items": items}


ALL = {
    "trends": fetch_wiki_trends,
    "events": fetch_events,
    "rankings": fetch_rankings,
    "news": fetch_news,
    "presale": fetch_presale,
    "jobs": fetch_jobs,
    "stocks": fetch_stock_screen,
    "etf": fetch_etf,
    "mops": fetch_mops_news,
    "fx": fetch_fx,
    "music": fetch_music,
    "books": fetch_books,
    "movies": fetch_movies,
    "apps": fetch_apps_podcasts,
    "youtube": fetch_youtube,
    "drama": fetch_drama,
    "spots": fetch_travel_spots,
    "lifestyle": fetch_lifestyle_videos,
    "visits": fetch_visits,
}
