"""主流程：抓資料 → AI 撰文 → 產生靜態網站 → 社群推廣。

用法：
  python scripts/build.py                 # 全部（抓資料 + AI + 建置）
  python scripts/build.py --articles 0    # 不寫新文章（只更新排行）
  python scripts/build.py --no-fetch      # 用既有快照重建頁面
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import sys
from html import escape as e

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ai  # noqa: E402
import deals as deals_mod  # noqa: E402
import calendar_auto  # noqa: E402
import fetchers  # noqa: E402
import lastmod  # noqa: E402
import render as R  # noqa: E402
import social  # noqa: E402
import social_posts  # noqa: E402
import shopee_aff  # noqa: E402
from util import DATA_DIR, PUBLIC_DIR, config, load_json, now_tw, save_json, write_text  # noqa: E402

LATEST = os.path.join(DATA_DIR, "latest")
POSTS = os.path.join(DATA_DIR, "posts")


def gather(do_fetch):
    data = {}
    for key, fn in fetchers.ALL.items():
        path = os.path.join(LATEST, key + ".json")
        val = None
        if do_fetch:
            try:
                val = fn()
                print("[fetch] %-7s ok" % key if val else "[fetch] %-7s empty" % key)
            except Exception as ex:  # noqa: BLE001
                print("[fetch] %-7s FAILED: %s" % (key, ex))
        if val and key == "stocks":
            old = load_json(path) or {}
            if str(val.get("date", "")) < str(old.get("date", "")):
                print("[fetch] stocks 取得的資料 %s 比快照 %s 舊，保留快照" % (val.get("date"), old.get("date")))
                val = None
        if val:
            save_json(path, val)
        else:
            val = load_json(path)
            if do_fetch and val:
                data["_stale_" + key] = True
        data[key] = val
    return data


def get_brief(site, d):
    path = os.path.join(LATEST, "brief.json")
    old = load_json(path)
    stamp = "%s|%s" % ((d.get("stocks") or {}).get("date"), (d.get("etf") or {}).get("updated", "")[:8])
    if old and old.get("_stamp") == stamp:
        return old  # 資料沒變就不重複花 AI 費用
    new = ai.market_brief(site["name"], d.get("stocks"), d.get("etf"), d.get("fx"))
    if new:
        new["_stamp"] = stamp
        save_json(path, new)
        print("[ai] market brief updated")
        return new
    return old


ARTICLES = os.path.join(os.path.dirname(DATA_DIR), "articles")
CAT_LABELS = {"finance": "理財", "health": "健康小百科", "culture": "生活文藝"}


def parse_markdown_post(path):
    """讀取 articles/ 裡手寫的 Markdown 文章（格式見 articles/README.md）。格式錯誤回傳 None。"""
    with open(path, encoding="utf-8-sig") as f:
        text = f.read().replace("\r\n", "\n")
    meta, body = {}, text
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip().strip('"').strip("'")
        body = m.group(2)
    name = os.path.splitext(os.path.basename(path))[0]
    if name.lower() == "readme" or meta.get("draft", "").lower() in ("true", "yes", "1"):
        return None
    # blocks 依原稿順序記錄段落與條列，網站照這個順序顯示（以前條列一律被移到該節最後，編號清單還會被併成一段）
    sections, cur, para = [], {"heading": "", "paragraphs": [], "tips": [], "blocks": []}, []
    ol_item = re.compile(r"^\d+[.)]\s+(.*)$")

    def flush():
        if para:
            text = " ".join(para)
            cur["paragraphs"].append(text)
            cur["blocks"].append(["p", text])
            del para[:]

    def add_item(kind, text):
        flush()
        if cur["blocks"] and cur["blocks"][-1][0] == kind:
            cur["blocks"][-1][1].append(text)
        else:
            cur["blocks"].append([kind, [text]])

    def close_section():
        flush()
        if cur["paragraphs"] or cur["tips"] or cur["heading"] or cur["blocks"]:
            # 順序和舊版顯示方式相同（只有段落，或唯一一個條列在最後）就不存 blocks，避免沒變的文章更新日期被改掉
            kinds = [b[0] for b in cur["blocks"]]
            if "ol" not in kinds and (kinds.count("ul") == 0 or (kinds.count("ul") == 1 and kinds[-1] == "ul")):
                del cur["blocks"]
            sections.append(cur)

    for raw in body.split("\n"):
        line = raw.strip()
        if line.startswith("# ") and not meta.get("title"):
            meta["title"] = line[2:].strip()
        elif line.startswith("## "):
            close_section()
            cur = {"heading": line[3:].strip(), "paragraphs": [], "tips": [], "blocks": []}
        elif line.startswith(("- ", "* ")):
            cur["tips"].append(line[2:].strip())
            add_item("ul", line[2:].strip())
        elif ol_item.match(line):
            add_item("ol", ol_item.match(line).group(1).strip())
        elif not line:
            flush()
        elif not line.startswith("# "):
            para.append(line)
    close_section()
    title = meta.get("title")
    if not title or not sections:
        print("[posts] skipped (missing title or content):", os.path.basename(path))
        return None
    dm = re.match(r"(\d{4}-\d{2}-\d{2})-?(.*)$", name)
    date = meta.get("date") or (dm.group(1) if dm else now_tw().strftime("%Y-%m-%d"))
    slug = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")
    if not slug or slug != name.lower() or slug == re.sub(r"[^0-9-]", "", slug):
        slug = "%s-%s" % (date.replace("-", ""), hashlib.md5(name.encode("utf-8")).hexdigest()[:6])
    cat = meta.get("category", "culture").lower()
    first = next((x for s in sections for x in s["paragraphs"] if not x.startswith("![")), "")
    excerpt = meta.get("excerpt") or (first[:80] + ("…" if len(first) > 80 else ""))
    excerpt = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", excerpt).replace("**", "")
    return {"title": title, "slug": slug, "date": date, "created": date, "cat": cat,
            "label": meta.get("label") or CAT_LABELS.get(cat, "專欄"), "excerpt": excerpt, "sections": sections,
            "product_ids": [x.strip() for x in meta.get("products", "").split(",") if x.strip()], "manual": True}


def load_posts():
    posts = [load_json(p) for p in glob.glob(os.path.join(POSTS, "*.json"))]
    posts += [parse_markdown_post(p) for p in sorted(glob.glob(os.path.join(ARTICLES, "*.md")))]
    posts = [p for p in posts if p and p.get("sections")]
    posts.sort(key=lambda p: (p["date"], p.get("created", "")), reverse=True)
    return posts


def topic_context(cat, d):
    if cat == "finance":
        return {"stock_screen": (d.get("stocks") or {}).get("picks", [])[:8],
                "etf_premium": (d.get("etf") or {}).get("top_premium", [])[:5],
                "fx": (d.get("fx") or {}).get("rates", [])}
    if cat == "health":
        return {}
    return {"songs_tw": [(x["name"], x["artist"]) for x in (d.get("music") or {}).get("zh", [])[:10]],
            "songs_us": [(x["name"], x["artist"]) for x in (d.get("music") or {}).get("en", [])[:10]],
            "books": [x["name"] for x in (d.get("books") or {}).get("items", [])[:10]],
            "movies": [x["name"] for x in (d.get("movies") or {}).get("items", [])[:10]],
            "podcasts": [x["name"] for x in (d.get("apps") or {}).get("podcasts", [])[:10]]}


CAT_TAGS = {"finance": {"finance", "etf", "stock", "fx", "book"},
            "health": {"health", "sleep", "fitness", "gut"},
            "culture": {"culture", "music", "movie", "book", "podcast"}}


def write_articles(site, d, products, posts, n):
    topics = site.get("topics", [])
    if not topics or n <= 0:
        return []
    today = now_tw()
    recent = [p["title"] for p in posts]
    used = {p.get("idea") for p in posts[:60]}
    created = []
    for i in range(n):
        t = topics[(today.timetuple().tm_yday * n + i) % len(topics)]
        ideas = [x for x in t["ideas"] if x not in used] or t["ideas"]
        idea = ideas[(today.toordinal() + i) % len(ideas)]
        prods = [p for p in products if CAT_TAGS.get(t["cat"], set()) & set(p.get("tags", []))]
        art = ai.write_article(site["name"], idea, topic_context(t["cat"], d), prods, recent)
        if not art:
            print("[ai] article skipped:", idea)
            continue
        slug = re.sub(r"[^a-z0-9-]+", "-", art["slug"].lower()).strip("-")[:60] or "post"
        slug = "%s-%s" % (today.strftime("%Y%m%d"), slug)
        valid_ids = {p["id"] for p in prods}
        art.update({"slug": slug, "date": today.strftime("%Y-%m-%d"), "created": today.isoformat(),
                    "cat": t["cat"], "label": t["label"], "idea": idea,
                    "product_ids": [x for x in art.get("product_ids", []) if x in valid_ids]})
        save_json(os.path.join(POSTS, slug + ".json"), art)
        used.add(idea)
        recent.insert(0, art["title"])
        created.append(art)
        print("[ai] article:", art["title"])
    return created


def page_dates(ctx, urls, pages, posts):
    """各頁的最後更新日：內容和上次建置相同就沿用舊日期（紀錄在 data/latest/lastmod.json）。"""
    path = os.path.join(LATEST, "lastmod.json")
    src, first = {}, {}
    by_url = {"blog/%s.html" % p["slug"]: p for p in posts}
    for u in urls:
        if u in by_url:  # 文章看原稿，不受版面調整影響；第一次出現時用發布日期
            p = by_url[u]
            src[u] = json.dumps([p["title"], p["excerpt"], p["sections"]], ensure_ascii=False, sort_keys=True)
            first[u] = p["date"]
        elif u in pages:
            src[u] = pages[u]
        else:  # 小遊戲
            with open(os.path.join(PUBLIC_DIR, u), encoding="utf-8") as f:
                src[u] = f.read()
    rec = lastmod.update(load_json(path), src, ctx.now.strftime("%Y-%m-%d"), first)
    save_json(path, rec)
    return {u: r["date"] for u, r in rec.items()}


def write_feeds(ctx, posts, pages):
    base = ctx.site["base_url"].rstrip("/")
    # support.html 只有聯盟商品，設為 noindex，不放進 sitemap
    urls = [h for h, _ in R.NAV if h != "support.html"] + ["jobs.html", "about.html", "privacy.html"] + [g[0] for g in R.GAMES] + ["blog/%s.html" % p["slug"] for p in posts]
    urls = list(dict.fromkeys(urls))  # 去除重複網址（例如 blog/ 出現兩次）
    dates = page_dates(ctx, urls, pages, posts)
    write_text(os.path.join(PUBLIC_DIR, "sitemap.xml"),
               '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>'
               % "".join("<url><loc>%s</loc><lastmod>%s</lastmod></url>" % (e(R.page_url(ctx.site, u)), dates[u]) for u in urls))
    write_text(os.path.join(PUBLIC_DIR, "robots.txt"), "User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % base)
    items = "".join("<item><title>%s</title><link>%s/blog/%s.html</link><guid>%s/blog/%s.html</guid><description>%s</description><pubDate>%s</pubDate></item>"
                    % (e(p["title"]), base, p["slug"], base, p["slug"], e(p["excerpt"]), e(p["date"])) for p in posts[:30])
    write_text(os.path.join(PUBLIC_DIR, "rss.xml"),
               '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>%s</title><link>%s</link><description>%s</description>%s</channel></rss>'
               % (e(R.site_brand(ctx.site)), base + "/", e(ctx.site["tagline"]), items))


def write_maintenance(site):
    """暫停服務期間只產生公告頁；舊網址由 404.html 顯示同一份公告。內容都留在 repo，關閉 maintenance 即可恢復。"""
    shutil.rmtree(PUBLIC_DIR, ignore_errors=True)
    mail = e(site.get("contact_email") or "")
    html = """<!doctype html><html lang="zh-Hant-TW"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>暫停服務｜%s</title><style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#f4f7fb;color:#1f2937;font-family:system-ui,"Noto Sans TC",sans-serif;line-height:1.8}
main{max-width:520px;margin:20px;padding:32px;background:#fff;border:1px solid #e5e7eb;border-radius:18px}h1{margin:0 0 12px;font-size:24px;color:#0f766e}a{color:#0f766e}</style></head>
<body><main><h1>網站暫停服務</h1><p>%s目前暫停更新，正在檢視與調整網站內容。造成不便，敬請見諒。</p>%s</main></body></html>""" % (
        e(site["name"]), e(site["name"]), ('<p>聯絡信箱：<a href="mailto:%s">%s</a></p>' % (mail, mail)) if mail else "")
    for name in ("index.html", "404.html"):
        write_text(os.path.join(PUBLIC_DIR, name), html)
    write_text(os.path.join(PUBLIC_DIR, ".nojekyll"), "")
    if site.get("custom_domain"):
        write_text(os.path.join(PUBLIC_DIR, "CNAME"), site["custom_domain"] + "\n")
    print("[build] maintenance page -> %s" % PUBLIC_DIR)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--articles", type=int, default=None)
    args = ap.parse_args()

    site = config("site.json")
    if site.get("maintenance"):  # 暫停服務：只發布公告頁，不抓資料、不放廣告與統計
        write_maintenance(site)
        return
    # 手動填的聯盟商品＋蝦皮聯盟 Open API 每天自動抓的商品（有設定金鑰才會抓）
    products = config("affiliates.json").get("products", []) + (shopee_aff.fetch() if not args.no_fetch else
                                                                 (load_json(shopee_aff.CACHE) or {}).get("products", []))
    d = gather(not args.no_fetch)
    if not site.get("third_party_images", False):  # 封面、海報、影片縮圖預設不顯示，降低著作權風險
        R.drop_third_party_images(d)
    if site.get("ai_market_brief", True):
        brief = get_brief(site, d) if (d.get("stocks") or d.get("etf")) else None
    else:  # 關閉 AI 市場摘要以節省費用，沿用最後一次的摘要（若有）
        brief = load_json(os.path.join(LATEST, "brief.json"))
    posts = load_posts()
    n = site.get("articles_per_run", 1) if args.articles is None else args.articles
    new_posts = write_articles(site, d, products, posts, n)
    posts = load_posts()

    deals = deals_mod.refresh(site, now_tw(), site.get("deals_search_model") or ai.MODEL, do_network=not args.no_fetch)
    # 人工整理的百貨週年慶、量販與電商檔期（config/sales_calendar.json），和自動搜尋到的優惠合併顯示
    # 自動解讀官網活動期間、推估明年週年慶、產生固定購物節（scripts/calendar_auto.py，不使用付費 AI）
    calendar = calendar_auto.build((config("sales_calendar.json") or {}).get("items", []), now_tw().date(),
                                   do_network=not args.no_fetch)
    # 蝦皮聯盟條款 5.4(j)：網站不得放抽獎、機會中獎活動，自動搜尋到的這類優惠一律不顯示
    def _no_lottery(xs):
        return [x for x in xs if not any(k in json.dumps(x, ensure_ascii=False) for k in ("抽獎", "中獎", "摸彩", "抽大獎"))]
    deals, calendar = _no_lottery(list(deals)), _no_lottery(calendar)
    ctx = R.Ctx(site, products, now_tw(), list(deals) + calendar)
    ctx.calendar = calendar
    ctx.visits = d.get("visits")
    ctx.news = d.get("news")
    ctx.anime = (config("anime.json") or {}).get("items", [])
    ctx.quotes = config("daily_quotes.json") or {}
    ctx.guides = config("page_guides.json") or {}
    ctx.weekly = R.weekly_notes(config("weekly_notes.json"), now_tw().date())
    ctx.health_links = deals_mod.health_links(now_tw(), do_network=not args.no_fetch)
    # 每日社群貼文（Threads 等）：存 data/latest/social.json 給報表用，並產生 share.html 方便手機複製
    sposts = social_posts.compose(site, d, ctx.deals, now_tw().date())
    save_json(os.path.join(LATEST, "social.json"), {"date": now_tw().strftime("%Y-%m-%d"), "posts": sposts})
    pages = {
        "share.html": R.share_page(ctx, sposts),
        "support.html": R.support_page(ctx),
        "games.html": R.games_page(ctx),
        "index.html": R.home_page(ctx, d, brief, posts),
        "stocks.html": R.stocks_page(ctx, d, brief),
        "etf.html": R.etf_page(ctx, d, brief),
        "capex.html": R.capex_page(ctx),
        "fx.html": R.fx_page(ctx, d),
        "music.html": R.music_page(ctx, d),
        "books.html": R.books_page(ctx, d),
        "movies.html": R.movies_page(ctx, d),
        "top10.html": R.top10_page(ctx, d),
        "deals.html": R.deals_page(ctx),
        "popular.html": R.popular_page(ctx, d),
        "seasons.html": R.seasons_page(ctx),
        "rankings.html": R.rankings_page(ctx, d),
        "jobs.html": R.jobs_page(ctx, d),
        "apps.html": R.apps_page(ctx, d),
        "health.html": R.health_page(ctx, posts),
        "blog/index.html": R.blog_index(ctx, posts),
        "about.html": R.about_page(ctx),
        "privacy.html": R.privacy_page(ctx),
        "search.html": R.search_page(ctx, d),
        "trends.html": R.trends_page(ctx, d, posts),
    }
    for p in posts:
        pages["blog/%s.html" % p["slug"]] = R.article_page(ctx, p)
    for path, html in pages.items():
        write_text(os.path.join(PUBLIC_DIR, path), html)
    write_text(os.path.join(PUBLIC_DIR, "assets", "style.css"), R.CSS)
    write_text(os.path.join(PUBLIC_DIR, "search.json"),
               json.dumps(R.search_index(ctx, d, posts), ensure_ascii=False, separators=(",", ":")))
    write_text(os.path.join(PUBLIC_DIR, ".nojekyll"), "")
    games_src = os.path.join(os.path.dirname(DATA_DIR), "games")  # 原創小遊戲（單檔 HTML）→ /games/
    if os.path.isdir(games_src):
        shutil.copytree(games_src, os.path.join(PUBLIC_DIR, "games"), dirs_exist_ok=True)
    img_src = os.path.join(ARTICLES, "images")  # 手寫文章用的圖片 → /images/
    if os.path.isdir(img_src):
        shutil.copytree(img_src, os.path.join(PUBLIC_DIR, "images"), dirs_exist_ok=True)
    if site.get("custom_domain"):  # GitHub Pages 自訂網域
        write_text(os.path.join(PUBLIC_DIR, "CNAME"), site["custom_domain"] + "\n")
    pub = (site.get("adsense_client") or "").strip()
    if pub:  # AdSense 要求網站根目錄有 ads.txt，聲明本站授權的廣告賣方
        pub = pub[3:] if pub.startswith("ca-") else pub
        write_text(os.path.join(PUBLIC_DIR, "ads.txt"), "google.com, %s, DIRECT, f08c47fec0942fa0\n" % pub)
    write_feeds(ctx, posts, pages)
    print("[build] %d pages -> %s" % (len(pages), PUBLIC_DIR))

    base = site["base_url"].rstrip("/")
    for p in new_posts:
        sent = social.announce(p.get("social_post") or p["title"], "%s/blog/%s.html" % (base, p["slug"]))
        if sent:
            print("[social] posted to", ", ".join(sent))


if __name__ == "__main__":
    main()
