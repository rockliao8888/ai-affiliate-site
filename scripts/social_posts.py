"""每天把排行整理成可以直接貼到 Threads（與 Facebook、IG、LINE 社群）的貼文。

- 每則 ≤ 500 字（Threads 上限），附網站對應頁面連結與 1 個主題標籤（Threads 每則只會連結一個標籤）。
- 結果存 data/latest/social.json，供每日 Email 報表與 /share.html 複製使用。
- 只用網站已整理的公開排行資料；不自動發文、不收集讀者資料。
"""
from datetime import date

LIMIT = 500


def _clip(lines, tail):
    """把條列塞進字數上限內（超過就少列幾名）。"""
    while lines:
        text = "\n".join(lines + [""] + tail)
        if len(text) <= LIMIT:
            return text
        lines = lines[:-1]
    return "\n".join(tail)[:LIMIT]


def _short(t, n=34):
    """清理標題：拿掉 #標籤（避免貼到 Threads 變成連結）、' - Topic'，過長加 …"""
    import re
    t = re.sub(r"\s*#\S+", "", t or "").replace(" - Topic", "").strip(" ｜|")
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def _num(i):
    return ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"][i]


def _link(base, path, tag):
    return "%s/%s?utm_source=threads" % (base.rstrip("/"), path)


def compose(site, d, deals, today):
    base = site["base_url"]
    md = "%d/%d" % (today.month, today.day)
    posts = []

    def add(key, title, head, items, fmt, path, tag, n=5, note=None):
        items = [x for x in (items or []) if x.get("name")][:n]
        if not items:
            return
        lines = [head, ""] + ["%s %s" % (_num(i), fmt(x)) for i, x in enumerate(items)]
        tail = ([note] if note else []) + ["完整排行 👉 " + _link(base, path, key), "#" + tag]
        posts.append({"key": key, "title": title, "text": _clip(lines, tail)})

    yt = d.get("youtube") or {}
    add("youtube", "YouTube 發燒影片", "🔥 %s 台灣 YouTube 發燒影片 Top 5" % md, yt.get("videos"),
        lambda x: "%s｜%s" % (_short(x["name"]), _short(x.get("artist"), 16)), "top10.html", "YouTube發燒影片")
    add("mv", "熱門音樂影片", "🎵 %s YouTube 熱門音樂影片 Top 5" % md, yt.get("music"),
        lambda x: "%s｜%s" % (_short(x["name"]), _short(x.get("artist"), 16)), "top10.html", "熱門音樂")
    m = d.get("music") or {}
    add("zh", "熱門歌曲", "🎧 本週 Apple Music 台灣熱門歌曲 Top 5", m.get("zh"),
        lambda x: "%s - %s" % (_short(x["name"]), _short(x.get("artist"), 16)), "music.html", "熱門歌曲")
    add("movies", "熱門電影", "🎬 %s 台灣 Apple TV 熱門電影 Top 5" % md, (d.get("movies") or {}).get("items"),
        lambda x: _short(x["name"]), "movies.html", "熱門電影", note="（附預告片與租借資訊）")
    dr = d.get("drama") or {}
    add("drama", "Netflix 追劇", "📺 Netflix 台灣本週追劇 Top 5", dr.get("items"),
        lambda x: _short(x["name"]), "top10.html", "Netflix")
    ls = d.get("lifestyle") or {}
    add("food", "美食影片", "🍜 %s 最受歡迎美食影片 Top 5" % md, ls.get("food"),
        lambda x: "%s｜%s" % (_short(x["name"]), _short(x.get("artist"), 16)), "popular.html", "美食")
    add("travel", "旅遊影片", "✈️ %s 最受歡迎旅遊影片 Top 5" % md, ls.get("travel"),
        lambda x: "%s｜%s" % (_short(x["name"]), _short(x.get("artist"), 16)), "popular.html", "旅遊")

    # 優惠：進行中、依結束日排序
    t = today.isoformat()
    live = sorted([x for x in deals if x.get("title") and (not x.get("start") or x["start"] <= t)
                   and x.get("end") and x["end"] >= t], key=lambda x: x["end"])[:6]
    if live:
        def left(x):
            n = (date.fromisoformat(x["end"]) - today).days
            return "今天最後一天" if n <= 0 else "剩 %d 天" % n
        lines = ["🎁 %s 週年慶・特惠倒數" % md, ""] + ["⏰ %s（%s，到 %s）" % (x["title"], left(x), x["end"][5:].replace("-", "/"))
                                                    for x in live]
        posts.append({"key": "deals", "title": "週年慶・特惠倒數", "text": _clip(
            lines, ["活動以各商家官方公告為準", "全部檔期 👉 " + _link(base, "deals.html", "deals"), "#週年慶"])})
    return posts
