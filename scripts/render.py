"""HTML 版型與各頁面產生（純字串模板，無外部相依）。"""
import datetime
import hashlib
import json
import re
from html import escape as e
from urllib.parse import quote

from util import config, tv_movie_url

NAV = [("index.html", "首頁"), ("trends.html", "熱門話題"), ("stocks.html", "潛力觀察股"), ("etf.html", "ETF 折溢價"),
       ("capex.html", "資本支出排行"), ("fx.html", "匯率"), ("music.html", "音樂榜"), ("books.html", "電子書"),
       ("movies.html", "電影榜"), ("top10.html", "10大熱門"), ("popular.html", "美食運動旅遊"), ("rankings.html", "人氣排行"), ("deals.html", "優惠活動"), ("apps.html", "App/Podcast"),
       ("seasons.html", "季節賞景"), ("health.html", "健康小百科"), ("games.html", "小遊戲"), ("blog/index.html", "專欄"), ("support.html", "支持本站")]

CSS = """
:root{--bg:#f6f7fb;--card:#fff;--ink:#1d2433;--mute:#667085;--line:#e6e8ef;--brand:#0f766e;--brand2:#e0f2f1;--up:#d92d20;--down:#039855;--warn:#fff7e6}
@media (prefers-color-scheme:dark){:root{--bg:#0f1419;--card:#171d25;--ink:#e6e9ef;--mute:#98a2b3;--line:#283040;--brand:#2dd4bf;--brand2:#12302d;--warn:#2b2414}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 -apple-system,"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif}
a{color:var(--brand);text-decoration:none}a:hover{text-decoration:underline}
header{background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
.wrap{max-width:1120px;margin:0 auto;padding:0 16px}
.top{display:flex;align-items:center;gap:16px;padding:10px 0;flex-wrap:wrap}
.logo{font-weight:800;font-size:20px;color:var(--ink)}.logo span{color:var(--brand)}

.hs{margin-left:auto;font-size:14px;color:var(--mute);padding:4px 12px;border:1px solid var(--line);border-radius:999px}.hs:hover{text-decoration:none;color:var(--brand)}
nav{display:flex;gap:4px;overflow-x:auto;padding-bottom:8px;scrollbar-width:none}
nav a{white-space:nowrap;padding:4px 10px;border-radius:999px;color:var(--mute);font-size:14px}
nav a.on,nav a:hover{background:var(--brand2);color:var(--brand);text-decoration:none}
main{padding:20px 0 40px}h1{font-size:26px;margin:4px 0 6px}h2{font-size:20px;margin:28px 0 10px}
.sub{color:var(--mute);font-size:14px;margin:0 0 16px}
.grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px}
.card h3{margin:0 0 8px;font-size:17px}
.layout{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:20px}@media(max-width:900px){.layout{grid-template-columns:minmax(0,1fr)}}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{padding:8px 6px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}th{color:var(--mute);font-weight:600}
.tbl{overflow-x:auto}.up{color:var(--up)}.down{color:var(--down)}
.rank{list-style:none;padding:0;margin:0}.rank li{display:flex;gap:12px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line)}
.rank b{width:28px;text-align:center;color:var(--brand);font-size:18px}.rank img{width:56px;height:56px;border-radius:8px;object-fit:cover;background:var(--line)}.pic{display:flex;align-items:center;justify-content:center;flex:none;width:56px;height:56px;border-radius:8px;background:var(--brand2);font-style:normal;font-size:26px;line-height:1}
.rank .t{flex:1;min-width:0}.rank .t div{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.rank small{color:var(--mute)}
.btn{display:inline-block;background:var(--brand);color:#fff;padding:6px 14px;border-radius:8px;font-size:14px;font-weight:600}
@media (prefers-color-scheme:dark){.btn{color:#062b27}}.btn:hover{text-decoration:none;opacity:.9}
.aff{border:1px dashed var(--brand);background:var(--brand2)}.aff.hasimg{display:grid;grid-template-columns:96px 1fr;gap:0 14px;align-items:start}.aff.hasimg .tag{grid-column:1/-1;justify-self:start;margin-bottom:8px}.affimg img{width:96px;height:96px;object-fit:cover;border-radius:12px;background:#fff;display:block}.aff p{margin:4px 0 10px;font-size:14px;color:var(--mute)}
.tag{font-size:12px;color:var(--mute);border:1px solid var(--line);padding:1px 8px;border-radius:999px}
.note{background:var(--warn);border-radius:10px;padding:10px 14px;font-size:13px;color:var(--mute);margin:16px 0}
.ad{margin:0}.ad:has(ins[data-ad-status="filled"]){margin:16px 0}ins.adsbygoogle[data-ad-status="unfilled"]{display:none!important}.mini{font-size:13px;color:var(--mute)}
.visits{position:fixed;right:10px;bottom:10px;z-index:50;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:3px 10px;font-size:12px;color:var(--mute);box-shadow:0 1px 4px rgba(0,0,0,.08);pointer-events:auto}.visits b{color:var(--ink)}
footer{border-top:1px solid var(--line);padding:24px 0 48px;color:var(--mute);font-size:13px;background:var(--card)}
article p{margin:0 0 14px}article ul,article ol{padding-left:20px}.tabs a{margin-right:12px}
.hotchips{max-width:760px;margin:-10px auto 16px;font-size:13px;color:var(--mute);display:flex;flex-wrap:wrap;gap:6px;justify-content:center;align-items:center}
.hotchips a{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:2px 10px;color:var(--ink)}
.hot{list-style:none;padding:0;margin:0;display:grid;gap:2px 18px}
.hot li{padding:4px 0;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.hot a{color:var(--ink)}
.hot b{display:inline-flex;width:22px;height:22px;border:2px solid var(--ink);border-radius:6px;align-items:center;justify-content:center;font-size:12px;margin-right:10px;vertical-align:1px}
.rise{color:#7c3aed;font-weight:700;margin-left:6px}@media (prefers-color-scheme:dark){.rise{color:#a78bfa}}
.faq a{display:flex;gap:8px;align-items:flex-start;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:8px 14px;margin:0 0 8px;color:var(--ink);font-size:14px;line-height:1.5}
.faq a:hover{border-color:var(--brand);text-decoration:none}
.cc{font-size:12px;color:var(--mute)}
"""


class Ctx(object):
    def __init__(self, site, products, now, deals=None):
        # 還沒換成真實推廣連結的範例商品（example.com）不顯示，避免出現無效連結與未經查證的優惠說明
        products = [p for p in products if p.get("url", "").startswith("https://") and "example.com" not in p.get("url", "")]
        self.site, self.products, self.now = site, products, now
        self.deals = deals or []
        self.anime = []
        self.health_links = []
        self.quotes = {}
        self.guides = {}
        self.visits = None
        self.aff = site.get("affiliate", {})

    # ---- 聯盟連結 ----
    def apple(self, url):
        tok = self.aff.get("apple_token")
        if not url or not tok:
            return url
        return url + ("&" if "?" in url else "?") + "at=" + quote(tok)

    def book(self, title):
        return self.aff.get("books_link_template", "").replace("{q}", quote(title or ""))

    def shop(self, q):
        return self.aff.get("shop_link_template", "").replace("{q}", quote(q or ""))

    def amazon(self, q):
        tag = self.aff.get("amazon_tag")
        return "https://www.amazon.com/s?k=%s&tag=%s" % (quote(q), quote(tag)) if tag else None

    def pick_products(self, page, n=2, ids=None, exclude=(), allow=None):
        prods = [p for p in self.products if allow is None or shop_kind(p.get("url")) in allow]
        if ids:
            pool = [p for p in prods if p["id"] in ids]
        else:
            pool = [p for p in prods if page in p.get("pages", []) and p["id"] not in exclude] \
                or [p for p in prods if p["id"] not in exclude]
        # 依日期輪播，讓每天推薦組合不同
        seed = int(hashlib.md5((page + self.now.strftime("%Y%m%d")).encode()).hexdigest(), 16)
        if pool:
            k = seed % len(pool)
            pool = pool[k:] + pool[:k]
        return pool[:n]


# ── 蝦皮聯盟條款 5.2(d)：放蝦皮推廣連結的內容，不得同時有導向其他電商平台的連結 ──
# 每個商品區塊先準備「蝦皮版」與「其他平台版」兩種，page() 依該頁內容只留下一種：
# 頁面本身有 momo、PChome、博客來、全聯等連結（排行、優惠）→ 只留其他平台版，不放蝦皮；否則只留蝦皮版。
OTHER_SHOPS = ("momoshop.com.tw", "pchome.com.tw", "ibestfun.net", "buyforfun.biz", "books.com.tw", "pxmart.com.tw",
               "carrefour.com.tw", "costco.com.tw", "rt-mart.com.tw", "tw.buy.yahoo.com", "tw.bid.yahoo.com", "coupang.com",
               "ruten.com.tw", "rakuten.com.tw", "etmall.com.tw", "friday.tw", "eslite.com", "kobo.com", "readmoo.com",
               "amazon.", "sogo.com.tw", "skm.com.tw", "shopping.friday", "watsons.com.tw", "cosmed.com.tw", "pcone.com.tw", "iherb.com",
               "kkday.com", "klook.com", "booking.com", "agoda.com", "trip.com", "hotels.com", "expedia.")
SHOPEE_AFF = ("s.shopee.tw", "shope.ee", "shopee.tw/universal-link", "affiliate.shopee")


def shop_kind(url):
    """s＝蝦皮推廣連結、o＝其他電商平台、n＝都不是（券商、串流…）。"""
    u = (url or "").lower()
    if "shopee" in u or "shope.ee" in u:
        return "s"
    return "o" if any(d in u for d in OTHER_SHOPS) else "n"


def shop_variants(make_s, make_o):
    """make_s/make_o 分別產生只含蝦皮／只含其他平台商品的 HTML；兩者相同就不用標記。"""
    a, b = make_s(), make_o()
    return a if a == b else "<!--V:s-->%s<!--/V--><!--V:o-->%s<!--/V-->" % (a, b)


def _href_kinds(html):
    import re as _re
    ks = set()
    for u in _re.findall(r'href="(https?://[^"]+)"', html):
        k = shop_kind(u)
        if k == "s" and not any(x in u.lower() for x in SHOPEE_AFF):
            continue  # 蝦皮首頁等一般連結不是推廣連結
        ks.add(k)
    return ks


def apply_shop_rule(html, path=""):
    """依頁面內容決定只留蝦皮版或其他平台版，最後再檢查一次沒有混放。"""
    import re as _re
    plain = _re.sub(r"<!--V:[so]-->.*?<!--/V-->", "", html, flags=_re.S)
    mode = "o" if "o" in _href_kinds(plain) else "s"
    drop = "o" if mode == "s" else "s"
    html = _re.sub(r"<!--V:%s-->.*?<!--/V-->" % drop, "", html, flags=_re.S)
    html = _re.sub(r"<!--V:[so]-->|<!--/V-->", "", html)
    ks = _href_kinds(html)
    if "s" in ks and "o" in ks:
        print("[警告] %s 同時有蝦皮推廣連結與其他電商連結，請檢查（蝦皮聯盟條款 5.2(d)）" % path)
    return html


def aff_box(ctx, page, n=2, ids=None, exclude=()):
    return shop_variants(lambda: _aff_cards(ctx, page, n, ids, exclude, {"s", "n"}),
                         lambda: _aff_cards(ctx, page, n, ids, exclude, {"o", "n"}))


def _aff_cards(ctx, page, n, ids, exclude, allow):
    out = []
    for p in ctx.pick_products(page, n, ids, exclude, allow):
        img = (p.get("img") or "").strip()
        if img and not img.startswith(("https://", "http://")):
            img = "/images/" + img.lstrip("/")  # articles/images/ 裡的檔案
        pic = ('<a class="affimg" href="%s" rel="sponsored nofollow noopener" target="_blank">'
               '<img loading="lazy" src="%s" alt="%s"></a>' % (e(p["url"]), e(img), e(p["name"]))) if img else ""
        out.append('<div class="card aff%s"><span class="tag">贊助推薦</span>%s<div class="afft"><h3>%s</h3><p>%s</p>'
                   '<a class="btn" href="%s" rel="sponsored nofollow noopener" target="_blank">%s →</a></div></div>'
                   % (" hasimg" if img else "", pic, e(p["name"]), e(p.get("desc", "")), e(p["url"]), e(p.get("cta", "看看"))))
    return "\n".join(out)


def ad_slot(ctx):
    cid = ctx.site.get("adsense_client")
    if not cid:
        return ""
    return ('<div class="ad"><ins class="adsbygoogle" style="display:block" data-ad-client="%s" '
            'data-ad-format="auto" data-full-width-responsive="true"></ins>'
            '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script></div>' % e(cid))


def site_brand(site):
    en = site.get("brand_en")
    return "%s %s" % (site["name"], en) if en else site["name"]


TRANSLATE_JS = """<div id="tlbar" hidden></div><script>
(function(){try{
var h=location.hostname;if(!h||/translate\\.goog$/.test(h))return;
var L=(navigator.languages&&navigator.languages[0])||navigator.language||"";var l=L.toLowerCase();
if(!l||/^zh-(tw|hk|mo|hant)/.test(l)||l==="zh")return;
try{if(localStorage.getItem("tlbar-off"))return}catch(e){}
var tl=/^zh/.test(l)?"zh-CN":l.split("-")[0];
var T={en:["This site is in Traditional Chinese.","Translate to English"],ja:["このサイトは繁体字中国語です。","日本語に翻訳"],ko:["이 사이트는 번체 중국어로 되어 있습니다.","한국어로 번역"],
vi:["Trang web này bằng tiếng Trung phồn thể.","Dịch sang tiếng Việt"],th:["เว็บไซต์นี้เป็นภาษาจีนตัวเต็ม","แปลเป็นภาษาไทย"],id:["Situs ini berbahasa Mandarin Tradisional.","Terjemahkan ke Bahasa Indonesia"],
ms:["Laman ini dalam bahasa Cina Tradisional.","Terjemah ke Bahasa Melayu"],tl:["Ang site na ito ay nasa Traditional Chinese.","Isalin sa Filipino"],fil:["Ang site na ito ay nasa Traditional Chinese.","Isalin sa Filipino"],
es:["Este sitio está en chino tradicional.","Traducir al español"],fr:["Ce site est en chinois traditionnel.","Traduire en français"],de:["Diese Website ist auf traditionellem Chinesisch.","Auf Deutsch übersetzen"],
pt:["Este site está em chinês tradicional.","Traduzir para português"],it:["Questo sito è in cinese tradizionale.","Traduci in italiano"],ru:["Этот сайт на традиционном китайском.","Перевести на русский"],
ar:["هذا الموقع باللغة الصينية التقليدية.","ترجمة إلى العربية"],hi:["यह साइट पारंपरिक चीनी में है।","हिंदी में अनुवाद करें"],tr:["Bu site Geleneksel Çince'dir.","Türkçeye çevir"],
nl:["Deze site is in traditioneel Chinees.","Vertalen naar Nederlands"],pl:["Ta strona jest po chińsku (tradycyjnym).","Przetłumacz na polski"],"zh-CN":["本站为繁体中文。","切换为简体中文"]};
var t=T[tl]||[T.en[0],"Translate ("+L+")"];var key=T[tl]?tl:"en";
var u="https://"+h.replace(/-/g,"--").replace(/\\./g,"-")+".translate.goog"+location.pathname+"?_x_tr_sl=zh-TW&_x_tr_tl="+encodeURIComponent(T[tl]?tl:tl)+"&_x_tr_hl="+encodeURIComponent(tl)+"&_x_tr_pto=wapp";
var b=document.getElementById("tlbar");b.innerHTML='<span>🌐 '+t[0]+'</span><a href="'+u+'" rel="nofollow">'+t[1]+' →</a><small>Google Translate</small><button type="button" aria-label="close">✕</button>';
b.hidden=false;b.querySelector("button").onclick=function(){b.hidden=true;try{localStorage.setItem("tlbar-off","1")}catch(e){}};
}catch(e){}})();
</script>"""

TRANSLATE_CSS = "#tlbar{position:fixed;left:50%;transform:translateX(-50%);bottom:48px;z-index:60;display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;max-width:calc(100% - 24px);background:#111827;color:#fff;padding:10px 14px;border-radius:12px;box-shadow:0 4px 18px rgba(0,0,0,.3);font-size:14px}#tlbar[hidden]{display:none}#tlbar a{color:#fff;background:#0f766e;padding:4px 12px;border-radius:999px;font-weight:600}#tlbar small{opacity:.6;font-size:11px}#tlbar button{background:none;border:0;color:#fff;font-size:16px;cursor:pointer;padding:0 2px}"


def page_url(site, path):
    """正式網址：index.html 一律寫成資料夾網址（/、/blog/），避免首頁被當成兩個網址。"""
    base = site["base_url"].rstrip("/") + "/"
    if path == "index.html" or path.endswith("/index.html"):
        path = path[:-len("index.html")]
    return base + path


TICKER_CSS = (".tick{background:#b91c1c;color:#fff;font-size:15px;overflow:hidden}.tick .wrap{display:flex;align-items:center;gap:12px;padding-top:7px;padding-bottom:7px}"
              ".tick b{flex:none;background:#fff;color:#b91c1c;border-radius:6px;padding:1px 8px;font-size:13px;animation:tkp 1.6s ease-in-out infinite}"
              ".tick .vw{flex:1;overflow:hidden;white-space:nowrap;mask-image:linear-gradient(90deg,transparent,#000 3%,#000 97%,transparent)}"
              ".tick .tr{display:inline-flex;animation:tks var(--dur,90s) linear infinite}.tick .tr>span{display:inline-flex;gap:48px;padding-right:48px}"
              ".tick:hover .tr{animation-play-state:paused}"
              ".tick a{color:#fff;white-space:nowrap}.tick a:hover{text-decoration:underline}.tick small{opacity:.75;margin-left:6px;font-size:12px}"
              "@keyframes tks{to{transform:translateX(-50%)}}@keyframes tkp{50%{opacity:.55}}"
              "@media (prefers-reduced-motion:reduce){.tick .vw{overflow-x:auto}.tick .tr{animation:none}.tick .tr>span+span{display:none}.tick b{animation:none}}")


def prod_img(p):
    """商品圖網址：https 圖片，或 articles/images/ 裡的檔名（網站上的 /images/）。"""
    img = (p.get("img") or "").strip()
    if img and not img.startswith(("https://", "http://")):
        img = "/images/" + img.lstrip("/").replace("images/", "", 1)
    return img


def promo_ticker(ctx):
    """全站跑馬燈：聯盟推廣商品（標示贊助），滑鼠移上去會暫停，點擊前往商品頁。蝦皮與其他平台各做一版，依頁面只留一種。"""
    prods = list(getattr(ctx, "products", []) or [])
    return shop_variants(lambda: _ticker([x for x in prods if shop_kind(x.get("url")) != "o"]),
                         lambda: _ticker([x for x in prods if shop_kind(x.get("url")) != "s"]))


def _ticker(items):
    items = items[:16]  # 跑馬燈最多 16 個，避免太長
    if not items:
        return ""
    links = "".join('<a href="%s" target="_blank" rel="sponsored nofollow noopener">%s%s%s</a>' % (
        e(x["url"]), ('<img src="%s" alt="" loading="lazy">' % e(prod_img(x))) if prod_img(x) else "🛒 ", e(x["name"]),
        ("<small>%s</small>" % e(x["price"])) if x.get("price") else "") for x in items)
    dur = max(40, sum(len(x["name"]) for x in items) // 2)
    return ('<style>%s.tick.promo{background:#0f766e}.tick.promo b{color:#0f766e}.tick.promo img{width:24px;height:24px;border-radius:6px;object-fit:cover;background:#fff;margin-right:6px;vertical-align:-6px}</style>'
            '<div class="tick promo" role="region" aria-label="贊助推薦商品"><div class="wrap"><b>🛍️ 贊助推薦</b>'
            '<div class="vw"><div class="tr" style="--dur:%ds"><span>%s</span><span aria-hidden="true">%s</span></div></div></div></div>'
            % (TICKER_CSS, dur, links, links.replace('<a ', '<a tabindex="-1" ')))


def news_block(ctx, n=12):
    """首頁即時新聞區塊（原跑馬燈內容）：維基百科新聞動態＋行政院新聞，點擊前往原出處。"""
    nw = getattr(ctx, "news", None) or {}
    items = nw.get("items", [])[:n]
    if not items:
        return ""
    li = "".join('<li><a href="%s" target="_blank" rel="noopener">%s</a> <span class="tag">%s</span></li>' % (e(x["u"]), e(x["t"]), e(x["src"]))
                 for x in items)
    return ('<section class="card newsb"><h2>🔴 即時新聞 <span class="mini">更新：%s</span></h2><ul>%s</ul>'
            '<p class="mini">來源：<a href="https://zh.wikipedia.org/wiki/Portal:%%E6%%96%%B0%%E8%%81%%9E%%E5%%8B%%95%%E6%%85%%8B" target="_blank" rel="noopener">維基百科新聞動態</a>'
            '（CC BY-SA 4.0）、<a href="https://www.ey.gov.tw/Page/6485009ABEC1CB9C" target="_blank" rel="noopener">行政院新聞</a>；點標題前往原出處。</p></section>'
            % (e(nw.get("updated", "")), li))


def support_cards(ctx, limit=None):
    prods = list(getattr(ctx, "products", []) or [])
    return shop_variants(lambda: _support_cards([x for x in prods if shop_kind(x.get("url")) != "o"][:limit]),
                         lambda: _support_cards([x for x in prods if shop_kind(x.get("url")) != "s"][:limit]))


def _support_cards(items):
    return "".join(
        '<a class="card spc" href="%s" target="_blank" rel="sponsored nofollow noopener">%s<span class="tag">贊助</span><h3>%s</h3>%s<p>%s</p><span class="btn">%s →</span></a>'
        % (e(x["url"]), ('<span class="spi"><img src="%s" alt="%s" loading="lazy"></span>' % (e(prod_img(x)), e(x["name"]))) if prod_img(x) else '<span class="spi none">🛒</span>',
           e(x["name"]), ('<b class="price">%s</b>' % e(x["price"])) if x.get("price") else "", e(x.get("desc", "")), e(x.get("cta", "看看")))
        for x in items)


SUPPORT_CSS = (".spg{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px}.spc{display:flex;flex-direction:column;gap:6px;color:var(--ink)}"
               ".spc:hover{text-decoration:none;border-color:var(--brand)}.spc h3{margin:0;font-size:15px;line-height:1.4}.spc p{margin:0;font-size:13px;color:var(--mute);flex:1}"
               ".spc .tag{align-self:flex-start}.spc .btn{align-self:flex-start}.spi{display:block;aspect-ratio:1;background:#fff;border-radius:10px;overflow:hidden}"
               ".spi img{width:100%;height:100%;object-fit:contain}.spi.none{display:flex;align-items:center;justify-content:center;font-size:48px;background:var(--brand2)}"
               ".spc .price{color:#c2410c;font-size:15px}.newsb ul{margin:6px 0 8px;padding-left:20px;columns:2;column-gap:28px}.newsb li{break-inside:avoid;margin:0 0 6px;font-size:15px}"
               ".newsb h2,.sup h2{font-size:19px;margin:0 0 4px}@media(max-width:720px){.newsb ul{columns:1}}")


GAMES = [("games/moto-rally.html", "🏍️ 山海疾風 Moto Rally", "3D 重機拉力賽",
          "以騎士第一人稱視角跨上重型機車，和 7 名車手競速。旅程模式從微亮的清晨出發，一路騎進白天、雨天、閃電暴風雨、市區再到野地，場景自動切換；也可以自選海岸公路、市區或山野荒地與時段天氣。9 段變速，每一檔加速聲都不同，換檔有排氣啪聲與回火聲。雨天積水會打滑摔車，對手還會擋路、丟炸彈與障礙物；碰撞時手機會震動。",
          "鍵盤：↑ 油門、↓ 煞車、←→ 轉向（手動換檔 E／Q）｜手機：◀ ▶ 轉向、煞車，可選傾斜手機轉向；建議橫放並開聲音"),
         ("games/neon-maze.html", "🟦 霓虹迷宮 Neon Maze", "3D 迷宮追逐",
          "操控發光的光球，在霓虹迷宮裡收集所有星光種子，可切換 3D 立體或 2D 俯視畫面。四名巡邏警察各有不同的追蹤方式，吃下大力丸就能反過來吃掉警察（附音效）。手機直式會換成放大的長版迷宮，格子填滿整個螢幕。關卡越後面，警察越快。",
          "單人：方向鍵／WASD，手機可滑動或用方向鍵｜雙人同機：P1 WASD、P2 方向鍵"),
         ("games/sky-falcon.html", "✈️ 雲霄戰鷹 Sky Falcon", "3D 飛行射擊",
          "駕駛戰鷹號飛越大海與峽谷：海上關要擊沉會開砲的鋼鯨級戰艦，山谷關要閃避崖壁與岩柱，還有鐵鴉編隊、重錘轟炸機，每關最後挑戰巨大的雷霆空堡。打下敵機可能掉出火力強化與能量補給，危急時用翻滾閃避子彈。",
          "單人：方向鍵／WASD、空白鍵翻滾，手機用手指拖曳｜雙人同機：P1 WASD＋左 Shift、P2 方向鍵＋右 Shift"),
         ("games/mahjong.html", "🀄 雀友 3 缺 1", "台灣 16 張麻將",
          "三位電腦雀友已經就座，就差你一位！牌面可放大到「大／特大」，方便長輩看清楚；雀友會語音喊「碰、槓、胡」。支援吃、碰、槓、胡、自摸，結算時自動計算台數與積分（門清、自摸、三元刻、碰碰胡、清一色等）。只計遊戲積分，與金錢無關。",
          "滑鼠或手指點牌打出，吃碰槓胡按畫面按鈕；手機建議橫向"),
         ("games/go.html", "⚫ 棋逢對手 圍棋", "圍棋對弈",
          "在木紋棋盤上和電腦下一盤圍棋，可選 9 路、13 路、19 路棋盤與入門／普通／挑戰三種難度，也能兩人用同一台裝置對下。終局自動判斷死活並數子，棋子大、看得清楚，還能悔棋。",
          "滑鼠或手指點交叉點落子；手機可開「點兩下才落子」防誤觸"),
         ("games/xiangqi.html", "🔴 楚河漢界 象棋", "中國象棋全盤",
          "完整 32 子的全盤象棋，紅先黑後，可和電腦對弈（入門／普通／挑戰）或兩人同機對下。點棋子就會標出能走的位置，自動判斷將軍、將死、困斃與帥將照面，還會顯示「炮二平五」式的棋譜記號。字大、盤面清楚，可悔棋。",
          "點自己的棋子，再點標示的位置移動；執黑時棋盤自動翻轉"),
         ("games/chess.html", "♞ 王者之局 西洋棋", "西洋棋對弈",
          "在木紋棋盤上來一盤西洋棋，可和電腦對弈（入門／普通／挑戰）或兩人同機對下。完整支援入堡、吃過路兵、兵升變，以及逼和、三次重複、50 步等和棋規則；棋子造型為本站原創繪製，可悔棋。",
          "點自己的棋子，再點標示的位置移動；執黑時棋盤自動翻轉")]


def games_page(ctx):
    cards = "".join(
        '<a class="card game" href="%s"><h2>%s</h2><p class="mini">%s</p><p>%s</p><p class="mini">🎮 %s</p><span class="cta">開始玩 →</span></a>'
        % (h, e(t), e(k), e(d), e(c)) for h, t, k, d, c in GAMES)
    body = ('<style>.games{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}.game{display:block;color:inherit;text-decoration:none}'
            '.game h2{margin:0 0 4px}.game p{line-height:1.7}.game .cta{display:inline-block;margin-top:6px;padding:6px 16px;border-radius:999px;background:var(--acc,#0f766e);color:#fff}</style>'
            '<h1>小遊戲</h1><p class="sub">原創 3D 街機風小遊戲與台灣麻將，免下載、免登入，打開瀏覽器就能玩；附原創背景音樂，街機遊戲支援雙人同機</p>'
            '<div class="games">%s</div>'
            '<p class="note">遊戲由本站原創設計（角色、關卡、畫面與音效），只在你的瀏覽器裡執行，不收集任何個人資料；最高分只存在你自己的裝置上。'
            '建議使用電腦或較新的手機遊玩。</p>' % cards)
    return page(ctx, "games.html", "免費線上小遊戲｜3D 重機拉力賽・迷宮・飛行射擊・台灣麻將 3 缺 1", body,
                "免費線上小遊戲：山海疾風重機拉力賽、霓虹迷宮、雲霄戰鷹與雀友 3 缺 1 台灣麻將，原創遊戲與背景音樂，支援電腦鍵盤與手機觸控，不用下載。")


def support_page(ctx):
    cards = support_cards(ctx)
    body = ('<style>%s</style><h1>支持本站・營運商品</h1><p class="sub">本站免費提供每日排行與資訊；以下商品皆為聯盟行銷推廣連結，'
            '透過連結購買，本站可獲得少量分潤用於營運，<b>不會增加您的購買價格</b>。商品價格、庫存與售後服務以各購物平台頁面為準。</p>'
            '<div class="spg">%s</div><p class="note">商品圖片為聯盟平台提供的推廣素材或本站自行拍攝；本站不經手交易、不收集您的購買資料。</p>'
            % (SUPPORT_CSS, cards or '<p class="mini">商品整理中。</p>'))
    html = page(ctx, "support.html", "支持本站・營運商品｜好物推薦", body, "本站精選好物推薦，透過聯盟連結購買可支持網站營運，不增加您的購買價格")
    # 這頁只有聯盟商品、沒有原創內容，不讓搜尋引擎收錄（讀者照常可以從選單進來）
    return html.replace("<head><meta charset=\"utf-8\">", "<head><meta charset=\"utf-8\"><meta name=\"robots\" content=\"noindex,follow\">", 1)


# GA4 自訂事件：只記錄「點了哪個連結、在網站哪一區」，不記錄任何讀者個人資料
GA_EVENTS_JS = """<script>document.addEventListener("click",function(ev){var a=ev.target.closest&&ev.target.closest("a[href]");if(!a||!window.gtag)return;
var h=a.href,r=(a.getAttribute("rel")||"").toLowerCase(),t=((a.getAttribute("aria-label")||a.textContent||"").replace(/\\s+/g," ").trim()).slice(0,100),
z=a.closest(".car")?"置頂輪播":a.closest(".tick,.ticker")?"跑馬燈":a.closest(".shortcuts")?"快捷列":a.closest(".tile")?"首頁區塊":a.closest(".card")?"內容卡片":"其他",
host=a.hostname||"";
if(r.indexOf("sponsored")>-1)gtag("event","affiliate_click",{link_text:t,link_domain:host,area:z});
else if(/(^|\\.)(youtube\\.com|youtu\\.be)$/.test(host))gtag("event","video_click",{video_title:t,area:z});
else if(a.closest(".car")&&host===location.hostname)gtag("event","ranking_click",{list:(a.pathname.split("/").pop()||"")+(a.hash||""),area:z})},true)</script>"""


HSCROLL = ("<style>.hsw{position:relative}.hsw.cg{position:absolute;top:10px;left:10px;right:10px;z-index:3}.hsw.cg>.cgrp{position:static}"
           ".hsb{position:absolute;top:50%;transform:translateY(-50%);z-index:4;width:30px;height:30px;border-radius:50%;border:1px solid var(--line,#334);"
           "background:var(--card,#1f2937);color:var(--ink,#fff);font-size:18px;line-height:1;cursor:pointer;display:none;box-shadow:0 2px 8px rgba(0,0,0,.35);padding:0}"
           ".hsb.l{left:-4px}.hsb.r{right:-4px}.hsb.on{display:block}.hsb:hover{filter:brightness(1.25)}"
           ".hsw>nav{padding-left:2px;padding-right:2px}@media (hover:none){.hsb{width:26px;height:26px;font-size:16px}}</style>"
           "<script>(function(){var SEL='nav,.ptabs,.cgrp,.tbl,.tick .vw';"
           "function up(el,l,r){var m=el.scrollWidth-el.clientWidth;l.classList.toggle('on',el.scrollLeft>2);r.classList.toggle('on',m>2&&el.scrollLeft<m-2)}"
           "function hs(el){if(el.getAttribute('data-hs'))return;el.setAttribute('data-hs','1');var w=document.createElement('div');"
           "w.className='hsw'+(el.classList.contains('cgrp')?' cg':'');el.parentNode.insertBefore(w,el);w.appendChild(el);"
           "var l=document.createElement('button'),r=document.createElement('button');l.className='hsb l';r.className='hsb r';l.type=r.type='button';"
           "l.setAttribute('aria-label','向左捲動');r.setAttribute('aria-label','向右捲動');l.textContent='‹';r.textContent='›';w.appendChild(l);w.appendChild(r);"
           "function go(d){el.scrollBy({left:d*Math.max(120,el.clientWidth*0.7),behavior:'smooth'})}"
           "l.onclick=function(e){e.preventDefault();e.stopPropagation();go(-1)};r.onclick=function(e){e.preventDefault();e.stopPropagation();go(1)};"
           "el.addEventListener('scroll',function(){up(el,l,r)},{passive:true});window.addEventListener('resize',function(){up(el,l,r)});up(el,l,r);setTimeout(function(){up(el,l,r)},600)}"
           "function all(){document.querySelectorAll(SEL).forEach(hs)}all();"
           "var a=document.querySelector('nav a.on');if(a){var n=a.parentNode;if(a.offsetLeft+a.offsetWidth>n.clientWidth)n.scrollLeft=a.offsetLeft-40}"
           "var t;new MutationObserver(function(){clearTimeout(t);t=setTimeout(all,200)}).observe(document.querySelector('main')||document.body,{childList:true,subtree:true})})()</script>")


def guide_html(g):
    """頁面底部「站長說明」：本站原創的資料來源、使用方式與常見問題。"""
    secs = "".join("<h3>%s</h3><p>%s</p>" % (e(h), e(t)) for h, t in g.get("sections", []))
    faq = "".join("<details><summary>%s</summary><p>%s</p></details>" % (e(q), e(a)) for q, a in g.get("faq", []))
    return ('<section class="card guide" id="guide"><h2>📘 %s</h2>%s%s</section>'
            '<style>.guide h3{font-size:16px;margin:14px 0 4px}.guide p{line-height:1.8;margin:0 0 6px}'
            '.guide details{border-top:1px dashed var(--line);padding:6px 0}.guide summary{cursor:pointer;font-weight:600}</style>'
            % (e(g.get("title", "站長說明")), secs, ('<h3>常見問題</h3>' + faq) if faq else ""))


def weekly_notes(w, today, days=14):
    """站長本週觀察：回傳 {頁面: (日期, [段落])}；超過 days 天沒更新就不顯示，避免內容過期。"""
    try:
        d = datetime.date.fromisoformat((w or {}).get("date", ""))
    except ValueError:
        return {}
    if not 0 <= (today - d).days <= days:
        return {}
    return {k: (d, v) for k, v in (w.get("pages") or {}).items() if v}


def weekly_html(n):
    d, paras = n
    return ('<section class="card guide" id="weekly"><h2>🔎 站長本週觀察</h2><p class="sub">%d 年 %d 月 %d 日撰寫，排行每天更新，目前名次可能已有變動</p>%s</section>'
            % (d.year, d.month, d.day, "".join("<p>%s</p>" % e(t) for t in paras)))


def page(ctx, path, title, body, desc="", side="", top=""):
    n = (getattr(ctx, "weekly", None) or {}).get(path)
    if n:
        body = body + weekly_html(n)
    g = (getattr(ctx, "guides", None) or {}).get(path)
    if g:
        body = body + guide_html(g)
    depth = path.count("/")
    pre = "../" * depth
    site = ctx.site
    nav = "".join('<a href="%s%s"%s>%s</a>' % (pre, h, ' class="on"' if h == path else "", t) for h, t in NAV)
    head_extra = ""
    if site.get("adsense_client"):
        head_extra += ('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=%s" '
                       'crossorigin="anonymous"></script>' % e(site["adsense_client"]))
    if site.get("cf_beacon_token"):  # Cloudflare Web Analytics：不用 cookie、不追蹤個人
        head_extra += ("<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" "
                       "data-cf-beacon='{\"token\": \"%s\"}'></script>" % e(site["cf_beacon_token"]))
    if site.get("ga4_id"):
        g = e(site["ga4_id"])
        head_extra += ('<script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script><script>'
                       'window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}'
                       'gtag("js",new Date());gtag("config","%s");</script>' % (g, g)) + GA_EVENTS_JS
    brand = site_brand(site)  # 例如「熱門資訊排行榜 Your News」，讓搜尋網站英文名稱也找得到
    full_title = "%s｜%s" % (title, brand) if title != site["name"] else "%s｜%s" % (brand, site.get("seo_title") or site["tagline"])
    canonical = page_url(site, path)
    if path == "index.html":  # 首頁：告訴 Google 網站名稱
        head_extra += '<script type="application/ld+json">%s</script>' % json.dumps({
            "@context": "https://schema.org", "@type": "WebSite", "name": brand,
            "alternateName": [x for x in (site["name"], site.get("brand_en"), site.get("brand_alt"), site.get("custom_domain")) if x],
            "description": site.get("seo_description") or site["tagline"], "url": canonical, "inLanguage": site.get("lang", "zh-Hant-TW")}, ensure_ascii=False).replace("</", "<\\/")
    content = ('<div class="layout"><div>%s</div><aside>%s</aside></div>' % (body, side)) if side else body
    html = """<!doctype html><html lang="%(lang)s"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>%(t)s</title>
<meta name="description" content="%(d)s"><link rel="canonical" href="%(c)s">
<meta property="og:title" content="%(t)s"><meta property="og:description" content="%(d)s"><meta property="og:type" content="website">
<meta property="og:url" content="%(c)s"><meta property="og:site_name" content="%(brand)s"><meta name="application-name" content="%(brand)s">
<link rel="alternate" type="application/rss+xml" title="RSS" href="%(pre)srss.xml">
<link rel="stylesheet" href="%(pre)sassets/style.css">%(he)s</head><body>%(top)s
<header><div class="wrap"><div class="top"><a class="logo" href="%(pre)sindex.html">📊 <span>%(name)s</span>%(en_logo)s</a>
<span class="mini">%(tag)s</span><a class="hs" href="%(pre)ssearch.html" aria-label="搜尋">🔍 搜尋</a></div><nav>%(nav)s</nav></div></header>%(tick)s
<main class="wrap">%(content)s</main>
<footer><div class="wrap">
<p><b>聯盟行銷揭露：</b>本站部分連結為聯盟行銷連結，您透過連結購買或申辦時，本站可能獲得佣金，不影響您的價格。</p>
<p><b>投資免責聲明：</b>本站理財資訊由程式自公開資料彙整，僅供參考與教育用途，不構成任何投資建議或要約；
投資有風險，請自行判斷並承擔損益。健康內容僅為一般衛教，不能取代專業醫療診斷。</p>
<p>資料來源：%(sources)s。最後更新：%(now)s
｜© %(brand)s｜<a href="%(pre)sabout.html">關於與揭露</a>｜<a href="%(pre)sprivacy.html">隱私權政策</a>｜<a href="%(pre)sabout.html#takedown">侵權通知</a>%(contact)s｜<a href="%(pre)srss.xml">RSS</a></p></div></footer>%(visits)s%(tl)s%(hscroll)s
</body></html>""" % {
        "hscroll": HSCROLL, "sources": SOURCES_HTML,
        "lang": site.get("lang", "zh-Hant"), "t": e(full_title), "d": e(desc or site["tagline"]),
        "c": e(canonical), "pre": pre, "he": head_extra, "name": e(site["name"]), "tag": e(site["tagline"]), "brand": e(brand),
        "en_logo": (' <small style="font-weight:700;color:var(--mute)">%s</small>' % e(site["brand_en"])) if site.get("brand_en") else "",
        "nav": nav, "content": content, "top": top, "tick": promo_ticker(ctx), "tl": "<style>%s</style>%s" % (TRANSLATE_CSS, TRANSLATE_JS), "now": ctx.now.strftime("%Y-%m-%d %H:%M"), "visits": visits_badge(ctx.visits),
        "contact": ('｜<a href="mailto:%s">聯絡我們</a>' % e(site["contact_email"])) if site.get("contact_email") else "",
    }
    return apply_shop_rule(html, path)


# 頁尾與關於頁共用的資料來源清單（12/28 侵權檢查：頁尾要列出所有實際使用的來源）
_CC = '<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.zh_TW" target="_blank" rel="noopener">CC BY-SA 4.0</a>'
SOURCES_HTML = (
    '政府開放資料（依<a href="https://data.gov.tw/license" target="_blank" rel="noopener">政府資料開放授權條款第 1 版</a>）：'
    '臺灣證券交易所 OpenAPI、證券櫃檯買賣中心 OpenAPI、中華民國證券投資信託暨顧問商業同業公會、'
    '<a href="https://www.ey.gov.tw/" target="_blank" rel="noopener">行政院新聞</a>、'
    '<a href="https://plvr.land.moi.gov.tw/" target="_blank" rel="noopener">內政部實價登錄</a>、'
    '勞動部台灣就業通、交通部觀光署；'
    '美國勞工統計局（BLS，美國政府公有領域資料）；'
    '<a href="https://zh.wikipedia.org/" target="_blank" rel="noopener">中文維基百科</a>與'
    '<a href="https://en.wikipedia.org/" target="_blank" rel="noopener">英文維基百科</a>（%s）；'
    'Apple Marketing Tools RSS、Netflix Top 10、YouTube；'
    '<a href="https://www.exchangerate-api.com" target="_blank" rel="noopener">Rates By Exchange Rate API</a>' % _CC)


def visits_badge(v):
    """畫面右下角的累計瀏覽人次。數字在每次網站更新時重新計算，不是即時的。"""
    if not v or not v.get("total"):
        return ""
    tip = "自 %s 起累計，%s 更新。資料來源：Cloudflare Web Analytics，只統計次數，不含任何訪客個人資料。" % (
        v.get("since", ""), v.get("updated", ""))
    return '<div class="visits" title="%s">👀 累計瀏覽 <b>%s</b> 人次</div>' % (e(tip), "{:,}".format(int(v["total"])))


def _pct(v):
    if v is None:
        return "-"
    cls = "up" if v > 0 else ("down" if v < 0 else "")
    return '<span class="%s">%+.2f%%</span>' % (cls, v)


def dual(tw_title, tw_html, world_title, world_html, tw_sub="", world_sub=""):
    """國內／國外兩欄並排；國外沒有資料時只顯示國內。"""
    card = lambda t, sub, h: '<div class="card"><h3>%s</h3>%s%s</div>' % (t, ('<p class="mini">%s</p>' % sub) if sub else "", h)  # noqa: E731
    return '<div class="grid">%s%s</div>' % (card("🇹🇼 國內｜" + tw_title, tw_sub, tw_html),
                                             card("🌍 國外｜" + world_title, world_sub, world_html) if world_html else "")


def pv_pair(ctx, d, group):
    """人氣排行（維基關注度）的國內／國外兩欄，用在股票、ETF 等頁面。"""
    lists = {x["key"]: x for x in ((d.get("rankings") or {}).get("lists") or [])}
    a, b = lists.get(group + "_tw"), lists.get(group + "_world")
    if not (a or b):
        return ""
    return dual(e(a["title"]) if a else "", _pv_list(ctx, a["items"]) if a else '<p class="mini">資料準備中</p>',
                e(b["title"]) if b else "", _pv_list(ctx, b["items"]) if b else "",
                "中文維基百科近 30 天瀏覽次數（關注度，不是交易量，非投資建議）", "英文維基百科近 30 天瀏覽次數（關注度，不是交易量，非投資建議）")


def img_alt(x, kind="封面"):
    """榜單圖片的替代文字，例如「某某歌 封面」。純裝飾圖（捷徑圖示、跑馬燈小圖）維持空白 alt，避免螢幕報讀器重複唸。"""
    if "ytimg.com" in (x.get("img") or ""):
        kind = "影片縮圖"
    return e("%s %s" % (x.get("name") or "", kind)).strip()


PIC_ICONS = {"music": "🎵", "movies": "🎬", "books": "📚", "youtube": "▶️", "lifestyle": "▶️", "drama": "📺",
             "apps": "📱", "podcasts": "🎙️", "podcasts_world": "🎙️"}


def drop_third_party_images(d):
    """不顯示第三方平台的圖片（專輯封面、電影海報、影片縮圖、App 圖示等），改用本站的通用圖示。

    這些圖片的著作權屬原權利人，本站有聯盟收入，較難主張合理使用。只改記憶體中的資料，不動 data/ 的快照。
    若日後取得授權，把 config/site.json 的 third_party_images 設為 true 即可恢復。"""
    def walk(v, icon):
        if isinstance(v, dict):
            if v.get("img"):
                v["img"], v["ico"] = "", icon
            for k, y in v.items():
                walk(y, PIC_ICONS.get(k, icon))
        elif isinstance(v, list):
            for y in v:
                walk(y, icon)
    for k in ("music", "movies", "books", "youtube", "lifestyle", "drama", "apps"):
        walk(d.get(k), PIC_ICONS[k])


def pic(x, kind="封面"):
    """榜單項目前的小圖：有圖就顯示圖，否則顯示通用圖示（裝飾用，報讀器略過）。"""
    if x.get("img"):
        return '<img loading="lazy" src="%s" alt="%s">' % (e(x["img"]), img_alt(x, kind))
    return '<i class="pic" aria-hidden="true">%s</i>' % x["ico"] if x.get("ico") else ""


def _rank_list(items, link_fn, sub_fn, limit=25, kind="封面"):
    lis = []
    for x in items[:limit]:
        img = pic(x, kind)
        lis.append('<li><b>%d</b>%s<div class="t"><div><a href="%s" target="_blank" rel="sponsored nofollow noopener">%s</a></div>'
                   '<small>%s</small></div></li>' % (x["rank"], img, e(link_fn(x) or "#"), e(x["name"] or ""), e(sub_fn(x))))
    return '<ol class="rank">%s</ol>' % "".join(lis)


def kline_url(code):
    """Yahoo 股市技術分析頁（含日／週／月 K 線圖）。代號加 .TW；上櫃的 ETF（例如債券 ETF）Yahoo 會自動導到 .TWO。"""
    return "https://tw.stock.yahoo.com/quote/%s.TW/technical-analysis" % quote(str(code))


def chip_urls(code):
    """Yahoo 股市「法人買賣」（三大法人逐日買賣超）與「主力進出」（買賣超前 15 名券商）頁。"""
    base = "https://tw.stock.yahoo.com/quote/%s.TW/" % quote(str(code))
    return base + "institutional-trading", base + "broker-trading"


def close_badge(date, now):
    """盤面數值標註：資料日期是今天 → 已更新；否則 → 昨日收盤價。週末時週五的資料就是最新收盤。
    頁面是靜態產生的，另附一小段 JS 在瀏覽器端依當下台灣日期重新判斷，跨日也不會標錯。"""
    from datetime import date as _d, timedelta as _td
    try:
        dd = _d.fromisoformat(str(date))
    except ValueError:
        return ""
    today = now.date()
    last_trading = today
    while last_trading.weekday() >= 5:
        last_trading -= _td(days=1)
    md = "%d/%d" % (dd.month, dd.day)
    if dd == today:
        txt, cls = "✅ 已更新（今日收盤價）", "upd"
    elif dd == last_trading and today.weekday() >= 5:
        txt, cls = "✅ 已更新（最新收盤價 %s）" % md, "upd"
    else:
        txt, cls = "⏳ 昨日收盤價（%s）" % md, "old"
    return ('<span class="cbadge %s" data-date="%s" style="display:inline-block;padding:1px 8px;border-radius:10px;font-size:.85em;'
            'font-weight:600;background:%s;color:#fff">%s</span>' % (cls, e(str(date)), "#2e7d32" if cls == "upd" else "#e08600", e(txt)))


CLOSE_BADGE_JS = ("<script>(function(){var n=new Date(Date.now()+288e5),t=new Date(Date.UTC(n.getUTCFullYear(),n.getUTCMonth(),n.getUTCDate())),"
                  "l=new Date(t);while(l.getUTCDay()%6===0)l.setUTCDate(l.getUTCDate()-1);"
                  "document.querySelectorAll('.cbadge[data-date]').forEach(function(b){var p=b.dataset.date.split('-');if(p.length<3)return;"
                  "var d=new Date(Date.UTC(+p[0],p[1]-1,+p[2])),md=(+p[1])+'/'+(+p[2]),up=true,x;"
                  "if(+d===+t)x='\\u2705 已更新（今日收盤價）';else if(+d===+l&&t.getUTCDay()%6===0)x='\\u2705 已更新（最新收盤價 '+md+'）';"
                  "else{x='\\u23f3 昨日收盤價（'+md+'）';up=false}"
                  "b.textContent=x;b.style.background=up?'#2e7d32':'#e08600'})})()</script>")


def pick_reason(p):
    """入選原因：只描述量化篩選條件，不做買賣判斷。"""
    return ("殖利率 %.1f%%（門檻 ≥4%%）、本益比 %.1f（門檻 5～18）、股價淨值比 %.2f（門檻 ≤2）、單日成交值 %s 百萬元（門檻 ≥50）"
            % (p["yield"], p["pe"], p["pb"], "{:,}".format(p["value_m"])))


def val_note(s):
    """證交所的本益比／殖利率／淨值比比收盤價晚公布時，說明這三欄是換算到最新收盤價的。"""
    vd, pd = str(s.get("val_date") or ""), str(s.get("date") or "")
    if not vd or vd == pd:
        return ""
    return ('<p class="mini">ℹ️ 收盤價、漲跌、成交值為證交所 %s 盤後資料。證交所 %s 的殖利率、本益比、股價淨值比尚未公布，'
            '表中這三欄是用 %s 公布的數值，依最新收盤價換算（每股盈餘、股利、淨值不變），與證交所正式公布值可能有些微差異。</p>'
            % (e(pd), e(pd), e(vd)))


def note_stale(d, key):
    return '<p class="note">⚠️ 今日資料暫時無法取得，顯示上次成功更新的內容。</p>' if d.get("_stale_" + key) else ""


# ------------------------------------------------------------- 頁面 ----
def stock_detail_row(p, notes, news):
    items = news.get(str(p["code"]), [])
    news_html = ("<ul style=\"margin:4px 0 0;padding-left:18px\">%s</ul>" % "".join(
        "<li>%s　%s</li>" % (e(x["date"]), e(x["title"])) for x in items[:3])) if items else "<span>近 30 天沒有重大訊息。</span>"
    yahoo_news = "https://tw.stock.yahoo.com/quote/%s.TW/news" % quote(str(p["code"]))
    return ('<tr><td colspan="11" class="mini" style="text-align:left;white-space:normal;padding:4px 6px 12px">'
            '<details><summary>📋 入選原因與近期公司重大訊息</summary>'
            '<p style="margin:6px 0"><b>入選原因（量化條件）：</b>%s</p>%s'
            '<p style="margin:6px 0 0"><b>公司重大訊息（公開資訊觀測站，近 30 天）：</b></p>%s'
            '<p style="margin:6px 0 0"><a href="%s" target="_blank" rel="noopener">看這檔股票的相關新聞（Yahoo 股市）→</a></p></details></td></tr>'
            % (e(pick_reason(p)), ('<p style="margin:6px 0">🤖 %s</p>' % e(notes[p["code"]])) if p["code"] in notes else "",
               news_html, e(yahoo_news)))


def stocks_page(ctx, d, brief):
    s = d.get("stocks") or {}
    news = (d.get("mops") or {}).get("by_code", {})
    notes = {n["code"]: n["note"] for n in (brief or {}).get("stock_notes", [])}
    rows = "".join(
        "<tr><td>%s</td><td><a href=\"%s\" target=\"_blank\" rel=\"noopener\" title=\"在 Yahoo 股市看 K 線圖\">%s</a></td><td>%.2f</td><td>%s</td><td>%.1f%%</td><td>%.1f</td><td>%.2f</td><td>%s</td><td>%.1f</td>"
        "<td><a href=\"%s\" target=\"_blank\" rel=\"noopener\">📈 K 線</a></td>"
        "<td><a href=\"%s\" target=\"_blank\" rel=\"noopener\">🏦 法人</a> <a href=\"%s\" target=\"_blank\" rel=\"noopener\">🐳 主力</a></td></tr>%s"
        % (e(p["code"]), e(kline_url(p["code"])), e(p["name"]), p["close"], _pct(p["chg_pct"]), p["yield"], p["pe"], p["pb"],
           "{:,}".format(p["value_m"]), p["score"], e(kline_url(p["code"])),
           e(chip_urls(p["code"])[0]), e(chip_urls(p["code"])[1]),
           stock_detail_row(p, notes, news))
        for p in s.get("picks", []))
    body = """<h1>量化潛力觀察股</h1><p class="sub">%s 資料日期 %s（證交所開放資料通常於收盤當晚或隔日早上更新%s）｜從 %s 檔上市股票中，依「殖利率 ≥4%%、本益比 ≤18、股價淨值比 ≤2、單日成交值 ≥5000 萬」篩選並評分。</p>
%s%s<p class="note">此為依公開數據的程式化篩選結果，<b>不是買賣建議</b>。高殖利率可能來自股價下跌或一次性配息，請搭配財報與產業前景自行研究。</p>
<div class="card tbl"><table><tr><th>代號</th><th>名稱</th><th>收盤<br><small>%s</small></th><th>漲跌</th><th>殖利率</th><th>本益比</th><th>淨值比</th><th>成交值(百萬)</th><th>分數</th><th>K 線圖</th><th>籌碼</th></tr>%s</table></div><p class="mini">點股票名稱或「📈 K 線」會在新分頁開啟 Yahoo 股市的技術分析頁，可切換日／週／月 K 線；「🏦 法人」開啟三大法人（外資、投信、自營商）逐日買賣超，「🐳 主力」開啟買賣超前 15 名券商的主力進出。點「📋 入選原因與近期公司重大訊息」可展開說明。</p>
<p class="mini">重大訊息來源：臺灣證券交易所 OpenAPI「上市公司每日重大訊息」，依政府資料開放授權條款使用；本站不判斷消息對股價的影響。</p>%s""" % (
        close_badge(s.get("date", ""), ctx.now), e(s.get("date", "")), ("，本站更新於 " + e(s["fetched_at"])) if s.get("fetched_at") else "", s.get("universe", "-"), note_stale(d, "stocks"), val_note(s), close_badge(s.get("date", ""), ctx.now), rows, ad_slot(ctx) + CLOSE_BADGE_JS)
    if brief:
        body = ('<div class="card"><h3>📌 %s</h3><p>%s</p><ul>%s</ul><p class="mini">%s</p></div>'
                % (e(brief["headline"]), e(brief["summary"]), "".join("<li>%s</li>" % e(b) for b in brief["bullets"]),
                   e(brief["risk_note"]))) + body
    body += ('<h2>🌍 國內外熱門股關注度</h2><p class="sub">國外股市沒有可免費商用的成交資料，因此國內外都以維基百科近 30 天瀏覽次數呈現「大家在關注哪些公司」</p>'
             + pv_pair(ctx, d, "stock")) if pv_pair(ctx, d, "stock") else ""
    body += '<p class="card">🏭 <a href="capex.html">【季節限定】2027 年企業資本支出排行：誰花最多錢擴產、誰增加最快 →</a></p>'
    return page(ctx, "stocks.html", "量化潛力觀察股｜台股殖利率・本益比・三大法人籌碼", body, "每日台股高殖利率、低本益比量化篩選觀察名單", aff_box(ctx, "stocks", 3))


ETF_MIS = "https://mis.twse.com.tw/stock/various-areas/etf-price/indicator-disclosure-etf?lang=zhHant"


def _capex_num(v):
    return "{:,.2f}".format(v).rstrip("0").rstrip(".") if v < 100 else "{:,.0f}".format(v)


def _capex_rng(r):
    return _capex_num(r[0]) if r[0] == r[1] else "%s～%s" % (_capex_num(r[0]), _capex_num(r[1]))


def capex_lists(cfg, key):
    """回傳 (金額排行, 增幅排行)。排名與增幅都用區間中間值計算；中間值相同就並列。"""
    fx = cfg.get("usd_twd", 1)
    mid = lambda r: (r[0] + r[1]) / 2  # noqa: E731
    amt, gr = [], []
    for x in cfg.get(key, []):
        k = fx if x.get("cur") == "USD" else 1
        x = dict(x, amt=round(mid(x["n"]) * k, 1))
        unit = "億美元" if key == "world" or x.get("cur") == "USD" else "億元"
        # 「700 以上」加單位後寫成「700 億元以上」
        put = lambda t: "%s %s以上" % (t[:-3], unit) if t.endswith(" 以上") else "%s %s" % (t, unit)  # noqa: E731
        x["now_txt"] = put(x.get("ntxt") or _capex_rng(x["n"]))
        x["prev_txt"] = put(x.get("ptxt") or _capex_rng(x["p"])) if x.get("p") else ""
        x["show"] = ("約 %s 億元" % _capex_rng([round(v * k) for v in x["n"]])) if k != 1 else x["now_txt"]
        if x.get("p"):
            x["g"] = round((mid(x["n"]) / mid(x["p"]) - 1) * 100, 6)
        if not x.get("noamount"):
            amt.append(x)
        if x.get("p") and not x.get("nogrowth"):
            gr.append(x)

    def rank(xs, f):
        xs = sorted(xs, key=lambda x: -x[f])
        for i, x in enumerate(xs):
            xs[i] = dict(x, rank=xs[i - 1]["rank"] if i and xs[i - 1][f] == x[f] else i + 1)
        return xs
    return rank(amt, "amt"), rank(gr, "g")


def _capex_growth(x):
    if x.get("gtxt"):
        return e(x["gtxt"])
    g = "%+.0f%%" % x["g"]
    if x.get("gtxt_plus"):
        g += " 以上"
    return '<span class="%s">%s</span>' % ("up" if x["g"] > 0 else "down", g)


def _capex_html(items, growth):
    li = []
    for x in items:
        change = "2026 年 %s → 2027 年 %s" % (x["prev_txt"], x["now_txt"]) if x["prev_txt"] else "2027 年 %s" % x["now_txt"]
        src = "、".join('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(u), e(t)) for t, u in x.get("src", []))
        li.append('<li><b>%d</b><div class="t"><div class="cxh"><span>%s%s</span><strong>%s</strong></div>'
                  '<small>%s<br><span class="tag">%s</span> %s<br>來源：%s</small></div></li>'
                  % (x["rank"], e(x["name"]), (' <small>%s</small>' % e(x["code"])) if x.get("code") else "",
                     _capex_growth(x) if growth else e(x["show"]), e(change), e(x["basis"]), e(x.get("note", "")), src))
    return '<ol class="rank cx">%s</ol>' % "".join(li)


def capex_in_season(cfg, now):
    s = cfg.get("season") or {}
    return s.get("start", "") <= now.strftime("%Y-%m-%d") <= s.get("end", "9999")


def _capex_season(cfg, now):
    """季節限定說明：像櫻花只在花季開放，這份排行只在企業公布年度預算的季節更新。"""
    s = cfg.get("season") or {}
    if not s:
        return ""
    md = lambda x: "%s 年 %d 月 %d 日" % (x[:4], int(x[5:7]), int(x[8:10]))  # noqa: E731
    if capex_in_season(cfg, now):
        head, txt = "🌸 季節限定排行榜｜本季開放中", "本季到 %s 為止。" % md(s["end"])
    else:
        head, txt = "🍃 季節限定排行榜｜本季已結束", "本季已在 %s 結束，以下是最後一次整理的內容，不再更新。" % md(s["end"])
    return ('<div class="card cxs"><h3>%s</h3><p>就像櫻花只在花季盛開，這份排行也有季節：企業多半在每年 12 月到隔年 3 月公布新年度的資本支出預算，'
            '所以只在這段期間整理更新，不是全年都有的每日排行。%s</p></div>' % (head, txt))


def capex_page(ctx):
    c = config("capex.json") or {}
    ta, tg = capex_lists(c, "tw")
    wa, wg = capex_lists(c, "world")
    watch = lambda k: '<ul>%s</ul>' % "".join("<li>%s</li>" % e(x) for x in c.get(k, []))  # noqa: E731
    body = ('<style>.cxs{border-color:#f5a3c0;margin:0 0 16px}.cxs p{margin:0;font-size:14px}.cxb{display:inline-block;margin-left:8px;padding:2px 10px;border-radius:999px;background:#fde7ef;color:#9d174d;font-size:14px;font-weight:700;vertical-align:middle;white-space:nowrap}.cx .t div{white-space:normal}.cx li{align-items:flex-start}.cxh{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}'
            '.cxh strong{margin-left:auto;text-align:right}.cx small{line-height:1.7}.cxw ul{margin:0;padding-left:18px;font-size:14px}'
            '.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}.chip{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:14px;color:var(--ink)}'
            '@media(min-width:760px){.cxg .grid{grid-template-columns:1fr 1fr}}</style><div class="cxg">'
            '<h1>2027 年企業資本支出排行<span class="cxb">🌸 季節限定</span></h1>'
            '<p class="sub">誰花最多錢擴產、誰增加最快？國內外企業一起看｜資料整理至 %s</p>%s'
            '<p class="note">只排得出已有 2027 年數字的公司，<b>不是全體上市櫃公司的完整排名</b>。多數公司要到 2027 年 1～3 月才公布預算，名次可能大幅變動。'
            '金額包含董事會預算、公司展望與法人預估，每家都標示了依據。本頁不是買賣建議。</p>'
            '<div class="chips"><a class="chip" href="#amount">💰 金額排行</a><a class="chip" href="#growth">🚀 增幅排行</a><a class="chip" href="#watch">⏳ 暫時無法排名</a></div>'
            '<h2 id="amount">💰 2027 年資本支出金額排行</h2>%s%s'
            '<h2 id="growth">🚀 比 2026 年增加最多的公司</h2>%s'
            '<h2 id="watch">⏳ 暫時無法排名的公司</h2>%s'
            '<p class="mini">計算方式：有區間的數字用中間值排名，增幅＝2027 年中間值 ÷ 2026 年中間值 − 1，由本站計算。以美元公布的台灣公司，用 1 美元兌 %s 元新台幣換算。'
            '各公司對資本支出的定義和會計年度不同，不能完全直接比較。</p></div>'
            % (e(c.get("updated", "")), _capex_season(c, ctx.now),
               dual("資本支出金額", _capex_html(ta, False), "資本支出金額", _capex_html(wa, False), "單位：新台幣", "單位：美元；台積電列在國內榜"),
               ad_slot(ctx),
               dual("資本支出增幅", _capex_html(tg, True), "資本支出增幅", _capex_html(wg, True), "只列兩年都有金額的公司", "只列兩年都有金額的公司"),
               '<div class="cxw">%s</div>' % dual("還沒有 2027 年數字", watch("tw_watch"), "還沒有 2027 年數字", watch("world_watch")),
               e(str(c.get("usd_twd", "")))))
    return page(ctx, "capex.html", "2027 資本支出排行榜｜台積電・南亞科・日月光與國外科技巨頭", body,
                "季節限定排行榜：2027 年國內外企業資本支出金額與增幅排行，台積電、日月光、南亞科、欣興，以及 Amazon、Google、Meta、微軟，逐家標示依據與來源", aff_box(ctx, "stocks", 2))


def etf_reason(x):
    """說明這檔為什麼在排行上：只描述數據，不做買賣判斷。"""
    side = "溢價" if x["premium"] > 0 else ("折價" if x["premium"] < 0 else "平價")
    t = "收盤 %.2f 元、淨值 %.2f 元，%s %.2f%%" % (x["close"], x["nav"], side, abs(x["premium"]))
    if abs(x["premium"]) >= 1:
        t += "（超過 ±1%%，%s）" % ("買進成本偏高，等價格回到淨值附近可能有額外損失" if x["premium"] > 0 else "市價低於資產價值，常見於市場恐慌或連結海外市場的時差")
    t += "；單日成交值 %s 百萬元" % "{:,}".format(x["value_m"])
    if x.get("accounts"):
        t += "；定期定額 %s 戶" % "{:,}".format(x["accounts"])
    return t


_ETF_FREQ = None
_ETF_NOPAGE = set()  # 證交所 e添富沒有配息紀錄頁的代號（連過去會出錯），只顯示「待確認」


def etf_freq(x, today):
    """配息頻率：近一年 3 次以上除息紀錄 → 依實際間隔判斷；否則查 config/etf_dividend.json；槓桿／反向型不配息。
    回傳 (頻率, 依據, 下次除息日 or None)。"""
    global _ETF_FREQ
    if _ETF_FREQ is None:
        try:
            import os
            cfg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "etf_dividend.json"), encoding="utf-8"))
            _ETF_FREQ = {c: k for k, v in cfg.items() if not k.startswith("_") for c in v}
            _ETF_NOPAGE.update(cfg.get("_e添富無資料", []))
        except Exception:  # noqa: BLE001
            _ETF_FREQ = {}
    import datetime as _dt
    code, ds = x["code"], sorted(x.get("div_dates") or [])
    t = today.isoformat()
    nxt = next((d for d in ds if d >= t), None)
    recent = [_dt.date.fromisoformat(d) for d in ds if d >= (today - _dt.timedelta(days=400)).isoformat()]
    if len(recent) >= 3:
        gaps = sorted((b - a).days for a, b in zip(recent, recent[1:]))
        g = gaps[len(gaps) // 2]
        f = "月配" if g <= 45 else "雙月配" if g <= 75 else "季配" if g <= 135 else "半年配" if g <= 250 else "年配"
        return f, "依近一年除息紀錄", nxt
    if code in _ETF_FREQ:
        return _ETF_FREQ[code], "依投信公告整理", nxt
    if code[-1:] in ("L", "R"):
        return "不配息", "槓桿／反向型 ETF 不配息", nxt
    return None, "", nxt


FREQ_CLS = {"月配": "#0f766e", "雙月配": "#0e7490", "季配": "#1d4ed8", "半年配": "#7c3aed", "年配": "#b45309", "不配息": "#6b7280"}


def etf_freq_html(x, today):
    f, src, nxt = etf_freq(x, today)
    out = ('<span title="%s" style="display:inline-block;padding:1px 8px;border-radius:999px;color:#fff;font-size:12px;background:%s">%s</span>'
           % (e(src), FREQ_CLS[f], f)) if f else (
        '<a href="https://www.twse.com.tw/zh/ETFortune/dividendList?stkNo=%s" target="_blank" rel="noopener" title="到證交所 e添富查歷年配息紀錄"><small>待確認<br>查配息紀錄</small></a>'
        % quote(x["code"]) if x.get("market") == "上市" and x["code"] not in _ETF_NOPAGE else '<small>待確認</small>')
    if nxt:
        out += "<br><small>%s 除息</small>" % nxt[5:].replace("-", "/")
    return out


def etf_rows(items, today=None):
    import datetime as _dt
    today = today or _dt.date.today()
    out = []
    for x in items:
        k, (inst, broker) = kline_url(x["code"]), chip_urls(x["code"])
        div = ("%.3f 元<br><small>%s 除息</small>" % (x["div_last"], x["div_date"][5:].replace("-", "/"))) if x.get("div_last") else "-"
        yd = ("%.2f%%<br><small>已收錄 %d 次</small>" % (x["yield_12m"], x["div_n"])) if x.get("yield_12m") is not None else "-"
        out.append(
            '<tr><td>%s</td><td><a href="%s" target="_blank" rel="noopener" title="在 Yahoo 股市看 K 線圖">%s</a><br><small>%s・%s</small></td>'
            '<td>%.2f</td><td>%s</td><td>%.2f</td><td><b>%s</b></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>'
            '<td><a href="%s" target="_blank" rel="noopener">📈 K 線</a></td>'
            '<td><a href="%s" target="_blank" rel="noopener">🏦 法人</a> <a href="%s" target="_blank" rel="noopener">🐳 主力</a></td></tr>'
            '<tr><td colspan="13" class="mini" style="text-align:left;white-space:normal;padding:4px 6px 12px"><details><summary>📋 排行原因與相關新聞</summary>'
            '<p style="margin:6px 0">%s</p><p style="margin:6px 0 0"><a href="https://tw.stock.yahoo.com/quote/%s.TW/news" target="_blank" rel="noopener">看這檔 ETF 的相關新聞（Yahoo 股市）→</a></p></details></td></tr>'
            % (e(x["code"]), e(k), e(x["name"]), e(x.get("issuer") or ""), e(x.get("market") or ""), x["close"], _pct(x["chg_pct"]), x["nav"], _pct(x["premium"]),
               etf_freq_html(x, today), div, yd, "{:,}".format(x["value_m"]), ("{:,}".format(x["accounts"]) if x.get("accounts") else "-"),
               e(k), e(inst), e(broker), e(etf_reason(x)), quote(x["code"])))
    return "".join(out)


def etf_page(ctx, d, brief):
    t = d.get("etf") or {}
    head = ('<tr><th>代號</th><th>名稱</th><th>收盤<br><small>%s</small></th><th>漲跌</th><th>淨值</th><th>折溢價</th><th>配息頻率</th><th>最近配息</th>'
            '<th>已收錄配息<br>殖利率</th><th>成交值(百萬)</th><th>定期定額戶數</th><th>K 線圖</th><th>籌碼</th></tr>' % close_badge(t.get("date", ""), ctx.now))
    table = lambda title, sub, items: ('<h2>%s</h2><p class="sub">%s</p><div class="card tbl"><table>%s%s</table></div>' % (title, sub, head, etf_rows(items, ctx.now.date()))) if items else ""
    tables = (table("🔺 溢價排行 Top 15", "市價高於淨值最多（單日成交值 ≥ 1,000 萬元的 ETF）", t.get("top_premium", []))
              + table("🔻 折價排行 Top 15", "市價低於淨值最多（單日成交值 ≥ 1,000 萬元的 ETF）", t.get("top_discount", []))
              + table("🔥 成交值最大 Top 20", "當日最熱門的 ETF 與其折溢價", t.get("top_value", [])))
    if not tables:
        tables = '<p class="mini">今日 ETF 資料暫時無法取得，請先到證交所 ETF 淨值揭露專區查詢。</p>'
    body = """<h1>ETF 折溢價排行</h1><p class="sub">%s 資料日期 %s｜共 %s 檔上市櫃 ETF，依「收盤價 ÷ 當日淨值 − 1」計算收盤折溢價，每日自動更新%s</p>
<p class="note">此為依公開數據計算的排行，<b>不是買賣建議</b>。收盤折溢價使用投信公布的當日淨值，與盤中「預估」折溢價可能不同；盤中請以證交所即時資料為準。</p>
%s
<p class="mini">點 ETF 名稱或「📈 K 線」開啟 Yahoo 股市技術分析頁；「🏦 法人」為三大法人逐日買賣超，「🐳 主力」為買賣超前 15 名券商。「配息頻率」標示月配、雙月配、季配、半年配、年配或不配息：近一年已有 3 次以上除息紀錄時依實際除息間隔自動判斷，其餘依投信公告整理，槓桿型（L）與反向型（R）ETF 不配息；「待確認」表示本站尚未收錄，上市 ETF 可點連結到證交所 e添富查歷年配息紀錄；實際以投信公告為準。配息欄位來自證交所、櫃買中心「除權除息預告表」，本站自 2026/12 起逐日累積，「已收錄配息殖利率」＝已收錄配息合計 ÷ 收盤價，累積滿一年即為近 12 個月殖利率。</p>
<p class="mini">資料來源：中華民國證券投資信託暨顧問商業同業公會「基金淨值」（政府資料開放平臺，政府資料開放授權條款第 1 版）、臺灣證券交易所與證券櫃檯買賣中心 OpenAPI（收盤行情、除權除息預告、定期定額交易戶數）。</p>
<div class="card"><h3>📊 盤中即時折溢價（證交所官方）</h3><p>證交所「基本市況報導網站」ETF 專區有每檔 ETF 的盤中即時預估淨值與預估折溢價；預估折溢價超過 3%% 會以紅底標示。</p>
<a class="btn" href="%s" target="_blank" rel="noopener">前往證交所 ETF 淨值揭露專區 →</a></div>
<h2>什麼是折溢價？怎麼計算、怎麼看？</h2><div class="card"><article>
<p><b>折溢價 =（市價 − 淨值）÷ 淨值 × 100%%。</b>市價是你在交易所買賣的價格，淨值是 ETF 實際持有資產的價值。</p><p>計算範例：市價 50.5 元、淨值 50 元 →（50.5 − 50）÷ 50 × 100%% = <b>+1%%（溢價 1%%）</b>；市價 49.5 元、淨值 50 元 →（49.5 − 50）÷ 50 × 100%% = <b>−1%%（折價 1%%）</b>。</p>
<ul><li><b>溢價</b>：市價高於淨值，等於花比較多錢買到同樣的資產。等價格回到淨值附近時，可能產生額外損失。</li>
<li><b>折價</b>：市價低於淨值，常見於市場恐慌或流動性較差的 ETF。</li>
<li>一般來說 ±1%% 以內算正常；新上市、熱門題材、槓桿型或連結海外市場的 ETF 較容易出現大幅溢價。</li></ul></article></div>%s""" % (
        close_badge(t.get("date", ""), ctx.now), e(t.get("date", "-")), t.get("universe", "-"),
        ("，本站更新於 " + e(t["updated"])) if t.get("updated") else "", tables, e(ETF_MIS), ad_slot(ctx) + CLOSE_BADGE_JS)
    body += ('<h2>🌍 國外 ETF</h2><p class="mini">國外 ETF 目前沒有可免費商用的成交與折溢價資料，'
             '想看國外熱門標的請到 <a href="stocks.html">財經頁的「國內外熱門股關注度」</a>。</p>')
    return page(ctx, "etf.html", "ETF 折溢價排行與計算｜台股 ETF 淨值・配息頻率・法人籌碼", body,
                "ETF 折溢價怎麼算、怎麼看？每日台股 ETF 收盤折溢價排行（溢價、折價、成交值），附折溢價計算公式、淨值、配息頻率（月配・季配・半年配）、定期定額戶數與法人籌碼", aff_box(ctx, "etf", 3))

def fx_page(ctx, d):
    f = d.get("fx") or {}
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (e(r["cur"]), e(r["name"]), r["twd_per"]) for r in f.get("rates", []))
    body = ('<h1>今日匯率</h1><p class="sub">1 單位外幣可換新台幣（中間價參考）｜%s</p>%s<div class="card tbl"><table>'
            '<tr><th>幣別</th><th>名稱</th><th>新台幣</th></tr>%s</table></div><p class="mini">匯率資料：<a href="https://www.exchangerate-api.com" target="_blank" rel="noopener">Rates By Exchange Rate API</a></p><p class="note">實際換匯請以銀行牌告買賣價為準。</p>'
            % (e(f.get("updated", "")), note_stale(d, "fx"), rows))
    return page(ctx, "fx.html", "今日匯率｜美元・日圓・人民幣・歐元兌台幣", body, "主要外幣兌新台幣匯率", aff_box(ctx, "fx", 2))


def music_page(ctx, d):
    m = d.get("music") or {}

    def sub(x):
        return "%s · %s" % (x.get("artist") or "", x.get("genre") or "")
    body = ('<h1>本月流行歌曲排行榜</h1><p class="sub">Apple Music 熱門播放榜（台灣／美國），每日更新</p>%s'
            '<div class="grid"><div class="card"><h3>🇹🇼 國內｜Apple Music 台灣榜</h3>%s</div><div class="card"><h3>🌍 國外｜Apple Music 美國榜</h3>%s</div></div>'
            % (note_stale(d, "music"), _rank_list(m.get("zh", []), lambda x: ctx.apple(x["url"]), sub),
               _rank_list(m.get("en", []), lambda x: ctx.apple(x["url"]), sub)))
    return page(ctx, "music.html", "流行歌曲排行榜｜華語熱門歌曲・全球英文歌曲排行", body, "本月流行歌曲排行榜：台灣華語熱門歌曲與全球英文歌曲排行（Apple Music 熱門播放），每日更新", aff_box(ctx, "music", 2))


def books_page(ctx, d):
    b = d.get("books") or {}
    items = b.get("items", [])
    kind = "免費榜" if "top-free" in (b.get("source") or "") else "付費榜"
    if ctx.book("x"):  # 連到博客來等非 Apple 商店時，不使用 Apple 提供的封面圖
        items = [dict(x, img="") for x in items]
    body = ('<h1>電子書排行</h1><p class="sub">%s｜點書名可查看介紹</p>%s%s'
            % ("台灣%s＋美國付費榜，資料來源 Apple Books" % kind, note_stale(d, "books"),
               dual("Apple Books 台灣" + kind, _rank_list(items, lambda x: ctx.book(x["name"]) or ctx.apple(x["url"]), lambda x: x.get("artist") or ""),
                    "Apple Books 美國付費榜", _rank_list(b.get("world", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("artist") or "") if b.get("world") else "")))
    return page(ctx, "books.html", "電子書排行榜｜免費經典與國外暢銷書", body, "Apple Books 台灣與美國電子書排行榜，每天更新", aff_box(ctx, "books", 2))


def movies_page(ctx, d):
    m = d.get("movies") or {}

    def mlist(items):
        lis = []
        for x in items[:25]:
            img = pic(x, "電影海報")
            yt = "https://www.youtube.com/results?search_query=" + quote("%s trailer" % (x["name"] or ""))
            lis.append('<li><b>%d</b>%s<div class="t"><div>%s</div><small>%s</small>'
                       '<div class="mlinks"><a href="%s" target="_blank" rel="noopener">▶ 看預告片</a>'
                       '<a href="%s" target="_blank" rel="sponsored nofollow noopener">Apple TV 租借／購買 →</a></div></div></li>'
                       % (x["rank"], img, e(x["name"] or ""), e(x.get("genre") or ""), e(yt), e(ctx.apple(tv_movie_url(x["url"])) or "#")))
        return '<ol class="rank">%s</ol>' % "".join(lis)
    lis = []
    for x in m.get("items", [])[:25]:
        img = pic(x, "電影海報")
        yt = "https://www.youtube.com/results?search_query=" + quote("%s 預告" % (x["name"] or ""))
        lis.append('<li><b>%d</b>%s<div class="t"><div>%s</div><small>%s</small>'
                   '<div class="mlinks"><a href="%s" target="_blank" rel="noopener">▶ 看預告片</a>'
                   '<a href="%s" target="_blank" rel="sponsored nofollow noopener">Apple TV 租借／購買 →</a></div></div></li>'
                   % (x["rank"], img, e(x["name"] or ""), e(x.get("genre") or ""), e(yt), e(ctx.apple(tv_movie_url(x["url"])) or "#")))
    body = ('<style>.mlinks{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;margin-top:2px}</style>'
            '<h1>熱門電影排行</h1><p class="sub">Apple TV（iTunes）台灣電影銷售排行，每日更新</p>%s'
            '<p class="note">這是付費電影的排行榜：「看預告片」會在 YouTube 搜尋該片預告；完整電影需在 Apple TV 租借或購買後觀看'
            '（需登入 Apple 帳號，iPhone、iPad、Mac、Apple TV，以及部分智慧電視與瀏覽器可播放）。</p>'
            '%s' % (note_stale(d, "movies"), dual("Apple TV 台灣電影榜", '<ol class="rank">%s</ol>' % "".join(lis),
                                                 "Apple TV 美國電影榜（美國商店，台灣帳號可能無法租借）", mlist(m.get("world", [])) if m.get("world") else "")))
    return page(ctx, "movies.html", "熱門電影排行榜｜Apple TV 電影排行・預告片", body, "本週熱門電影排行榜：Apple TV（iTunes）台灣電影排行，附預告片與租借連結，每日更新", aff_box(ctx, "movies", 2))


def apps_page(ctx, d):
    a = d.get("apps") or {}
    body = ('<h1>熱門 App 與 Podcast 排行榜</h1><p class="sub">App Store 台灣免費榜、Apple Podcasts 台灣熱門榜</p>%s'
            '<h2>📱 免費 App</h2>%s<h2>🎙️ Podcast</h2>%s'
            % (note_stale(d, "apps"),
               dual("App Store 台灣", _rank_list(a.get("apps", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("genre") or "", 20, "App 圖示"),
                    "App Store 美國", _rank_list(a.get("apps_world", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("genre") or "", 20, "App 圖示") if a.get("apps_world") else ""),
               dual("Apple Podcasts 台灣", _rank_list(a.get("podcasts", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("artist") or "", 20, "Podcast 封面"),
                    "Apple Podcasts 美國", _rank_list(a.get("podcasts_world", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("artist") or "", 20, "Podcast 封面") if a.get("podcasts_world") else "")))
    return page(ctx, "apps.html", "熱門 App 排行榜｜iPhone 免費 App・Podcast 排行", body, "熱門 App 排行榜：App Store 台灣免費 App 與 Apple Podcasts 熱門節目排行，每日更新", aff_box(ctx, "apps", 2))


def post_card(p, pre=""):
    return ('<div class="card"><span class="tag">%s</span> <span class="mini">%s</span><h3><a href="%sblog/%s.html">%s</a></h3>'
            '<p class="mini">%s</p></div>' % (e(p.get("label", "")), e(p["date"]), pre, e(p["slug"]), e(p["title"]), e(p["excerpt"])))


HEALTH_CATS = [("diet", "🥗 健康飲食"), ("knowledge", "🏥 健康知識"), ("wellness", "🌿 養生保健")]


def health_links_html(ctx):
    out = []
    for k, t in HEALTH_CATS:
        items = [x for x in ctx.health_links if x.get("cat") == k]
        if not items:
            continue
        out.append('<h2 id="%s">%s</h2><div class="grid">%s</div>' % (k, t, "".join(
            '<div class="card"><span class="tag">%s</span><h3>%s</h3><p class="mini">%s</p>'
            '<a href="%s" target="_blank" rel="noopener">%s</a></div>'
            % (e(x.get("org") or ""), e(x["title"]), e(x.get("desc") or ""), e(x["url"]), e(x.get("label") or "前往官網 →"))
            for x in items)))
    if not out:
        return ""
    return ('<h2 style="margin-top:8px">醫院與政府衛教資源</h2><p class="sub">連到各醫院與衛生福利部的官方網站，內容著作權屬各機關所有；'
            '本站只提供連結，每天自動檢查連結是否有效。</p>%s' % "".join(out))


def quote_of_day(ctx, kind, back=0):
    """每日一句：依台灣日期輪替（同一天整天都是同一句）；back＝往前幾天。"""
    xs = (getattr(ctx, "quotes", None) or {}).get(kind) or []
    if not xs:
        return None
    n = ctx.now.date().toordinal() - back
    return xs[n % len(xs)]


def quote_html(ctx, full=True):
    """每日一句區塊：中華經典＋世界名言各一句，附出處與白話解釋。"""
    z, w = quote_of_day(ctx, "zh"), quote_of_day(ctx, "world")
    if not (z or w):
        return ""
    out = []
    if z:
        out.append('<div class="qt"><span class="qk">%s</span><p class="qx">「%s」</p><p class="qs">—— %s</p><p class="qm">%s</p></div>'
                   % (e(z.get("kind") or "中華經典"), e(z["text"]), e(z["src"]), e(z["mean"])))
    if w:
        out.append('<div class="qt"><span class="qk">世界名言</span><p class="qx">%s</p><p class="qz">%s</p><p class="qs">—— %s</p>%s</div>'
                   % (e(w["text"]), e(w["zh"]), e(w["src"]), '<p class="qm">%s</p>' % e(w["mean"]) if full else ""))
    return ('<style>.qt{padding:6px 0 10px;border-bottom:1px dashed var(--line)}.qt:last-child{border-bottom:0}'
            '.qk{display:inline-block;font-size:12px;padding:1px 8px;border-radius:999px;background:#e7f5f1;color:#0f766e}'
            '.qx{font-size:17px;font-weight:600;margin:6px 0 2px;line-height:1.6}.qz{margin:0 0 2px}.qs{font-size:13px;color:#6b7280;margin:0 0 4px}'
            '.qm{font-size:14px;margin:0;line-height:1.7}</style>' + "".join(out))


def health_page(ctx, posts):
    hp = [p for p in posts if p.get("cat") == "health"]
    chips = "".join('<a class="chip" href="rankings.html#%s">%s</a>' % (k, t) for k, t in (
        ("health_topic_tw", "🩺 熱門健康話題"), ("health_food_tw", "🥗 養生食材・保健食品"), ("health_workout_tw", "🏃 運動健身"),
        ("health_diet_tw", "🍱 熱門飲食法"), ("health_relax_tw", "😴 睡眠・紓壓")))
    rank = ('<div class="card"><h3>📊 健康生活大小事排行榜</h3><p class="mini">國內外大家最關心的健康話題、養生食材、運動、飲食法與紓壓方式，每天更新</p>'
            '<div class="chips" style="display:flex;flex-wrap:wrap;gap:8px">%s<a class="chip" href="rankings.html#g-health">看全部國內外排行 →</a></div></div>'
            '<style>.chip{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:14px;color:var(--ink)}</style>' % chips)
    qa = ""
    if quote_html(ctx):
        prev = [quote_of_day(ctx, "zh", k) for k in range(1, 7)]
        qa = ('<div class="card" id="quote"><h3>📜 每日一句・生活座右銘</h3><p class="mini">古聖先賢名句、詩詞、諺語與世界名言，每天更新</p>%s'
              '<details style="margin-top:8px"><summary class="mini">前幾天的名句</summary><ul class="lst">%s</ul></details></div>'
              % (quote_html(ctx), "".join('<li>「%s」<small>%s・%s</small></li>' % (e(q["text"]), e(q["src"]), e(q["mean"])) for q in prev if q)))
    body = ('<h1>健康小百科</h1><p class="sub">日常保健知識與醫院、政府的官方衛教資源</p>' + qa + rank + '%s'
            '%s<p class="note">本區內容為一般衛教資訊，不能取代醫師診斷；如有身體不適請諮詢醫師。</p>'
            % (health_links_html(ctx), ('<h2>本站健康文章</h2><div class="grid">%s</div>' % "".join(post_card(p) for p in hp)) if hp else ""))
    return page(ctx, "health.html", "健康小百科｜飲食營養・醫院衛教資訊", body, "日常保健、睡眠、飲食與運動小知識", aff_box(ctx, "health", 3))


def blog_index(ctx, posts):
    body = '<h1>專欄文章</h1><p class="sub">理財、健康、生活文藝，站長每週精選</p><div class="grid">%s</div>' % "".join(post_card(p, "../") for p in posts)
    return page(ctx, "blog/index.html", "專欄文章", body, "理財、健康、生活專欄", aff_box(ctx, "blog", 2))


# ---- 手寫文章的簡易 Markdown：**粗體**、[文字](https://網址)、單獨一行的 ![說明](https://圖片網址) ----
_MD_IMG = re.compile(r"^!\[([^\]]*)\]\((https?://[^\s)]+)\)$")
_MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
_MD_BOLD = re.compile(r"\*\*(.+?)\*\*")
_MD_REL_LINK = re.compile(r"\[([^\]]+)\]\(((?:\.\./)?[a-z0-9][a-z0-9_/-]*\.html(?:#[a-z0-9_-]+)?)\)")


def md_inline(text):
    t = e(text)
    t = _MD_LINK.sub(lambda m: ('<a href="%s">%s</a>' if "yours-news.com" in m.group(2).split("/")[2] else  # 站內連結：一般連結，利於 SEO
                                '<a href="%s" target="_blank" rel="sponsored nofollow noopener">%s</a>') % (m.group(2), m.group(1)), t)
    # 站內相對連結（例如 ../top10.html）：以前不會轉換，頁面上直接露出 Markdown 原文
    t = _MD_REL_LINK.sub(lambda m: '<a href="%s">%s</a>' % (m.group(2), m.group(1)), t)
    return _MD_BOLD.sub(r"<b>\1</b>", t)


def md_para(text):
    m = _MD_IMG.match(text.strip())
    if m:
        return '<p><img loading="lazy" src="%s" alt="%s" style="max-width:100%%;border-radius:12px"></p>' % (e(m.group(2)), e(m.group(1)))
    return "<p>%s</p>" % md_inline(text)


def article_page(ctx, p):
    secs = []
    for s in p["sections"]:
        head = "<h2>%s</h2>" % e(s["heading"]) if s.get("heading") else ""
        if s.get("blocks"):  # 手寫文章：段落和條列照原稿順序顯示
            secs.append(head + "".join(md_para(v) if k == "p" else "<%s>%s</%s>" % (k, "".join("<li>%s</li>" % md_inline(t) for t in v), k)
                                       for k, v in s["blocks"]))
            continue
        tips = ("<ul>%s</ul>" % "".join("<li>%s</li>" % md_inline(t) for t in s.get("tips", []))) if s.get("tips") else ""
        secs.append("%s%s%s" % (head, "".join(md_para(x) for x in s["paragraphs"]), tips))
    mid = len(secs) // 2
    inline = aff_box(ctx, "blog", 3, p.get("product_ids") or None) if p.get("product_ids") else ""
    body = ('<article><span class="tag">%s</span> <span class="mini">%s</span><h1>%s</h1><p class="sub">%s</p>%s%s%s%s</article>'
            '<p class="note">本文內容僅供參考。%s</p>'
            % (e(p.get("label", "")), e(p["date"]), e(p["title"]), e(p["excerpt"]), "".join(secs[:mid]),
               ad_slot(ctx) + ('<h2>🛒 本文相關推薦</h2><div class="grid">%s</div>' % inline if inline else ""),
               "".join(secs[mid:]), "",
               "內容不構成投資建議。" if p.get("cat") == "finance" else ("如有健康疑慮請諮詢醫師。" if p.get("cat") == "health" else "")))
    side = aff_box(ctx, p.get("cat", "blog"), 2, exclude=p.get("product_ids") or ())
    return page(ctx, "blog/%s.html" % p["slug"], p["title"], body, p["excerpt"], side)


# ------------------------------------------------------- 10 大熱門 ----
def _views(n):
    if not n:
        return ""
    if n >= 1e8:
        return "%.1f 億次觀看" % (n / 1e8)
    if n >= 1e4:
        return "%.1f 萬次觀看" % (n / 1e4)
    return "{:,} 次觀看".format(n)


def top10_sets(d):
    """回傳 [(key, 標題, 圖示, 說明, items, 副標函式)]，沒有資料的榜單不列出。"""
    yt, dr, ls = d.get("youtube") or {}, d.get("drama") or {}, d.get("lifestyle") or {}
    dr = dict(dr, items=[dict(x, url="https://www.google.com/search?q=" + quote((x.get("name") or "") + " Netflix"))
                         for x in dr.get("items", [])])  # 舊資料的 netflix.com/search 連結需登入
    sets = [
        ("yt", "YouTube 熱門影片", "▶️", "YouTube 台灣發燒影片，依觀看熱度排序", yt.get("videos", []),
         lambda x: "%s · %s" % (x.get("artist") or "", _views(x.get("views")))),
        ("ytm", "YouTube 熱門音樂", "🎵", "YouTube 台灣熱門音樂影片", yt.get("music", []),
         lambda x: "%s · %s" % (x.get("artist") or "", _views(x.get("views")))),
        ("yt_world", "國外 YouTube 熱門影片", "🌐", "YouTube 美國發燒影片", yt.get("videos_world", []),
         lambda x: "%s · %s" % (x.get("artist") or "", _views(x.get("views")))),
        ("ytm_world", "國外 YouTube 熱門音樂", "🎶", "YouTube 美國熱門音樂影片", yt.get("music_world", []),
         lambda x: "%s · %s" % (x.get("artist") or "", _views(x.get("views")))),
        ("drama", "Netflix 台灣熱門影集", "📺", "Netflix 官方每週 Top 10（%s 當週）" % dr.get("week", ""), dr.get("items", []),
         lambda x: " · ".join(t for t in (x.get("season"), "上榜第 %d 週" % x["weeks"] if x.get("weeks") else "") if t)),
        ("drama_world", "Netflix 全球熱門影集", "🌍", "Netflix 官方每週全球 Top 10（英語＋非英語合併，%s 當週）" % dr.get("global_week", ""),
         dr.get("global_items", []),
         lambda x: " · ".join(t for t in (x.get("season"), x.get("lang"), "上榜第 %d 週" % x["weeks"] if x.get("weeks") else "") if t)),
        ("shorts_tw", "國內熱門短片", "📱", "YouTube 台灣發燒榜中 3 分鐘以內的影片（TikTok 沒有開放可商用的排行資料，所以用 YouTube）",
         ls.get("shorts_tw", []), lambda x: "%s · %s" % (x.get("artist") or "", _views(x.get("views")))),
        ("shorts_world", "國外熱門短片", "🌐", "YouTube 美國發燒榜中 3 分鐘以內的影片", ls.get("shorts_world", []),
         lambda x: "%s · %s" % (x.get("artist") or "", _views(x.get("views")))),
        ("english", "英文學習影片排行", "🔤", "YouTube 台灣近 14 天最多觀看的英文學習影片", ls.get("english", []),
         lambda x: "%s · %s" % (x.get("artist") or "", _views(x.get("views")))),
    ]
    return [z for z in sets if z[4]]


def _top_list(items, sub, k=10, extra=None):
    lis = []
    for x in items[:k]:
        img = pic(x)
        more = extra(x) if extra else ""
        lis.append('<li><b>%d</b>%s<div class="t"><div><a href="%s" target="_blank" rel="noopener">%s</a></div><small>%s</small>%s</div></li>'
                   % (x["rank"], img, e(x["url"]), e(x["name"] or ""), e(sub(x)), more))
    return '<ol class="rank">%s</ol>' % "".join(lis)


def anime_picks_html(ctx):
    out = []
    for kind, title in (("jp", "🍿 日本動畫推薦"), ("cn", "🐉 國漫推薦（中國動畫）")):
        items = [x for x in ctx.anime if x.get("kind") == kind and x.get("title")]
        if not items:
            continue
        lis = []
        for x in items:
            links = "".join('<a href="%s" target="_blank" rel="noopener">%s →</a>' % (e(l["url"]), e(l["label"]))
                            for l in x.get("links", []) if str(l.get("url", "")).startswith("https://") and l.get("label"))
            lis.append('<li><div class="t"><div><b>%s</b> <small>%s</small></div><small>%s</small>%s%s<div class="mlinks">%s</div></div></li>'
                       % (e(x["title"]), e(x.get("alt") or ""), e(x.get("desc") or ""),
                          ('<br><small>%s</small>' % e(x["producer"])) if x.get("producer") else "",
                          ('<br><small>⚠️ %s</small>' % e(x["note"])) if x.get("note") else "", links))
        out.append('<div class="card" id="anime-%s"><h3>%s</h3><p class="mini">站長推薦，不是排行；不提供盜版連結</p><ul class="rank">%s</ul></div>'
                   % (kind, title, "".join(lis)))
    return "".join(out)


def top10_page(ctx, d):
    sets = top10_sets(d)
    cards = "".join('<div class="card" id="%s"><h3>%s %s</h3><p class="mini">%s</p>%s</div>'
                    % (k, ic, e(t), e(desc), _top_list(items, sub))
                    for k, t, ic, desc, items, sub in sets)
    cards += anime_picks_html(ctx)
    body = ('<h1>10 大熱門：影片、音樂、動漫、追劇</h1><p class="sub">每日自動更新｜點標題前往官方平台觀看</p>%s'
            '<style>.mlinks{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;margin-top:4px}</style><div class="grid">%s</div>%s<p class="note">排行資料來自 YouTube、MyAnimeList（Jikan API）／AniList與 Netflix Top 10 官方公開資料，'
            '僅列標題並連結至原平台，著作權屬原權利人所有。</p>'
            % ("".join(note_stale(d, k) for k in ("youtube", "drama")),
               cards or '<p class="mini">排行資料準備中。</p>', ad_slot(ctx)))
    return page(ctx, "top10.html", "10 大熱門影片・音樂・動漫・Netflix 追劇排行", body,
                "YouTube 熱門影片與音樂、本季熱門動漫、Netflix 台灣熱門影集排行", aff_box(ctx, "movies", 2))


# ------------------------------------------------------------ 優惠活動 ----
DEAL_CATS = [("anniversary", "🇹🇼 國內｜🎉 百貨週年慶", "全台百貨公司週年慶檔期"), ("mart", "🇹🇼 國內｜🛒 量販賣場特惠", "好市多、全聯、大全聯、萬家福、愛買"),
             ("online", "🇹🇼 國內｜🛍️ 電商購物節", "蝦皮、momo、PChome 等大促"),
             ("intl", "🌍 國外｜百貨・購物節優惠", "日本福袋、韓國購物季、歐美黑五與節禮日等"),
             ("food", "🍜 食", "美食外送、餐廳、超市"), ("clothing", "👕 衣", "服飾、鞋包、美妝"),
             ("home", "🏠 住", "家電、家具、住宿"), ("travel", "✈️ 行", "機票、交通、旅遊"),
             ("fun", "🎮 娛樂", "影音、遊戲、票券")]


def active_deals(ctx):
    """進行中的活動，依結束日由近到遠排序；沒有結束日的放最後。"""
    today = ctx.now.strftime("%Y-%m-%d")
    out = []
    for x in ctx.deals:
        if not (x.get("title") and str(x.get("url", "")).startswith(("https://", "http://"))):
            continue
        if x.get("start") and x["start"] > today:
            continue
        if x.get("end") and x["end"] < today:
            continue
        out.append(x)
    return sorted(out, key=lambda x: x.get("end") or "9999-12-31")


def upcoming_deals(ctx, days=45):
    """尚未開始、但 days 天內會開始的活動，依開始日排序。"""
    from datetime import timedelta
    today = ctx.now.strftime("%Y-%m-%d")
    lim = (ctx.now + timedelta(days=days)).strftime("%Y-%m-%d")
    return sorted([x for x in ctx.deals if x.get("start") and today < x["start"] <= lim and x.get("title")
                   and str(x.get("url", "")).startswith("https://")], key=lambda x: x["start"])


def _deal_left(ctx, x):
    if x.get("start") and x["start"] > ctx.now.strftime("%Y-%m-%d"):
        from datetime import date
        n = (date.fromisoformat(x["start"]) - ctx.now.date()).days
        return ("%d 天後開始" % n, "")
    if not x.get("end"):
        return "長期活動", ""
    from datetime import date
    n = (date.fromisoformat(x["end"]) - ctx.now.date()).days
    if n <= 0:
        return "今天最後一天", "hot"
    return ("剩 %d 天" % n, "hot" if n <= 3 else "")


def _deal_card(ctx, x):
    left, hot = _deal_left(ctx, x)
    rel = "sponsored nofollow noopener" if x.get("affiliate") else "noopener"
    when = ("%s ～ %s" % (x.get("start") or "即日起", x.get("end") or "售完為止")) if (x.get("start") or x.get("end")) else "長期（以官網當期公告為準）"
    code = ('<p class="mini">優惠碼：<b>%s</b></p>' % e(x["code"])) if x.get("code") else ""
    auto = (' <span class="tag" title="每日自動搜尋整理，內容以官方公告為準">自動整理</span>' if x.get("auto") else
            (' <span class="tag">%s</span>' % e(x["region"]) if x.get("region") else ""))
    if x.get("estimate"):
        auto += ' <span class="tag" title="依前一年檔期推算，官方尚未公布">預估檔期</span>'
    elif x.get("verified"):
        auto += ' <span class="tag" style="color:#047857;border-color:#6ee7b7" title="%s 由程式自動讀取官網確認">官網確認 ✓</span>' % e(x["verified"])
    tpl = ('<div class="card deal"><div class="dh"><span><span class="tag">%s</span>' + auto.replace("%", "%%") + '</span><span class="left %s">%s</span></div>'
           '<h3>%s</h3><p class="mini">%s</p>%s<p class="mini">活動期間：%s</p>'
           '<a class="btn" href="%s" target="_blank" rel="%s">%s →</a></div>')
    return tpl % (e(x.get("store") or ""), hot, e(left), e(x["title"]), e(x.get("desc") or ""), code, e(when),
                  e(x["url"]), rel, "前往活動頁（推廣連結）" if x.get("affiliate") else ("前往官方網站" if x.get("curated") else "前往官方活動頁"))


def deals_page(ctx):
    deals = active_deals(ctx) + upcoming_deals(ctx)
    secs, tab_list = [], []
    for k, t, sub in DEAL_CATS:
        items = [x for x in deals if x.get("cat") == k]
        if not items:  # 沒有活動的分類不顯示，避免空白區塊
            continue
        tab_list.append('<a href="#%s">%s</a>' % (k, t))
        secs.append('<h2 id="%s">%s <span class="mini">%s</span></h2><div class="grid">%s</div>'
                    % (k, t, e(sub), "".join(_deal_card(ctx, x) for x in items)))
    today = ctx.now.strftime("%Y-%m-%d")
    past = sorted([x for x in getattr(ctx, "calendar", []) if x.get("cat") == "anniversary" and not x.get("estimate")
                   and x.get("end") and x["end"] < today and x["start"][:4] == today[:4]],
                  key=lambda x: x["start"])
    if past:
        secs.append('<details class="card"><summary><b>📅 %s 年已結束的百貨週年慶（%d 檔，明年可參考）</b></summary><table class="tbl"><tr><th>百貨</th><th>地區</th><th>檔期</th></tr>%s</table></details>'
                    % (past[0]["start"][:4], len(past), "".join(
                        '<tr><td><a href="%s" target="_blank" rel="noopener">%s</a></td><td>%s</td><td>%s ～ %s</td></tr>'
                        % (e(x["url"]), e(x["title"].replace(" 週年慶", "")), e(x.get("region") or ""), x["start"][5:].replace("-", "/"), x["end"][5:].replace("-", "/"))
                        for x in past)))
    tabs = "".join(tab_list)
    if not secs:
        secs.append('<p class="mini">目前沒有整理到進行中的活動，可先到下方購物平台官網查看。</p>')
    shops = "".join('<a href="%s" target="_blank" rel="%snoopener">%s</a>' % (e(s["url"]), "sponsored nofollow " if s.get("sponsored") else "", e(s["name"]))
                    for s in ctx.site.get("shortcuts", []) if s["url"].startswith("http"))
    body = ('<style>.deal .dh{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}'
            '.deal .left{font-size:12px;color:var(--mute)}.deal .left.hot{color:var(--up);font-weight:700}'
            '.tabs{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}.tabs a{padding:4px 12px;border:1px solid var(--line);border-radius:999px;font-size:14px}'
            '.tbl{width:100%%;border-collapse:collapse;margin-top:8px;font-size:14px}.tbl td,.tbl th{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left}details summary{cursor:pointer}.shops{display:flex;gap:8px;flex-wrap:wrap}.shops a{padding:4px 12px;background:var(--card);border:1px solid var(--line);border-radius:8px;font-size:14px}</style>'
            '<h1>優惠活動：百貨週年慶・量販特惠・電商購物節</h1><p class="sub">整理全台百貨週年慶檔期、量販賣場與電商大促，依結束日排序，過期自動下架；45 天內即將開始的活動也會先列出</p>'
            '<div class="tabs">%s</div>%s<p class="note">活動內容與期間以各商家官方公告為準，本站僅整理連結；週年慶檔期整理自各大媒體報導的館方公告，各分館可能不同。標示「自動整理」的活動由程式每日搜尋官方網站整理，可能有疏漏。標示「推廣連結」的連結為聯盟行銷連結，透過它購買本站可能獲得佣金，不影響您的價格。</p>'
            '<h2>常用購物與旅遊平台</h2><p class="mini">到官網看最新優惠：</p><div class="shops">%s</div>%s'
            % (tabs, "".join(secs), shops, ad_slot(ctx)))
    return page(ctx, "deals.html", "百貨週年慶檔期與優惠活動｜量販特惠・雙 12 購物節", body,
                "全台百貨公司週年慶檔期一覽（新光三越、SOGO、遠百、漢神…），好市多、全聯、萬家福量販特惠與蝦皮、momo 雙 12 購物節", aff_box(ctx, "home", 2))


# ------------------------------------------------- 美食・運動・旅遊排行 ----
OGDL = ('資料來源：交通部觀光署「歷年國內主要觀光遊憩據點遊客人數月別統計」，依'
        '<a href="https://data.gov.tw/license" target="_blank" rel="noopener">政府資料開放授權條款－第 1 版</a>使用。')


def _yt_card(title, sub, items, empty, cid=""):
    return ('<div class="card"%s><h3>%s</h3><p class="mini">%s</p>%s</div>'
            % (' id="%s"' % cid if cid else "", title, sub, _top_list(items, lambda x: "%s · %s" % (x.get("artist") or "", _views(x.get("views"))))
               if items else '<p class="mini">%s</p>' % empty))


def _ev_when(x):
    s, en = x["start"][5:].replace("-", "/"), x["end"][5:].replace("-", "/")
    return s if s == en else "%s～%s" % (s, en)


def events_html(ev, k=10):
    items = (ev or {}).get("items", [])[:k]
    if not items:
        return '<p class="mini">活動資料準備中。</p>'
    return '<ol class="rank">%s</ol>' % "".join(
        '<li><b>%d</b><div class="t"><div><a href="%s" target="_blank" rel="noopener">%s</a> <span class="tag">%s</span></div>'
        '<small>📅 %s ・ 📍 %s%s</small></div></li>'
        % (x["rank"], e(x["url"]), e(x["name"]), "國外" if x.get("intl") else "國內", e(_ev_when(x)), e(x.get("place") or "台灣"),
           "" if x.get("official") else " ・ 點標題搜尋活動資訊")
        for x in items)


def popular_page(ctx, d):
    sp, lf = d.get("spots") or {}, d.get("lifestyle") or {}
    spots = sp.get("items", [])
    spot_html = ('<ol class="rank">%s</ol>' % "".join(
        '<li><b>%d</b><div class="t"><div>%s</div><small>%s · 全年 %s 人次</small>'
        '<div class="mlinks"><a href="%s" target="_blank" rel="noopener">在 Google 地圖查看 →</a></div></div></li>'
        % (x["rank"], e(x["name"]), e(x.get("city") or ""), "{:,}".format(x["visitors"]), e(x["url"]))
        for x in spots)) if spots else '<p class="mini">資料準備中。</p>'
    no_key = "YouTube 排行設定完成後會自動顯示。"
    body = ('<style>.mlinks{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;margin-top:2px}</style>'
            '<h1>美食排行榜・運動・旅遊熱門排行</h1><p class="sub">每日自動更新｜點標題前往原平台</p>%s'
            '<div class="grid">'
            '<div class="card" id="events"><h3>🎉 近期國內外假日熱門活動</h3><p class="mini">國內：交通部觀光署活動資料（30 天內開始或進行中）；國外：本站整理官方公告。日期以主辦單位公告為準</p>%s'
            '<p class="mini" style="margin-top:8px">🏨 要去國內活動順便過夜？<a href="https://buyforfun.biz/3aqGY" target="_blank" rel="sponsored nofollow noopener">到 PChome 旅遊找飯店、景點票券 →</a>'
            ' <span class="tag">贊助連結</span>（前往 PChome 旅遊首頁，價格與房況以該站為準）</p></div>'
            '<div class="card" id="travel"><h3>✈️ 台灣最熱門景點 Top 10</h3><p class="mini">%s 年全年遊客人次，交通部觀光署統計，每年更新</p>%s<p class="mini">%s</p></div>'
            '%s%s%s</div>%s'
            '<p class="note">影片排行來自 YouTube 公開資料（美食、旅遊為近 7 天台灣觀看次數最多的影片，運動為 YouTube 台灣運動類發燒影片），'
            '僅列標題並連結至 YouTube 觀看。目前沒有可合法商用的餐廳人氣資料，因此美食只提供影片排行。</p>'
            % ("".join(note_stale(d, k) for k in ("spots", "lifestyle")), events_html(d.get("events")), e(str(sp.get("year") or "")), spot_html, OGDL,
               _yt_card("🍜 美食熱門影片", "近 7 天台灣觀看次數最多", lf.get("food", []), no_key, "yt_food"),
               _yt_card("⚽ 運動熱門影片", "YouTube 台灣運動類發燒影片", lf.get("sports", []), no_key, "yt_sports"),
               _yt_card("🧳 旅遊熱門影片", "近 7 天台灣觀看次數最多", lf.get("travel", []), no_key, "yt_travel"),
               "<h2>🌍 國外熱門排行</h2>" + pv_pair(ctx, d, "mustsee").replace('<div class="grid">', '<div class="grid" id="travel_world">', 1)
               + '<div class="grid">%s%s%s</div>' % (
                   _yt_card("🍔 國外美食熱門影片", "近 7 天美國觀看次數最多", lf.get("food_world", []), no_key, "yt_food_world"),
                   _yt_card("🏈 國外運動熱門影片", "YouTube 美國運動類發燒影片", lf.get("sports_world", []), no_key, "yt_sports_world"),
                   _yt_card("🗽 國外旅遊熱門影片", "近 7 天美國觀看次數最多", lf.get("travel_world", []), no_key, "yt_travel_world"))
               + ad_slot(ctx)))
    return page(ctx, "popular.html", "美食排行榜｜熱門美食影片・運動・旅遊景點排行", body,
                "美食排行榜：台灣近 7 天最熱門美食影片，以及運動、旅遊熱門影片與景點遊客人次排行", aff_box(ctx, "home", 2))


# ------------------------------------------------------------- 季節限定賞景 ----
SEASON_SOON = 45  # 幾天內開始算「快到了」


def season_state(x, today):
    """回傳 (狀態, 天數)：now＝正當季（剩幾天）、soon＝快到了（幾天後開始）、off＝其他。支援跨年（12-20～01-31）。"""
    from datetime import date as _d
    best = None
    for y in (today.year - 1, today.year, today.year + 1):
        a = _d(y, *map(int, x["s"].split("-")))
        b = _d(y + (x["e"] < x["s"]), *map(int, x["e"].split("-")))
        if a <= today <= b:
            return "now", (b - today).days
        if a > today and best is None:
            best = (a - today).days
    return ("soon" if best <= SEASON_SOON else "off"), best


def season_items(cfg, region, today, state=None):
    """有季節的景點，依「正當季（快結束的先）→ 快到了 → 其他（近的先）」排序。"""
    out = []
    for g in cfg.get("groups", []):
        for x in g.get(region, []):
            if x.get("s"):
                st, n = season_state(x, today)
                out.append(dict(x, st=st, n=n, label=g["label"], key=g["key"]))
    out.sort(key=lambda x: ({"now": 0, "soon": 1, "off": 2}[x["st"]], x["n"]))
    return [x for x in out if state is None or x["st"] == state]


def _season_li(x):
    md = lambda t: "%d/%d" % tuple(map(int, t.split("-")))  # noqa: E731
    badge = ""
    if x.get("st"):
        t = {"now": "🟢 正當季", "soon": "🟡 快到了", "off": "⚪ 還沒到"}[x["st"]]
        badge = '<span class="sst %s">%s</span>' % (x["st"], t)
    when = "約 %s～%s" % (md(x["s"]), md(x["e"])) if x.get("s") else ""
    return ('<li><div class="t"><div class="ssh"><span>%s%s</span>%s</div><small>%s</small>%s'
            '<div class="mlinks"><a href="https://www.google.com/maps/search/?api=1&amp;query=%s" target="_blank" rel="noopener">📍 Google 地圖</a></div></div></li>'
            % (e(x["name"]), (' <span class="tag">%s</span>' % e(x["sub"])) if x.get("sub") else "", badge,
               e("｜".join(t for t in (x.get("place"), when) if t)), ('<p class="ssn">%s</p>' % e(x["note"])) if x.get("note") else "",
               quote(x.get("q") or x["name"])))


def _season_list(items, empty=""):
    return '<ul class="rank ss">%s</ul>' % "".join(_season_li(x) for x in items) if items else '<p class="mini">%s</p>' % empty


def _season_dates(cfg, today):
    """接下來的滿月（賞月）與新月、流星雨（觀星）。"""
    from datetime import date as _d
    t = today.isoformat()
    wk = lambda x: "%s（%s）" % (x.replace("-", "/"), "一二三四五六日"[_d.fromisoformat(x).weekday()])  # noqa: E731
    full = [x for x in cfg.get("full", []) if x >= t][:4]
    new = [x for x in cfg.get("new", []) if x >= t][:4]
    met = [m for m in cfg.get("meteor", []) if m[0] >= t]
    ma = cfg.get("midautumn", "")
    moon = '<p class="ssd"><b>接下來的滿月：</b>%s</p>' % "、".join(wk(x) for x in full) if full else ""
    if ma >= t:
        moon += '<p class="ssd"><b>中秋節：</b>%s</p>' % wk(ma)
    star = '<p class="ssd"><b>最適合看星星的新月：</b>%s，前後一週都不錯</p>' % "、".join(wk(x) for x in new) if new else ""
    if met:
        star += '<div class="ssd"><b>流星雨高峰：</b><ul>%s</ul></div>' % "".join("<li>%s %s：%s</li>" % (wk(a), e(b), e(c)) for a, b, c in met)
    return {"moon": moon, "star": star}


def seasons_page(ctx):
    from util import config
    c = config("seasons.json") or {}
    today = ctx.now.date()
    pick = lambda r, st: season_items(c, r, today, st)  # noqa: E731
    dates = _season_dates(c, today)
    secs = ""
    for g in c.get("groups", []):
        def lst(r, g=g):
            if g["key"] == "moon":
                return _season_list(g.get(r, []))
            return _season_list([x for x in season_items(c, r, today) if x["key"] == g["key"]])
        secs += '<h2 id="%s">%s</h2>%s%s' % (e(g["key"]), e(g["title"]), dates.get(g["key"], ""),
                                            dual(g["label"] + "景點", lst("tw"), g["label"] + "景點", lst("world")))
    chips = "".join('<a class="chip" href="#%s">%s</a>' % (e(k), e(t)) for k, t in
                    [("now", "🟢 現在正當季"), ("soon", "🟡 快到了")] + [(g["key"], g["title"]) for g in c.get("groups", [])])
    src = "、".join('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(u), e(t)) for t, u in c.get("sources", []))
    body = ('<style>.ss .t div{white-space:normal}.ss .tag{white-space:nowrap;display:inline-block}.ssh{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}.ssn{margin:2px 0;font-size:14px}'
            '.sst{flex:none;font-size:12px;font-weight:700;border-radius:999px;padding:2px 9px;background:var(--line);color:var(--ink)}.sst.now{background:#dcfce7;color:#14532d}.sst.soon{background:#fef3c7;color:#78350f}'
            '.ssd{font-size:15px;margin:0 0 10px}.ssd ul{margin:4px 0;padding-left:20px}.mlinks{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;margin-top:2px}'
            '.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}.chip{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:14px;color:var(--ink)}</style>'
            '<h1>季節限定賞景：賞花、賞楓、賞月、看星空</h1>'
            '<p class="sub">錯過要等明年！每天依日期自動排出現在正當季的國內外景點｜資料整理至 %s</p><div class="chips">%s</div>'
            '<p class="note">日期是往年大約的時間，實際花況、楓況受天氣影響，每年可能差一到兩週。<b>出發前請先查景點官網公告</b>，山區另外注意交通管制與天氣。順序依季節遠近，不是人氣排名。</p>'
            '<h2 id="now">🟢 現在正當季</h2>%s<h2 id="soon">🟡 %d 天內開始</h2>%s%s%s'
            '<p class="mini">花期與楓期參考：%s，並比對多家旅遊網站整理。滿月、新月日期為台灣時間，由天文星曆計算。</p>'
            % (e(c.get("updated", "")), chips,
               dual("現在去看", _season_list(pick("tw", "now"), "目前沒有收錄正當季的景點。"), "現在去看", _season_list(pick("world", "now"), "目前沒有收錄正當季的景點，先看下面的「%d 天內開始」或各分類提早規劃。" % SEASON_SOON)),
               SEASON_SOON,
               dual("可以開始規劃", _season_list(pick("tw", "soon"), "近期沒有新的花季或楓季開始。"), "可以開始規劃", _season_list(pick("world", "soon"), "近期沒有新的花季或楓季開始。")),
               ad_slot(ctx), secs, src))
    return page(ctx, "seasons.html", "季節限定賞景｜賞花・賞楓・賞月・觀星景點與最佳時間", body,
                "國內外賞花、賞楓、賞月、看星空景點與最佳時間，每天自動標示現在正當季和快開始的地點，附 2027 年滿月、新月與流星雨日期", aff_box(ctx, "home", 2))


# ------------------------------------------------------------- 熱門工作排行榜 ----
def _job_new(x, pt=False):
    n = (x.get("newpt") if pt else None) or x.get("new")
    if not n or not n.get("url", "").startswith("https://job.taiwanjobs.gov.tw/"):
        return ""
    return ('<div class="mlinks"><a href="%s" target="_blank" rel="noopener">📋 台灣就業通最新%s職缺：%s（%s）%s →</a></div>'
            % (e(n["url"]), "兼職" if pt and x.get("newpt") else "", e(n["title"]), e(n["city"]), (" " + e(n["sal"])) if n.get("sal") else ""))


def _job_list(items, kind):
    out = []
    for x in items:
        if kind == "pay":
            info = "起薪中位數 %s%s・%s 筆職缺" % (x["lo"], "（上限中位數 %s）" % x["hi"] if x.get("hi") else "", "{:,}".format(x["n"]))
        elif kind == "part":
            info = "兼職 %s 筆%s・全職兼職合計徵才 %s 人" % ("{:,}".format(x["pt"]), "・時薪中位數 %d 元" % x["hr"] if x.get("hr") else "", "{:,}".format(x["p"]))
        else:
            sal = ("%s～%s" % (x["lo"].replace(" 萬", ""), x["hi"]) if x.get("hi") and x["hi"] != x["lo"] else x["lo"]) if x.get("lo") else ""
            info = "徵才 %s 人・%s 筆職缺%s・多在%s" % ("{:,}".format(x["p"]), "{:,}".format(x["n"]), "・月薪中位數 %s" % sal if sal else "", "、".join(x.get("cities") or []))
        out.append('<li><b>%d</b><div class="t"><div><a href="%s" target="_blank" rel="noopener">%s</a> <span class="jtag">%s</span></div><small>%s</small>%s</div></li>'
                   % (x["rank"], e(_sq(x["name"] + " 職缺")), e(x["name"]), e(x.get("big") or ""), info, _job_new(x, kind == "part")))
    return '<ol class="rank">%s</ol>' % "".join(out)


def _share_list(items):
    top = max([x["pct"] for x in items] or [1])
    return '<ol class="rank">%s</ol>' % "".join(
        '<li><b>%d</b><div class="t"><div>%s</div><small>徵才 %s 人・占 %s%%</small><div class="jbar"><i style="width:%.0f%%"></i></div></div></li>'
        % (x["rank"], e(x["name"]), "{:,}".format(x["p"]), x["pct"], x["pct"] * 100 / top) for x in items)


def _bls_list(items, most=False):
    return '<ol class="rank">%s</ol>' % "".join(
        '<li><b>%d</b><div class="t"><div><a href="%s" target="_blank" rel="noopener">%s</a> <span class="jtag">%s</span></div><small>%s10 年成長 %s%%・年薪中位數 US$%s</small></div></li>'
        % (i + 1, e(_sq(x["en"] + " career outlook")), e(x["name"]), e(x["en"]), ("新增 %s 萬個工作・" % ("%.1f" % (x["add"] / 10)).rstrip("0").rstrip(".")) if most else "",
           x["pct"], "{:,}".format(x["wage"])) for i, x in enumerate(items))


def _job_cards(ctx, d):
    from util import config
    j, w = d.get("jobs") or {}, config("jobs_world.json") or {}
    lists = {x["key"]: x for x in (d.get("rankings") or {}).get("lists", [])}
    tw = []
    if j.get("demand"):
        tw.append('<div class="card" id="job_demand"><h3>🔥 徵才人數最多的工作</h3><p class="mini">全國有效職缺的徵才人數加總</p>%s</div>' % _job_list(j["demand"], "demand"))
    if j.get("pay"):
        tw.append('<div class="card" id="job_pay"><h3>💰 起薪最高的工作</h3><p class="mini">月薪職缺的薪資下限中位數（至少 15 筆職缺）</p>%s</div>' % _job_list(j["pay"], "pay"))
    if j.get("part"):
        tw.append('<div class="card" id="job_part"><h3>⏰ 兼職職缺最多的工作</h3><p class="mini">兼職（部分工時）職缺筆數</p>%s</div>' % _job_list(j["part"], "part"))
    if j.get("big"):
        tw.append('<div class="card" id="job_big"><h3>🏭 各職類徵才人數占比</h3><p class="mini">依台灣就業通職務大類別</p>%s</div>' % _share_list(j["big"]))
    if j.get("city"):
        tw.append('<div class="card" id="job_city"><h3>📍 各縣市徵才人數</h3><p class="mini">依工作地點</p>%s</div>' % _share_list(j["city"]))
    if lists.get("job_tw"):
        x = lists["job_tw"]
        tw.append('<div class="card" id="job_tw"><h3>💼 %s</h3><p class="mini">中文維基百科近 30 天瀏覽次數</p>%s</div>' % (e(x["title"]), _pv_list(ctx, x["items"], "job")))
    world = []
    if w.get("fastest"):
        world.append('<div class="card" id="job_fast"><h3>📈 美國成長最快的工作</h3><p class="mini">美國勞工統計局 %s 年就業推估・成長率</p>%s</div>' % (e(w.get("period", "")), _bls_list(w["fastest"])))
    if w.get("most"):
        world.append('<div class="card" id="job_most"><h3>🧑‍💼 美國新增工作最多的職業</h3><p class="mini">美國勞工統計局 %s 年就業推估・新增人數</p>%s</div>' % (e(w.get("period", "")), _bls_list(w["most"], True)))
    if lists.get("job_world"):
        x = lists["job_world"]
        world.append('<div class="card" id="job_world"><h3>🧳 %s</h3><p class="mini">英文維基百科近 30 天瀏覽次數</p>%s</div>' % (e(x["title"]), _pv_list(ctx, x["items"], "job")))
    return tw, world, j, w


JOB_CSS = ('.jtag{font-size:12px;color:var(--mute);background:var(--brand2);border-radius:6px;padding:1px 6px;white-space:nowrap}'
           '.jobs .rank .t div{white-space:normal}.jobs .mlinks a{line-height:1.5}'
           '.jbar{height:6px;background:var(--line);border-radius:4px;margin-top:4px;overflow:hidden}.jbar i{display:block;height:100%;background:var(--brand)}')


def jobs_page(ctx, d):
    tw, world, j, w = _job_cards(ctx, d)
    src = ('<a href="https://data.gov.tw/dataset/44062" target="_blank" rel="noopener">勞動部勞動力發展署「台灣就業通網站職缺清單」</a>'
           '（政府資料開放授權條款第 1 版）')
    summary = ('<p class="sub">台灣就業通目前有效職缺 <b>%s</b> 筆、徵才 <b>%s</b> 人（%s 更新）｜國外看美國官方就業推估與英文維基關注度</p>'
               % ("{:,}".format(j["n"]), "{:,}".format(j["p"]), e(j.get("date", ""))) if j.get("n") else '<p class="sub">國內看台灣就業通職缺統計，國外看美國官方就業推估</p>')
    body = ('<style>.mlinks{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;margin-top:2px}.jtag{font-size:12px;color:var(--mute);background:var(--brand2);border-radius:6px;padding:1px 6px;white-space:nowrap}'
            '.jobs .rank .t div{white-space:normal}.jobs .mlinks a{line-height:1.5}.jbar{height:6px;background:var(--line);border-radius:4px;margin-top:4px;overflow:hidden}.jbar i{display:block;height:100%%;background:var(--brand)}'
            '.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}.chip{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:14px;color:var(--ink)}</style>'
            '<div class="jobs"><h1>熱門工作排行榜：徵才最多、起薪最高、兼職熱門的工作</h1>%s%s'
            '<div class="chips"><a class="chip" href="#g-tw">🇹🇼 國內熱門工作</a><a class="chip" href="#g-world">🌍 國外熱門工作</a></div>'
            '<h2 id="g-tw">🇹🇼 國內熱門工作</h2><div class="grid">%s</div>%s<h2 id="g-world">🌍 國外熱門工作</h2><div class="grid">%s</div>'
            '<p class="note">國內排行依%s每天統計：只計算近 120 天內更新、尚未截止的職缺；徵才人數以每筆職缺的「雇用人數」加總（單筆最多計 50 人）。'
            '台灣就業通是政府的公立就業服務網站，製造、照顧服務、餐飲等基層職缺比例較高，不包含民間人力銀行的職缺，所以排行代表「公立就業服務的徵才需求」，不是全體就業市場。'
            '薪資為雇主刊登的薪資範圍，實際薪資以面試與勞動契約為準。「最新職缺」連結會開啟台灣就業通的官方職缺頁，職缺可能隨時額滿或下架。'
            '國外排行依<a href="%s" target="_blank" rel="noopener">美國勞工統計局（BLS）就業推估</a>（美國聯邦政府資料，屬公共領域），每年更新一次；年薪為 %s 年中位數。'
            '職業關注度榜依維基百科條目近 30 天瀏覽次數（Wikimedia Pageviews API，CC0），代表大家對這個職業的好奇程度，不是職缺數或薪資。'
            '點職業名稱會開啟 Google 搜尋。</p></div>'
            % (summary, note_stale(d, "jobs"), "".join(tw), ad_slot(ctx), "".join(world), src, e(w.get("src_fast", "https://www.bls.gov/emp/")), e(w.get("wage_year", ""))))
    return page(ctx, "jobs.html", "熱門工作排行榜｜徵才最多・起薪最高・兼職熱門工作", body,
                "熱門工作排行榜：台灣就業通全國職缺每天統計，徵才人數最多、起薪最高、兼職熱門的工作與縣市分布，加上美國成長最快的職業", aff_box(ctx, "home", 2))


# ------------------------------------------------------------- 人氣排行榜 ----
RANK_GROUPS = [("ktv", "🎤 KTV 點歌排行"), ("health", "🩺 健康生活大小事"), ("jobs", "💼 熱門工作"), ("anisong", "🎵 動漫主題曲"), ("game", "🎮 電玩遊戲"), ("oldies", "📻 經典老歌"),
               ("hokkien", "🎙️ 經典在地語言歌曲（閩南語／日本演歌）"), ("presale", "🏠 新建案銷售"), ("car", "🚗 汽車車款"), ("mustsee", "🏞️ 此生必訪景點"), ("hidden", "🌿 私房景點"),
               ("foodstreet", "🏮 美食街・老街"), ("trail", "🥾 步道・健行"), ("nightmarket", "🌃 夜市"),
               ("tech", "📱 3C 產品"), ("snack", "🍘 零嘴"), ("noodle", "🍜 泡麵"), ("bucket", "✨ 此生必做的願望"),
               ("shopping", "🛒 購物網站"), ("dating", "💞 交友軟體"), ("stock", "📈 熱門股（關注度）"), ("etf", "📊 熱門 ETF（關注度）")]
RANK_LINKS = {"car": "car", "anisong": "song", "mustsee": "map", "hidden": "map", "foodstreet": "map", "trail": "map", "nightmarket": "map", "oldies": "song", "hokkien": "song",
              "game": "game", "tech": "shop", "snack": "shop", "noodle": "shop", "shopping": "", "dating": "", "stock": "", "etf": "", "health": "", "job": "job"}


def _yt_q(q):
    return "https://www.youtube.com/results?search_query=" + quote(q)


def _rank_links(ctx, kind, x):
    """排行榜每一項的相關資訊連結：地點→Google 地圖；歌曲→YouTube 聽歌、KTV 版；遊戲→預告與實況；商品→比價。"""
    q = x.get("q") or re.sub(r"[（(].*?[)）]", "", x["name"]).strip() or x["name"]
    links = []
    if kind == "map":
        links.append(("📍 Google 地圖", "https://www.google.com/maps/search/?api=1&query=" + quote(x["name"]), ""))
    elif kind == "song":
        links += [("▶️ YouTube 聽歌", _yt_q(q), ""), ("🎤 KTV 伴唱版", _yt_q(q + " KTV"), "")]
    elif kind == "car":
        links += [("🎬 試駕影片", _yt_q(q + " 試駕"), ""), ("💰 車價與規格", _sq(q + " 車價 規格"), "")]
    elif kind == "game":
        links.append(("🎬 預告與實況", _yt_q(q + " 遊戲"), ""))
    elif kind == "job":
        links.append(("🔎 Google 搜尋職缺", _sq(q), ""))
    elif kind == "shop" and ctx.shop("x"):
        links.append(("🛒 看價格", ctx.shop(q), "sponsored nofollow "))
    links.append(("📖 維基百科", x["wiki"], ""))
    return '<div class="mlinks">%s</div>' % "".join(
        '<a href="%s" target="_blank" rel="%snoopener">%s</a>' % (e(u), rel, t) for t, u, rel in links)


def _ktv_list(ctx, items, k=10):
    if not items:
        return '<p class="mini">資料準備中。</p>'
    return '<ol class="rank">%s</ol>' % "".join(
        '<li><b>%d</b><div class="t"><div>%s</div><small>%s</small><div class="mlinks">'
        '<a href="%s" target="_blank" rel="noopener">Apple Music 試聽 →</a>'
        '<a href="%s" target="_blank" rel="noopener">找 KTV 伴唱版 →</a></div></div></li>'
        % (x["rank"], e(x.get("name") or ""), e(x.get("artist") or ""), e(ctx.apple(x["url"])),
           e("https://www.youtube.com/results?search_query=" + quote("%s %s KTV" % (x.get("name") or "", x.get("artist") or ""))))
        for x in items[:k])


def _pv_list(ctx, items, kind=""):
    return '<ol class="rank">%s</ol>' % "".join(
        '<li><b>%d</b><div class="t"><div><a href="%s" target="_blank" rel="noopener">%s</a></div>'
        '<small>近 30 天 %s 次瀏覽</small>%s</div></li>'
        % (x["rank"], e(_sq(x.get("q") or x["name"])), e(x["name"]), "{:,}".format(x.get("views") or 0), _rank_links(ctx, kind, x)) for x in items)


def _presale_list(items):
    return '<ol class="rank">%s</ol>' % "".join(
        '<li><b>%d</b><div class="t"><div><a href="%s" target="_blank" rel="noopener">%s</a></div>'
        '<small>%s%s · 成交 %d 戶%s%s</small><div class="mlinks">'
        '<a href="%s" target="_blank" rel="noopener">📍 Google 地圖</a>'
        '<a href="https://lvr.land.moi.gov.tw/" target="_blank" rel="noopener">📊 實價登錄查詢</a></div></div></li>'
        % (x["rank"], e(_sq("%s %s 建案" % (x["case"], x["city"]))), e(x["case"]), e(x["city"]), e(x["district"] if x["district"] != x["city"] else ""), x["n"],
           " · 均價 %s 萬/坪" % x["ping"] if x.get("ping") else "", " · 總價中位數 %s 萬" % "{:,}".format(x["total"]) if x.get("total") else "",
           e("https://www.google.com/maps/search/?api=1&query=" + quote("%s %s%s 建案" % (x["case"], x["city"], x["district"]))))
        for x in items)


def _presale_cards(ps):
    out = []
    if ps.get("season_top"):
        out.append('<div class="card" id="presale_season"><h3>🏠 新建案（預售屋）銷售排行</h3><p class="mini">%s 實價登錄・成交日 %s・依成交戶數</p>%s</div>'
                   % (e(ps.get("season", "").replace("S", " 年第 ") + " 季"), e(ps.get("season_span", "")), _presale_list(ps["season_top"])))
    if ps.get("period"):
        out.append('<div class="card" id="presale_latest"><h3>🆕 最新一期建案成交排行</h3><p class="mini">實價登錄最新一期・成交日 %s・約 10 天一期</p>%s</div>'
                   % (e(ps.get("period_span", "")), _presale_list(ps["period"])))
    return out


HEALTH_NOTE = ('<p class="mini">國內看中文維基百科、國外看英文維基百科，近 30 天大家最常查的健康話題、養生食材、運動、飲食法與紓壓方式。'
               '排行只代表關注度，不是醫療或營養建議；身體不適請諮詢醫師。</p>')


JOB_NOTE = ('<p class="mini">國內看勞動部「台灣就業通」全國有效職缺每天統計（政府開放資料，以公立就業服務的基層、製造業職缺為主），'
            '國外看美國勞工統計局 2025–2035 就業推估，另附國內外職業關注度。<a href="jobs.html">看熱門工作排行的資料說明與站長解析 →</a></p>')


def rankings_page(ctx, d):
    rk, m = d.get("rankings") or {}, d.get("music") or {}
    lists = {x["key"]: x for x in rk.get("lists", [])}
    cards = {"ktv": ['<div class="card" id="ktv_tw"><h3>🎤 國內 KTV 熱門點歌參考</h3><p class="mini">依 Apple Music 台灣熱門歌曲排行</p>%s</div>' % _ktv_list(ctx, m.get("zh", [])),
                     '<div class="card" id="ktv_world"><h3>🎤 國外 KTV 熱門點歌參考</h3><p class="mini">依 Apple Music 美國熱門歌曲排行</p>%s</div>' % _ktv_list(ctx, m.get("en", []))]}
    cards["presale"] = _presale_cards(d.get("presale") or {})
    jt, jw, _, _ = _job_cards(ctx, d)
    cards["jobs"] = ['<div class="jobs" style="display:contents">%s</div>' % "".join(jt + jw)] if jt or jw else []
    for g, _ in RANK_GROUPS[1:]:
        if g in ("presale", "jobs"):
            continue
        cards[g] = ['<div class="card" id="%s"><h3>%s %s</h3><p class="mini">%s維基百科近 30 天瀏覽次數</p>%s</div>'
                    % (e(x["key"]), x.get("icon", ""), e(x["title"]), "中文" if x.get("project") == "zh" else "英文", _pv_list(ctx, x["items"], RANK_LINKS.get(g, "")))
                    for x in ([y for k, y in lists.items() if k.startswith("health_")] if g == "health"
                              else (lists.get(g + "_tw"), lists.get(g + "_world"))) if x]
    jump = " ".join('<a class="chip" href="#g-%s">%s</a>' % (g, t) for g, t in RANK_GROUPS if cards.get(g))
    secs = "".join('<h2 id="g-%s">%s</h2>%s<div class="grid">%s</div>' % (g, t, HEALTH_NOTE if g == "health" else (JOB_NOTE if g == "jobs" else ""), "".join(cards[g]))
                   for g, t in RANK_GROUPS if cards.get(g))
    body = ('<style>' + JOB_CSS.replace('%', '%%') + '.mlinks{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;margin-top:2px}'
            '.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}.chip{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:14px;color:var(--ink)}</style>'
            '<h1>人氣排行榜：KTV、熱門工作、動漫歌、電玩、老歌、新建案、汽車、必訪與私房景點、夜市、3C、美食、願望清單</h1>'
            '<p class="sub">國內外人氣排行，每日自動更新｜點名稱直接用 Google 搜尋，下方有聽歌、地圖、比價等相關連結</p>%s<div class="chips">%s</div>%s%s'
            '<p class="note">KTV 點歌排行目前沒有可合法使用的 KTV 業者點播資料，因此以 Apple Music 熱門歌曲作為「熱門點歌參考」。'
            'KTV 與新建案以外的榜單，依維基百科條目近 30 天（%s）的瀏覽次數排名（<a href="https://wikimedia.org/api/rest_v1/" target="_blank" rel="noopener">Wikimedia Pageviews API</a>，CC0），'
            '代表網路上的關注度，不是銷售量、客流量或評價（汽車也一樣：政府沒有公開各車款的銷售數字，因此汽車榜是車款關注度，不是銷售量）。'
            '新建案銷售排行依<a href="https://plvr.land.moi.gov.tw/" target="_blank" rel="noopener">內政部不動產交易實價查詢服務網</a>預售屋買賣資料（政府資料開放授權條款），'
            '統計各建案的成交戶數，已排除解約交易；均價為每坪單價平均，僅供參考，實際價格請以實價登錄與建商公告為準。'
            '維基百科榜單中，國內榜用中文維基百科、國外榜用英文維基百科，兩者的數字不能直接比較。候選清單由本站整理，'
            '沒有維基百科條目的項目不會列入。</p>'
            % (note_stale(d, "rankings"), jump, secs, ad_slot(ctx), e(rk.get("range") or "")))
    return page(ctx, "rankings.html", "人氣排行榜：新建案銷售、汽車車款、KTV 點歌、動漫主題曲、電玩、經典老歌、必訪與私房景點", body,
                "預售屋新建案成交排行、國內外汽車車款人氣、KTV 熱門點歌、動漫主題曲、熱門電玩、經典老歌、閩南語歌、此生必訪景點、私房景點、夜市、3C、零嘴、泡麵與此生必做願望清單人氣排行，每日更新", aff_box(ctx, "home", 2))


# ------------------------------------------------------------------ 熱門話題 ----
WIKI_CC = ('<p class="cc">熱門話題與冷知識取自<a href="https://zh.wikipedia.org/" target="_blank" rel="noopener">中文維基百科</a>'
           '（每日閱讀排行、首頁「你知道嗎？」與「歷史上的今天」），文字依 '
           '<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.zh_TW" target="_blank" rel="noopener">CC BY-SA 4.0</a> 授權使用。</p>')
# 首頁小區塊用的短版出處（12/28 侵權檢查：冷知識區塊旁要標出處與授權）
WIKI_CC_MINI = ('<p class="mini">出處：<a href="https://zh.wikipedia.org/" target="_blank" rel="noopener">中文維基百科</a>，'
                '<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.zh_TW" target="_blank" rel="noopener">CC BY-SA 4.0</a></p>')


def _sq(q, pre=""):
    """熱門話題直接開 Google 搜尋（新分頁），不經站內搜尋頁。"""
    return "https://www.google.com/search?q=" + quote(q or "")


def hot_list(hot, k=10, pre="", cols=1):
    """熱門話題榜：方框數字＋「新上榜」標記；點關鍵字直接開 Google 搜尋。cols=2 時分兩欄、由上往下排。"""
    items = hot[:k]
    if not items:
        return '<p class="mini">熱門話題更新中</p>'
    rows = (len(items) + cols - 1) // cols
    return ('<ol class="hot" style="grid-template-columns:repeat(%d,minmax(0,1fr));grid-template-rows:repeat(%d,auto);grid-auto-flow:column">%s</ol>'
            % (cols, rows, "".join('<li><a href="%s" target="_blank" rel="noopener" title="%s"><b>%d</b>%s</a>%s</li>'
                                   % (e(_sq(h["q"], pre)), e(h.get("desc") or ""), h["rank"], e(h["q"]),
                                      '<span class="rise" title="今天新上榜">↗</span>' if h.get("rising") else "") for h in items)))


def faq_list(faq, k=6):
    return '<div class="faq">%s</div>' % "".join(
        '<a href="%s" target="_blank" rel="noopener"><span>🔍</span><span>%s</span></a>' % (e(x["url"]), e(x["q"])) for x in faq[:k])


_TOPIC_TAIL = re.compile(r"\s*[（(]([^（()）]+)[)）]\s*$")


def topic_desc(h):
    """話題的一句說明；維基百科沒有短描述時，改用條目名稱括號裡的字（例如「臺灣電視劇」）。"""
    m = _TOPIC_TAIL.search(h.get("q") or "")
    return h.get("desc") or (m.group(1) if m else "")


def topic_clues(h, d, posts=()):
    """上榜線索：只列本站資料查得到的事（站內文章、YouTube 發燒榜、電影榜）與新聞搜尋，不猜測原因。"""
    base = _TOPIC_TAIL.sub("", h.get("q") or "").strip()
    out = []
    if len(base) >= 4:  # 太短的名稱容易誤配到不相關的內容
        p = next((x for x in posts if base in x["title"] + x.get("excerpt", "")), None)
        if p:
            out.append('📝 <a href="blog/%s.html">站內文章：%s</a>' % (e(p["slug"]), e(p["title"])))
        parts = [x.strip() for x in re.split("[：:]", base) if x.strip()]
        v = next((x for x in (d.get("youtube") or {}).get("videos", []) if all(k in x["name"] for k in parts)), None)
        if v:
            out.append('▶️ <a href="top10.html">YouTube 台灣發燒影片第 %d 名也在談</a>' % v["rank"])
    m = next((x for x in (d.get("movies") or {}).get("items", []) if x["name"] == base), None)
    if m:
        out.append('🎬 <a href="movies.html">Apple TV 台灣電影榜第 %d 名</a>' % m["rank"])
    out.append('📰 <a href="%s" target="_blank" rel="noopener">搜尋相關新聞</a>　📖 <a href="%s" target="_blank" rel="noopener">維基百科</a>'
               % (e(_sq(base + " 新聞")), e(h["url"])))
    return '<div class="mini" style="white-space:normal">%s</div>' % "<br>".join(out)


def trends_page(ctx, d, posts=()):
    tr = d.get("trends") or {}
    hot = tr.get("hot", [])
    rows = "".join(
        '<tr><td>%d</td><td><a href="%s" target="_blank" rel="noopener">%s</a>%s<div class="mini" style="white-space:normal">%s</div>%s</td>'
        '<td>%s</td></tr>'
        % (h["rank"], e(_sq(h["q"])), e(h["q"]), ' <span class="rise">↗ 新上榜</span>' if h.get("rising") else "", e(topic_desc(h)), topic_clues(h, d, posts),
           "{:,}".format(h.get("views") or 0)) for h in hot)
    otd = "".join('<li><b style="color:var(--brand)">%s 年</b>　<a href="%s" target="_blank" rel="noopener">%s</a></li>'
                  % (e(str(x.get("year") or "")), e(x["url"]), e(x["text"])) for x in tr.get("onthisday", []))
    body = ('<h1>台灣今日熱門話題排行榜</h1><p class="sub">最近大家在查什麼？依中文維基百科 %s 的單日閱讀次數排行，每天自動更新（統計約晚 1～2 天）。'
            '想看 Google 的熱搜，請到 <a href="https://trends.google.com/trending?geo=TW&amp;hl=zh-TW" target="_blank" rel="noopener">Google 搜尋趨勢（台灣）</a></p>%s'
            '<div class="card" style="margin-bottom:16px">%s</div>'
            '<div class="card tbl"><table><tr><th>#</th><th>話題</th><th>單日閱讀</th></tr>%s</table></div>'
            '%s'
            '<h2>💡 你知道嗎？冷知識</h2><p class="sub">點問題看維基百科上的答案</p>%s'
            '%s%s'
            % (e(tr.get("date") or ""), note_stale(d, "trends"), hot_list(hot, 20, cols=2), rows or '<tr><td colspan="3">資料更新中</td></tr>',
               ('<h2>🌍 國外熱門話題</h2><p class="sub">英文維基百科單日閱讀次數排行（CC BY-SA 4.0）</p><div class="card tbl"><table><tr><th>#</th><th>Topic</th><th>單日閱讀</th></tr>%s</table></div>'
                % "".join('<tr><td>%d</td><td><a href="%s" target="_blank" rel="noopener">%s</a><div class="mini" style="white-space:normal">%s</div></td><td>%s</td></tr>'
                          % (h["rank"], e(h["url"]), e(h["q"]), e(h.get("desc") or ""), "{:,}".format(h.get("views") or 0)) for h in tr.get("hot_world", [])))
               if tr.get("hot_world") else "",
               faq_list(tr.get("faq", []), 30),
               ('<h2>📅 歷史上的今天</h2><div class="card"><ul class="lst">%s</ul></div>' % otd) if otd else "", WIKI_CC))
    return page(ctx, "trends.html", "台灣今日熱門話題排行榜｜維基百科每日熱門關鍵字", body, "最近大家在查什麼？依中文維基百科單日閱讀次數整理前 20 大熱門話題，每天更新，附一句話說明、相關新聞與站內文章，另有國外熱門話題與冷知識", aff_box(ctx, "trends", 2))


HOME_CSS = """
.portal{max-width:1480px}
.shortcuts{display:grid;grid-template-columns:repeat(auto-fill,minmax(86px,1fr));gap:6px;max-width:1000px;margin:0 auto 22px}
.sc{display:flex;flex-direction:column;align-items:center;gap:6px;padding:8px 4px;border-radius:12px;color:var(--ink);font-size:13px;text-align:center}
.sc:hover{background:var(--card);text-decoration:none}
.sc i{width:48px;height:48px;border-radius:14px;background:var(--card);border:1px solid var(--line);display:flex;align-items:center;justify-content:center;font-style:normal;font-size:24px}
.sc img{width:28px;height:28px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px}
.ptabs{display:flex;gap:4px;overflow-x:auto;margin-bottom:12px;scrollbar-width:none}
.ptabs a{padding:6px 14px;border-radius:10px;color:var(--ink);font-weight:600;white-space:nowrap}
.ptabs a.on,.ptabs a:hover{background:var(--brand2);color:var(--brand);text-decoration:none}
.pgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
@media(max-width:1100px){.pgrid{grid-template-columns:repeat(2,1fr)}}@media(max-width:620px){.pgrid{grid-template-columns:1fr}}
.span2{grid-column:span 2}@media(max-width:620px){.span2{grid-column:auto}}
.tile{position:relative;border-radius:14px;overflow:hidden;background:var(--bg);border:1px solid var(--line);min-height:300px;display:flex;flex-direction:column}
.tile .pad{padding:14px}.tile h3{margin:0 0 10px;font-size:16px}
.ov{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:flex-end;padding:18px;color:#fff;background:linear-gradient(transparent 30%,rgba(0,0,0,.82))}
.ov a,.ov h2{color:#fff}.ov .tag{align-self:flex-start}.ov h2{font-size:24px;margin:6px 0;line-height:1.35}.ov small{opacity:.85}
.bgimg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.bgimg.blur{filter:blur(28px) brightness(.55);transform:scale(1.15)}.fgimg{position:absolute;top:0;bottom:0;right:6%;height:100%;width:auto;max-width:60%;object-fit:contain}
.g1{background:linear-gradient(135deg,#0f766e,#164e63)}.g2{background:linear-gradient(135deg,#7c2d12,#be123c)}
.g3{background:linear-gradient(135deg,#312e81,#6d28d9)}.g4{background:linear-gradient(135deg,#854d0e,#ca8a04)}.g5{background:linear-gradient(135deg,#1e3a8a,#0284c7)}
.hero{max-width:1120px;margin:0 auto;padding:12px 16px 0}.hero .car{min-height:0;aspect-ratio:16/9;max-width:900px;margin:0 auto;overflow:hidden}@media(max-width:620px){.hero{padding:0}.hero .car{border-radius:0;border:0;max-width:none;aspect-ratio:auto;min-height:64vw}.hero .ov h2{font-size:19px}.hero .ov{padding:14px;padding-top:46px}.hero .car .nav{display:none}}.car{position:relative;min-height:380px}.slide{position:absolute;inset:0;opacity:0;transition:opacity .6s}.slide.on{opacity:1;z-index:1}
.car .nav{position:absolute;top:50%;z-index:2;border:0;background:rgba(0,0,0,.45);color:#fff;width:34px;height:48px;cursor:pointer;font-size:18px}
.car .prev{left:0;border-radius:0 8px 8px 0}.car .next{right:0;border-radius:8px 0 0 8px}
.cgrp{position:absolute;top:10px;left:10px;right:10px;z-index:2;display:flex;gap:6px;overflow-x:auto;scrollbar-width:none}.cgrp::-webkit-scrollbar{display:none}.cgrp b{flex:none;font-size:12px;font-weight:500;padding:3px 10px;border-radius:999px;background:rgba(0,0,0,.45);color:#fff;cursor:pointer;white-space:nowrap}.cgrp b.on{background:#fff;color:#111}.ccnt{position:absolute;bottom:12px;right:16px;z-index:2;font-size:12px;color:#fff;background:rgba(0,0,0,.45);padding:2px 9px;border-radius:999px}.car .ov{padding-top:52px}.car .rk{font-size:13px;opacity:.9}.car .hit{position:absolute;inset:0;z-index:0}.car .ov{pointer-events:none}.car .ov a{pointer-events:auto;text-decoration:none}.car .cbtn{display:flex;gap:8px;flex-wrap:wrap}.car .cta.alt{background:rgba(0,0,0,.35)}.cgrp a,.cgrp b.lbl{flex:none;font-size:12px;padding:3px 10px;border-radius:999px;background:rgba(0,0,0,.45);color:#fff;text-decoration:none;white-space:nowrap}.cgrp b.lbl{background:rgba(255,255,255,.9);color:#111;font-weight:600;cursor:default}.cgrp a.on{background:#fff;color:#111}.car .cta{margin-top:8px;font-size:13px;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.5);padding:3px 10px;border-radius:999px}
.lst{list-style:none;margin:0;padding:0}.lst li{padding:7px 0;border-bottom:1px solid var(--line);font-size:14px;line-height:1.5}
.lst li:last-child{border:0}.lst small{color:var(--mute);display:block;font-size:12px}
.thumbs li{display:flex;gap:10px;align-items:center}.thumbs img{width:44px;height:44px;border-radius:8px;object-fit:cover;flex:none}.thumbs .pic{width:44px;height:44px;font-size:21px}
.slide .play{position:absolute;top:50%;left:50%;width:76px;height:76px;margin:-62px 0 0 -38px;border-radius:50%;background:rgba(255,255,255,.18)}.slide .play:after{content:"";position:absolute;top:22px;left:29px;border-style:solid;border-width:16px 0 16px 26px;border-color:transparent transparent transparent #fff}@media(max-width:620px){.slide .play{display:none}}
.wx .big{font-size:48px;font-weight:300;display:flex;align-items:center;gap:8px}.wx select{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:3px 6px}
.wx .hrs{display:grid;grid-template-columns:repeat(6,1fr);text-align:center;font-size:12px;gap:4px;margin-top:8px}.wx .hrs b{display:block;font-size:20px;font-weight:400}
.more{margin-top:auto;padding:10px 14px;font-size:13px;border-top:1px solid var(--line)}
.sp{position:absolute;top:10px;left:10px;z-index:2;font-size:11px;background:rgba(0,0,0,.55);color:#fff;padding:1px 8px;border-radius:999px}
"""

WX_JS = """
(function(){var c=document.querySelector(".car");if(!c)return;var s0=[].slice.call(c.querySelectorAll(".slide")),cg=c.querySelector(".cgrp");
for(var q=s0.length-1;q>0;q--){var r=Math.floor(Math.random()*(q+1)),tmp=s0[q];s0[q]=s0[r];s0[r]=tmp}
s0.forEach(function(x){x.classList.remove("on");c.insertBefore(x,cg)});
var s=c.querySelectorAll(".slide"),g=c.querySelectorAll(".cgrp a"),n=c.querySelector(".ccnt"),i=0,t,hold=false;if(!s.length)return;
function img(k){s[(k+s.length)%s.length].querySelectorAll("img[data-src]").forEach(function(m){m.src=m.getAttribute("data-src");m.removeAttribute("data-src")})}
function go(k){s[i].classList.remove("on");i=(k+s.length)%s.length;var x=s[i];x.classList.add("on");img(i);img(i+1);
var gi=+x.getAttribute("data-g");g.forEach(function(b,j){b.classList.toggle("on",j===gi)});var a=g[gi];if(a){var p=a.parentNode;if(a.offsetLeft<p.scrollLeft+90||a.offsetLeft+a.offsetWidth>p.scrollLeft+p.clientWidth)p.scrollLeft=a.offsetLeft-90}
if(n)n.textContent="隨機精選 "+(i+1)+" / "+s.length}
function auto(){clearInterval(t);t=setInterval(function(){if(!hold&&!document.hidden)go(i+1)},5000)}
c.querySelector(".prev").onclick=function(e){e.preventDefault();go(i-1);auto()};c.querySelector(".next").onclick=function(e){e.preventDefault();go(i+1);auto()};
var sx=null;c.addEventListener("touchstart",function(e){sx=e.touches[0].clientX},{passive:true});c.addEventListener("touchend",function(e){if(sx===null)return;var dx=e.changedTouches[0].clientX-sx;sx=null;if(Math.abs(dx)>40){go(i+(dx<0?1:-1));auto()}});
c.addEventListener("mouseenter",function(){hold=true});c.addEventListener("mouseleave",function(){hold=false});go(0);auto()})();
"""


def _shortcuts(ctx):
    out = []
    for s in ctx.site.get("shortcuts", []):
        ico = ('<img loading="lazy" alt="" src="https://www.google.com/s2/favicons?sz=64&domain=%s">' % e(s["domain"])) \
            if s.get("domain") else e(s.get("icon", "🔗"))
        ext = s["url"].startswith("http")
        rel = ' target="_blank" rel="%snoopener"' % ("sponsored nofollow " if s.get("sponsored") else "") if ext else ""
        out.append('<a class="sc" href="%s"%s><i>%s</i>%s</a>' % (e(s["url"]), rel, ico, e(s["name"])))
    return '<div class="shortcuts">%s</div>' % "".join(out)


IMG_FB = ("var i=this,f=i.dataset.fb;if(f&&(event.type=='error'||i.naturalWidth<=120)){var a=f.split('|');"
          "i.src=a.shift();i.dataset.fb=a.join('|')}")  # maxres 不存在時 YouTube 回 120x90 灰圖 → 改用下一個


def _slide(cls, href, tag, title, sub, img=None, ext=False, grp=0, num="", cta="", lazy=False, rk="", fb="", fit=False):
    tgt = ' target="_blank" rel="noopener"' if ext else ""
    src = "data-src" if lazy else "src"
    if img and fit:  # 直式海報／方形封面：模糊底圖填滿，前景完整顯示不裁切、不放大過頭
        bg = ('<img class="bgimg blur" alt="" %s="%s"><img class="fgimg" alt="" %s="%s">' % (src, e(img), src, e(img)))
    elif img:
        fba = (' data-fb="%s" onload="%s" onerror="%s"' % (e(fb), IMG_FB, IMG_FB)) if fb else ""
        bg = '<img class="bgimg" alt="" %s="%s"%s>' % (src, e(img), fba)
    else:
        bg = ""
    return ('<a class="slide %s" data-g="%d" data-n="%s" href="%s"%s>%s<div class="ov"><span class="tag" style="color:#fff;border-color:rgba(255,255,255,.5)">%s</span>'
            '%s<h2>%s</h2><small>%s</small>%s</div></a>'
            % (cls, grp, e(num), e(href), tgt, bg, e(tag), ('<span class="rk">%s</span>' % e(rk)) if rk else "", e(title), e(sub),
               ('<span class="cta">%s →</span>' % e(cta)) if cta else ""))


def _tile(title, href, inner, cls=""):
    return ('<div class="tile %s"><div class="pad"><h3><a href="%s">%s</a></h3>%s</div><a class="more" href="%s">看更多 →</a></div>'
            % (cls, href, title, inner, href))


def _aff_tile(p, cls):
    return ('<a class="tile %s" href="%s" target="_blank" rel="sponsored nofollow noopener"><span class="sp">贊助</span>'
            '<div class="ov"><h2>%s</h2><small>%s</small><span class="btn" style="margin-top:10px;align-self:flex-start">%s →</span></div></a>'
            % (cls, e(p["url"]), e(p["name"]), e(p.get("desc", "")), e(p.get("cta", "看看"))))


TAB_JS = """
(function(){var bar=document.querySelector(".ptabs"),grid=document.querySelector(".pgrid");if(!bar||!grid||!window.fetch||!window.DOMParser)return;
var view=document.createElement("div");view.className="pview";view.hidden=true;grid.parentNode.insertBefore(view,grid.nextSibling);var cache={};
function on(a){bar.querySelectorAll("a").forEach(function(x){x.classList.toggle("on",x===a)})}
function run(box){box.querySelectorAll("script").forEach(function(o){var n=document.createElement("script");n.textContent=o.textContent;o.parentNode.replaceChild(n,o)})}
function show(a,html){view.innerHTML='<p class="mini" style="margin:0 0 8px"><a href="'+a.getAttribute("href")+'">在完整頁面開啟 →</a></p>'+html;run(view);view.hidden=false;grid.hidden=true;on(a)}
bar.addEventListener("click",function(ev){var a=ev.target.closest("a");if(!a||ev.ctrlKey||ev.metaKey||ev.shiftKey)return;var h=a.getAttribute("href");
if(h.indexOf("/")>=0)return; /* 子資料夾頁面（例如專欄）照常開新頁 */
ev.preventDefault();if(h==="index.html"){view.hidden=true;grid.hidden=false;on(a);return}
if(cache[h]){show(a,cache[h]);return}
view.innerHTML='<p class="mini">載入中…</p>';view.hidden=false;grid.hidden=true;on(a);
fetch(h).then(function(r){return r.text()}).then(function(t){var doc=new DOMParser().parseFromString(t,"text/html");var m=doc.querySelector("main");
if(!m){location.href=h;return}m.querySelectorAll(".search,form.srch,.crumbs").forEach(function(x){x.remove()});cache[h]=m.innerHTML;show(a,cache[h])})
.catch(function(){location.href=h})});})();
"""


def home_page(ctx, d, brief, posts):
    from util import config
    seasons = config("seasons.json") or {}
    s, t, m, b, mv, ap = (d.get(k) or {} for k in ("stocks", "etf", "music", "books", "movies", "apps"))
    fx = d.get("fx") or {}
    tr = d.get("trends") or {}
    chips = ('<div class="hotchips">🔥 熱門話題：%s<a href="trends.html">更多 →</a></div>' % "".join(
        '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(_sq(h["q"])), e(h["q"] if len(h["q"]) <= 14 else h["q"][:13] + "…")) for h in tr.get("hot", [])[:6])) if tr.get("hot") else ""

    # ---- 輪播大圖：各類熱門影音依序輪播，每一類從第 1 名播到最後一名，再換下一類 ----
    yt, ls, dr = (d.get(k) or {} for k in ("youtube", "lifestyle", "drama"))

    def ytimg(u):  # YouTube 縮圖用 1280x720 原生 16:9 大圖；不存在時依序退回 640x480、480x360
        return re.sub(r"/(mq|hq|sd|maxres)?default\.jpg$", "/maxresdefault.jpg", u or "")

    def ytfb(u):
        b = re.sub(r"/(mq|hq|sd|maxres)?default\.jpg$", "", u or "")
        return ("%s/sddefault.jpg|%s/hqdefault.jpg" % (b, b)) if b and b != u else ""

    def views(x):
        v = x.get("views") or 0
        return ("觀看 %s 萬次" % "{:,.0f}".format(v / 10000)) if v >= 10000 else ("觀看 {:,} 次".format(v) if v else "")

    # 每個排行頁的 YouTube 影片放進同一個池子，挑百萬觀看以上的影片，每次開頁面隨機播放；
    # 上方分類鈕直接連到各排行榜，引導讀者逛不同榜單。
    srcs = [  # (分類鈕, 榜單名稱, 項目, 排行頁連結)
        ("台灣發燒", "YouTube 台灣發燒影片", yt.get("videos", []), "top10.html#yt"),
        ("熱門音樂", "YouTube 台灣熱門音樂", yt.get("music", []), "top10.html#ytm"),
        ("短片", "國內熱門短片", ls.get("shorts_tw", []), "top10.html#shorts_tw"),
        ("美食", "台灣美食熱門影片", ls.get("food", []), "popular.html#yt_food"),
        ("運動", "台灣運動熱門影片", ls.get("sports", []), "popular.html#yt_sports"),
        ("旅遊", "台灣旅遊熱門影片", ls.get("travel", []), "popular.html#yt_travel"),
        ("英文學習", "英文學習影片排行", ls.get("english", []), "top10.html#english"),
        ("國外發燒", "YouTube 美國發燒影片", yt.get("videos_world", []), "top10.html#yt_world"),
        ("國外音樂", "YouTube 美國熱門音樂", yt.get("music_world", []), "top10.html#ytm_world"),
        ("國外短片", "國外熱門短片", ls.get("shorts_world", []), "top10.html#shorts_world"),
        ("國外美食", "國外美食熱門影片", ls.get("food_world", []), "popular.html#yt_food_world"),
        ("國外運動", "國外運動熱門影片", ls.get("sports_world", []), "popular.html#yt_sports_world"),
        ("國外旅遊", "國外旅遊熱門影片", ls.get("travel_world", []), "popular.html#yt_travel_world"),
    ]
    grads = ["g1", "g3", "g2", "g5", "g4"]
    seen, pool = {}, []
    for gi, (chip, label, items, href) in enumerate(srcs):
        for x in items:
            if not (x.get("name") and x.get("url") and "youtube.com/" in x["url"]):
                continue
            k = x["url"]
            if k in seen and (seen[k][0].get("views") or 0) >= (x.get("views") or 0):
                continue  # 同一支影片出現在多個榜單，只放一次
            seen[k] = (x, gi, label, href)
    allv = sorted(seen.values(), key=lambda z: -(z[0].get("views") or 0))
    pool = []
    for gi in range(len(srcs)):  # 每個榜單最多取 4 支百萬觀看影片，讓各榜單都有機會出現
        pool += [z for z in allv if z[1] == gi and (z[0].get("views") or 0) >= 1000000][:4]
    if len(pool) < 12:  # 百萬觀看影片太少時，用觀看次數最高的補足
        pool += [z for z in allv if z not in pool][:12 - len(pool)]
    used = sorted({z[1] for z in pool})
    gmap = {g: j for j, g in enumerate(used)}
    gnames = [(srcs[g][0], srcs[g][3]) for g in used]
    slides = []
    for n, (x, gi, label, href) in enumerate(pool):
        if x.get("img"):
            bg = '<img class="bgimg" alt="%s" %s="%s" data-fb="%s" onload="%s" onerror="%s">' % (
                img_alt(x), "data-src" if n else "src", e(ytimg(x["img"])), e(ytfb(x["img"])), IMG_FB, IMG_FB)
        else:  # 不顯示影片縮圖時，用漸層底色加播放圖示
            bg = '<span class="play" aria-hidden="true"></span>'
        slides.append(
            '<div class="slide %s" data-g="%d">%s'
            '<a class="hit" href="%s" target="_blank" rel="noopener" aria-label="%s"></a>'
            '<div class="ov"><a class="tag" href="%s" style="color:#fff;border-color:rgba(255,255,255,.5)">%s 第 %d 名 ›</a>'
            '<h2>%s</h2><small>%s</small><div class="cbtn"><a class="cta" href="%s" target="_blank" rel="noopener">在 YouTube 觀看 →</a>'
            '<a class="cta alt" href="%s">看完整榜單 →</a></div></div></div>'
            % (grads[n % len(grads)], gmap[gi], bg, e(x["url"]), e(x["name"]),
               e(href), e(label), x["rank"], e(x["name"]), e(" · ".join(y for y in (x.get("artist"), views(x)) if y)),
               e(x["url"]), e(href)))
    if not slides:  # 影音資料都抓不到時，退回網站內容
        slides.append(_slide("g2", "etf.html", "ETF 小提醒", "買 ETF 前先看折溢價", "市價高於淨值時買進，可能多付錢；看證交所即時查詢"))
        gnames.append(("精選", "etf.html"))
    carousel = ('<div class="tile span2 car" data-total="%d">%s<div class="cgrp"><b class="lbl">🎲 百萬觀看</b>%s</div><button class="nav prev" aria-label="上一則">‹</button>'
                '<button class="nav next" aria-label="下一則">›</button><div class="ccnt"></div></div>'
                % (len(slides), "".join(slides), "".join('<a href="%s">%s</a>' % (e(h), e(n)) for n, h in gnames)))
    carousel = carousel.replace('class="slide ', 'class="slide on ', 1)

    def thumbs(items, link, sub, k=5, kind="封面"):
        def a(u):
            return ' target="_blank" rel="sponsored nofollow noopener"' if u.startswith("http") else ""
        return '<ul class="lst thumbs">%s</ul>' % "".join(
            '<li>%s<div><a href="%s"%s>%d. %s</a><small>%s</small></div></li>'
            % (pic(x, kind), e(link(x) or "#"), a(link(x) or "#"), x["rank"], e(x["name"]), e(sub(x))) for x in items[:k])

    def onsite(url, page_):
        """首頁放蝦皮推廣商品，依蝦皮聯盟條款 5.2(d) 不能同時連到其他電商；這類連結改連站內對應頁面。"""
        return page_ if shop_kind(url) == "o" else url

    stock_li = ('<p class="mini" style="margin:0 0 4px">%s</p>' % close_badge(s.get("date", ""), ctx.now) if s.get("date") else "") + \
        '<ul class="lst">%s</ul>' % "".join(
        "<li>%s <a href=\"%s\" target=\"_blank\" rel=\"noopener\">%s</a> <span style=\"float:right\">殖利率 %.1f%%</span><small>本益比 %.1f · 淨值比 %.2f · <a href=\"%s\" target=\"_blank\" rel=\"noopener\">📈 K 線</a></small></li>"
        % (e(x["code"]), e(kline_url(x["code"])), e(x["name"]), x["yield"], x["pe"], x["pb"], e(kline_url(x["code"]))) for x in s.get("picks", [])[:6])
    fx_li = '<ul class="lst">%s</ul>' % "".join(
        '<li>%s %s <span style="float:right">%s</span></li>' % (e(x["cur"]), e(x["name"]), x["twd_per"]) for x in fx.get("rates", [])[:6]) + \
        '<p class="mini"><a href="https://www.exchangerate-api.com" target="_blank" rel="noopener">Rates By Exchange Rate API</a></p>' 
    post_li = '<ul class="lst">%s</ul>' % ("".join(
        '<li><a href="blog/%s.html">%s</a><small>%s · %s</small></li>' % (e(p["slug"]), e(p["title"]), e(p.get("label", "")), e(p["date"]))
        for p in posts[:6]) or "<li>文章即將上線</li>")
    def _affs(allow):
        return ctx.pick_products("home", 3, allow=allow) + ctx.pick_products("health", 1, allow=allow) + ctx.pick_products("movies", 1, allow=allow)
    affs_s, affs_o = _affs({"s", "n"}), _affs({"o", "n"})

    def aff_tile_at(i):
        return shop_variants(lambda: _aff_tile(affs_s[i], gcls[i]) if len(affs_s) > i else "",
                             lambda: _aff_tile(affs_o[i], gcls[i]) if len(affs_o) > i else "")
    gcls = ["g4", "g3", "g1", "g2", "g5"]

    tiles = [
        _tile("📜 每日一句", "health.html#quote", quote_html(ctx, full=False)) if quote_html(ctx) else "",
        _tile("🔥 熱門話題", "trends.html", hot_list(tr.get("hot", []), 10) + WIKI_CC_MINI) if tr.get("hot") else "",
        _tile("💡 你知道嗎？冷知識", "trends.html", faq_list(tr.get("faq", []), 4) + WIKI_CC_MINI) if tr.get("faq") else "",
        _tile("📈 潛力觀察股", "stocks.html", stock_li + CLOSE_BADGE_JS),
        _tile("⚖️ ETF 折溢價", "etf.html", '<p class="mini">買 ETF 前，先確認市價有沒有偏離淨值太多。</p>'
              '<p><a class="btn" href="%s" target="_blank" rel="noopener">證交所即時折溢價 →</a></p>' % e(ETF_MIS)),
        _tile("🏭 2027 資本支出增幅排行", "capex.html", '<p class="mini">🌸 季節限定，本季開放中</p><ul class="lst">%s</ul>' % "".join(
            '<li><a href="capex.html#growth">%d. %s</a><span class="mini">比 2026 年 %s</span></li>' % (x["rank"], e(x["name"]), _capex_growth(x))
            for x in capex_lists(config("capex.json") or {}, "tw")[1][:5])) if capex_in_season(config("capex.json") or {}, ctx.now) else "",
        aff_tile_at(0),
        _tile("🎤 華語熱歌", "music.html", thumbs(m.get("zh", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("artist") or "")),
        _tile("🎧 英文熱歌", "music.html", thumbs(m.get("en", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("artist") or "")),
        _tile("🎬 熱門電影", "movies.html", thumbs(mv.get("items", []), lambda x: ctx.apple(tv_movie_url(x["url"])), lambda x: (x.get("genre") or "") + " · Apple TV 租借／購買", kind="電影海報")),
    ] + [
        _tile("%s %s" % (ic, t), "top10.html#" + k, '<ul class="lst thumbs">%s</ul>' % "".join(
            '<li>%s<div><a href="%s" target="_blank" rel="noopener">%d. %s</a><small>%s</small></div></li>'
            % (pic(x), e(x["url"]), x["rank"], e(x["name"] or ""), e(sub(x)))
            for x in items[:5]))
        for k, t, ic, desc, items, sub in top10_sets(d)
    ] + [
        aff_tile_at(1),
        _tile("🌸 季節限定賞景", "seasons.html", '<p class="mini">現在正當季，錯過要等明年</p><ul class="lst">%s</ul>' % "".join(
            '<li><a href="seasons.html#%s">%s</a><span class="mini">%s · %s</span></li>' % (e(x["key"]), e(x["name"]), e(x["sub"]), e(x["place"]))
            for x in season_items(seasons, "tw", ctx.now.date(), "now")[:5])) if season_items(seasons, "tw", ctx.now.date(), "now") else "",
        _tile("🏆 人氣排行榜", "rankings.html", '<ul class="lst">%s</ul>' % "".join(
            '<li><a href="rankings.html#%s">%s %s</a><span class="mini">第 1 名：%s</span></li>' % (e(x["key"]), x.get("icon", ""), e(x["title"]), e(x["items"][0]["name"]))
            for x in (d.get("rankings") or {}).get("lists", [])[:6])) if (d.get("rankings") or {}).get("lists") else "",
        _tile("📚 電子書", "books.html", thumbs([dict(x, img="") for x in b.get("items", [])] if ctx.book("x") else b.get("items", []),
                                             lambda x: onsite(ctx.book(x["name"]) or ctx.apple(x["url"]), "books.html"), lambda x: x.get("artist") or "")),
        _tile("🎁 優惠活動", "deals.html", '<ul class="lst">%s</ul>' % "".join(
            '<li><a href="%s"%s>%s</a><small>%s · %s</small></li>'
            % (e(onsite(x["url"], "deals.html")), "" if shop_kind(x["url"]) == "o" else ' target="_blank" rel="%s"' % ("sponsored nofollow noopener" if x.get("affiliate") else "noopener"), e(x["title"]),
               e(x.get("store") or ""), e(_deal_left(ctx, x)[0])) for x in active_deals(ctx)[:6])) if active_deals(ctx) else "",
        _tile("🎉 近期假日熱門活動", "popular.html#events", '<ul class="lst">%s</ul>' % "".join(
            '<li><a href="%s" target="_blank" rel="noopener">%s</a> <small>%s・%s</small></li>' % (
                e(x["url"]), e(x["name"]), e(_ev_when(x)), e(x.get("place") or "台灣"))
            for x in (d.get("events") or {}).get("items", [])[:6])) if (d.get("events") or {}).get("items") else "",
        _tile("✈️ 熱門景點", "popular.html#travel", '<ul class="lst">%s</ul>' % "".join(
            '<li><a href="%s" target="_blank" rel="noopener">%d. %s</a><small>%s · %s 人次</small></li>'
            % (e(x["url"]), x["rank"], e(x["name"]), e(x.get("city") or ""), "{:,}".format(x["visitors"]))
            for x in (d.get("spots") or {}).get("items", [])[:6])) if (d.get("spots") or {}).get("items") else "",
        _tile("💱 今日匯率", "fx.html", fx_li),
        aff_tile_at(2),
        _tile("🎙️ 熱門 Podcast", "apps.html", thumbs(ap.get("podcasts", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("artist") or "", kind="Podcast 封面")),
        _tile("📱 熱門 App", "apps.html", thumbs(ap.get("apps", []), lambda x: ctx.apple(x["url"]), lambda x: x.get("genre") or "", kind="App 圖示")),
        _tile("✍️ 最新專欄", "blog/index.html", post_li),
        aff_tile_at(3),
    ]
    tabs = [("index.html", "探索"), ("trends.html", "熱門話題"), ("stocks.html", "財經"), ("etf.html", "ETF"), ("music.html", "音樂"), ("movies.html", "影音"), ("top10.html", "10大熱門"), ("popular.html", "美食運動旅遊"), ("rankings.html", "人氣排行"), ("deals.html", "優惠"),
            ("books.html", "閱讀"), ("health.html", "健康"), ("blog/index.html", "專欄")]
    # 首頁第一眼放站長原創的專欄（最新一篇大卡＋近期 4 篇），讓讀者和審核者先看到本站自己的內容；
    # 外部影音輪播移到捷徑下方，仍保留給想看熱門影片的讀者。
    top = '<style>%s</style>' % (HOME_CSS + SEARCH_CSS + FEAT_CSS)
    body = ('<div class="portal">'
            + featured_posts(posts) +
            '%s%s'
            '<div class="hero vids">%s</div>'
            '<div class="panel"><div class="ptabs">%s</div><div class="pgrid">%s</div></div>%s</div><script>%s</script>'
            % (search_bar() + chips + '<style>%s</style>' % SUPPORT_CSS + news_block(ctx) + (
                ('<section class="card sup"><h2>💚 支持本站・營運商品 <a class="mini" href="support.html">看全部 →</a></h2>'
                 '<p class="mini">透過以下聯盟連結購買，本站可獲得少量分潤，不會增加您的價格。</p><div class="spg">%s</div></section>'
                 % support_cards(ctx, 4)) if getattr(ctx, "products", None) else ""), _shortcuts(ctx), carousel, "".join('<a href="%s"%s>%s</a>' % (h, ' class="on"' if h == "index.html" else "", x) for h, x in tabs),
               "".join(tiles), ad_slot(ctx), WX_JS + SEARCH_BAR_JS + TAB_JS))
    return page(ctx, "index.html", ctx.site["name"], body, ctx.site.get("seo_description") or ctx.site["tagline"], top=top).replace('<main class="wrap">', '<main class="wrap portal">', 1)


FEAT_CSS = """
.feat{max-width:1120px;margin:4px auto 20px}
.feat .fhead{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px;margin:0 2px 10px;color:var(--mute);font-size:14px}
.feat .fhead b{color:var(--ink);font-size:18px}.feat .fhead a{margin-left:auto}
.fgrid{display:grid;grid-template-columns:3fr 2fr;gap:14px}@media(max-width:820px){.fgrid{grid-template-columns:1fr}}
.fmain{display:flex;flex-direction:column;justify-content:flex-end;min-height:260px;padding:22px;border-radius:18px;color:#fff}
.fmain:hover{text-decoration:none;filter:brightness(1.05)}.fmain .tag{align-self:flex-start;font-size:12px;padding:3px 10px;border-radius:999px;background:rgba(255,255,255,.18);color:#fff;border-color:rgba(255,255,255,.55)}
.fmain h2{color:#fff;font-size:24px;line-height:1.4;margin:10px 0 8px}.fmain p{margin:0 0 14px;opacity:.9;line-height:1.7;font-size:15px}
.fmain .btn{align-self:flex-start}@media(max-width:620px){.fmain{min-height:0;padding:18px}.fmain h2{font-size:20px}}
.fside{list-style:none;margin:0;padding:6px 16px;background:var(--card);border:1px solid var(--line);border-radius:18px}
.fside li{padding:12px 0;border-bottom:1px solid var(--line);line-height:1.5}.fside li:last-child{border-bottom:0}
.fside a{font-weight:600;color:var(--ink)}.fside small{display:block;color:var(--mute);margin-top:2px}
.hero.vids{padding:0;margin:0 auto 22px}
"""


def featured_posts(posts, n=5):
    """首頁最上方的站長專欄：最新一篇用大卡（標題＋摘要），其餘列在旁邊。沒有文章時不顯示。"""
    if not posts:
        return ""
    first, rest = posts[0], posts[1:n]
    side = "".join('<li><a href="blog/%s.html">%s</a><small>%s · %s</small></li>'
                   % (e(p["slug"]), e(p["title"]), e(p.get("label", "")), e(p["date"])) for p in rest)
    return ('<section class="feat" aria-label="站長每週精選"><div class="fhead"><b>✍️ 站長每週精選</b>'
            '<span>每週二、五更新，帶你看懂本站排行背後的故事</span><a href="blog/index.html">全部專欄 →</a></div>'
            '<div class="fgrid"><a class="fmain g1" href="blog/%s.html"><span class="tag">最新專欄 · %s · %s</span>'
            '<h2>%s</h2><p>%s</p><span class="btn">閱讀全文 →</span></a>%s</div></section>'
            % (e(first["slug"]), e(first.get("label", "")), e(first["date"]), e(first["title"]), e(first.get("excerpt", "")),
               ('<ul class="fside">%s</ul>' % side) if side else ""))


def takedown_html(site):
    """權利人通知管道。沒有設定聯絡信箱時，不寫無法做到的承諾。"""
    mail = e(site.get("contact_email") or "")
    if not mail:
        return "<p>聯絡信箱設定中。</p>"
    return ('<p>如果您是權利人，認為本站內容侵害您的權利，請來信 <a href="mailto:%s?subject=%s">%s</a>，並提供：</p>'
            '<ul><li>您的姓名或單位，以及聯絡方式</li><li>受侵害的作品或權利說明</li><li>本站頁面網址與具體位置</li></ul>'
            '<p>我們收到後會儘速確認，有疑慮的內容會先移除或停止顯示，再回信告知處理結果。您提供的資料只用於處理這次通知。</p>'
            '<h2>聯絡我們</h2><p><a href="mailto:%s">%s</a></p>' % (mail, quote("侵權通知"), mail, mail, mail))


def about_page(ctx):
    body = """<h1>關於本站與揭露</h1><div class="card"><article>
<p>%s 以程式自動彙整公開資料，每日自動更新。</p>
<h2>資料來源與授權</h2><p>%s。各頁面另有個別出處標示；排行榜只列標題並連回原平台。</p>
<h2>聯盟行銷揭露</h2><p>本站部分連結為聯盟行銷連結（標示「贊助推薦」或連往購物平台），若您透過連結消費，本站可能獲得佣金，您的購買價格不會因此提高。商品推薦依主題相關性自動配對。</p>
<h2>投資免責</h2><p>本站所有理財內容為數據整理與教育資訊，非證券投資顧問業務，不提供個別有價證券之買賣建議。投資前請詳閱公開說明書並自行評估風險。</p>
<h2>內容說明</h2><p>資料由程式自公開資料彙整，僅供參考，可能有疏漏；若發現錯誤歡迎來信更正。另請參閱<a href="privacy.html">隱私權政策</a>。</p>
<h2>著作權</h2><p>排行榜僅列標題並連結至原始平台，不刊登專輯封面、電影海報與影片縮圖；作品名稱與內容的著作權、商標權屬原權利人所有。</p>
<h2 id="takedown">侵權通知與下架</h2>%s</article></div>""" % (
        e(ctx.site["name"]), SOURCES_HTML, takedown_html(ctx.site))
    return page(ctx, "about.html", "關於與揭露", body)


# ------------------------------------------------------------- 搜尋 ----
SEARCH_CSS = """
.sbox [hidden]{display:none!important}
.sbox{position:relative;max-width:760px;margin:6px auto 18px}
.sbox .search{display:flex;align-items:center;gap:2px;margin:0;background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 6px;box-shadow:0 2px 10px rgba(0,0,0,.06)}
.sbox .search input{flex:1;border:0;background:transparent;color:var(--ink);font-size:16px;outline:none;min-width:0;padding:6px 4px}
.sbox .ib{border:0;background:transparent;color:var(--ink);width:40px;height:40px;border-radius:999px;cursor:pointer;display:flex;align-items:center;justify-content:center;flex:none}
.sbox .ib:hover,.sbox .ib.on{background:var(--brand2);color:var(--brand)}.sbox .ib svg{width:22px;height:22px}
.sbox .mic.rec{background:#d92d20;color:#fff;animation:pulse 1.2s infinite}@keyframes pulse{50%{opacity:.6}}
.sbox .go{border:0;background:var(--brand);color:#fff;border-radius:999px;padding:8px 18px;font-weight:700;cursor:pointer;flex:none}
@media (prefers-color-scheme:dark){.sbox .go{color:#062b27}}
.smenu{position:absolute;left:0;top:54px;z-index:20;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:6px;min-width:220px;box-shadow:0 8px 28px rgba(0,0,0,.18)}
.smenu label{display:flex;align-items:center;gap:12px;padding:10px 14px;border-radius:10px;cursor:pointer;font-size:15px}
.smenu label:hover{background:var(--brand2)}.smenu svg{width:20px;height:20px;flex:none}.smenu small{display:block;color:var(--mute);font-size:12px}
.vh{position:absolute;width:1px;height:1px;opacity:0;overflow:hidden;pointer-events:none}
.lprev{display:flex;align-items:center;gap:10px;margin-top:10px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:8px 10px;flex-wrap:wrap}
.lprev img{width:52px;height:52px;object-fit:cover;border-radius:8px}.lprev span{flex:1;min-width:120px;font-size:13px;color:var(--mute)}
.lprev .btn{border:0;cursor:pointer}
.lprev .x{border:0;background:transparent;color:var(--mute);cursor:pointer;font-size:14px}
.smsg{font-size:13px;color:var(--mute);text-align:center;margin-top:6px;min-height:1em}
.sres h2{font-size:16px;color:var(--mute);margin:22px 0 8px}.sres .card{margin-bottom:8px;padding:12px 14px}
.sres .card a{font-weight:600}.sres mark{background:var(--brand2);color:inherit;border-radius:3px}
.gbtn{display:flex;align-items:center;justify-content:center;gap:8px;margin:16px auto;max-width:360px}
"""

_IC = {
    "plus": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    "mic": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>',
    "img": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/></svg>',
    "cam": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/></svg>',
    "file": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5 12.5 20a5 5 0 0 1-7-7L14 4.5a3.3 3.3 0 0 1 4.7 4.7L10.2 17.7a1.7 1.7 0 0 1-2.4-2.4L15.5 7.6"/></svg>',
}


def search_bar(pre="", q=""):
    """含 ＋選單（相片庫／攝影機／檔案）與語音輸入的搜尋框。照片送到 Google 智慧鏡頭。"""
    return ('<div class="sbox">'
            '<form class="search" action="%(pre)ssearch.html" role="search">'
            '<button type="button" class="ib plus" aria-label="更多輸入方式" aria-expanded="false">%(plus)s</button>'
            '<input name="q" value="%(q)s" placeholder="搜尋本站文章、榜單、影音…" aria-label="搜尋" autocomplete="off" enterkeyhint="search">'
            '<button type="button" class="ib mic" aria-label="語音搜尋" hidden>%(mic)s</button>'
            '<button class="go">搜尋</button></form>'
            '<div class="smenu" hidden>'
            '<label for="sf-lib">%(img)s<div>相片庫<small>用 Google 智慧鏡頭搜圖</small></div></label>'
            '<label for="sf-cam">%(cam)s<div>攝影機<small>拍照後用智慧鏡頭搜尋</small></div></label>'
            '<label for="sf-file">%(file)s<div>檔案<small>圖片或文字檔（.txt .md .csv）</small></div></label></div>'
            '<form class="lensf" method="post" enctype="multipart/form-data" action="https://lens.google.com/v3/upload" target="_blank">'
            '<input class="vh" type="file" id="sf-lib" accept="image/*" tabindex="-1">'
            '<input class="vh" type="file" id="sf-cam" accept="image/*" capture="environment" tabindex="-1">'
            '<input class="vh" type="file" id="sf-file" accept="image/*,.txt,.md,.csv,.json,text/plain" tabindex="-1">'
            '<div class="lprev" hidden><img alt=""><span>已選擇圖片，按右邊按鈕在新分頁用 Google 智慧鏡頭辨識</span>'
            '<button class="btn" type="submit">用 Google 智慧鏡頭搜尋</button><button class="x" type="button">取消</button></div></form>'
            '<div class="smsg" aria-live="polite"></div></div>'
            % {"pre": pre, "q": e(q), "plus": _IC["plus"], "mic": _IC["mic"], "img": _IC["img"], "cam": _IC["cam"], "file": _IC["file"]})


SEARCH_BAR_JS = r"""
(function(){var box=document.querySelector(".sbox");if(!box)return;
var f=box.querySelector("form.search"),q=f.q,plus=box.querySelector(".plus"),menu=box.querySelector(".smenu"),msg=box.querySelector(".smsg");
var lf=box.querySelector(".lensf"),prev=box.querySelector(".lprev"),ins=lf.querySelectorAll("input[type=file]");
function say(t){msg.textContent=t||""}
function setMenu(o){menu.hidden=!o;plus.classList.toggle("on",o);plus.setAttribute("aria-expanded",o)}
plus.onclick=function(ev){ev.stopPropagation();setMenu(menu.hidden)};
document.addEventListener("click",function(ev){if(!box.contains(ev.target))setMenu(false)});
menu.querySelectorAll("label").forEach(function(l){l.addEventListener("click",function(){setTimeout(function(){setMenu(false)},0)})});
function reset(){ins.forEach(function(i){i.value="";i.removeAttribute("name")});prev.hidden=true;var im=prev.querySelector("img");if(im.src)URL.revokeObjectURL(im.src);im.removeAttribute("src")}
prev.querySelector(".x").onclick=function(){reset();say("")};
lf.addEventListener("submit",function(){say("已在新分頁開啟 Google 智慧鏡頭");setTimeout(reset,1500)});
ins.forEach(function(inp){inp.addEventListener("change",function(){var fl=inp.files&&inp.files[0];if(!fl)return;
 ins.forEach(function(o){if(o!==inp){o.value="";o.removeAttribute("name")}});
 if(/^image\//.test(fl.type)){inp.name="encoded_image";prev.querySelector("img").src=URL.createObjectURL(fl);prev.hidden=false;say("");return}
 if(fl.size>2e6){say("檔案太大，請選 2MB 以內的文字檔");inp.value="";return}
 var r=new FileReader();r.onload=function(){var t=(String(r.result).split(/\r?\n/).map(function(x){return x.replace(/[\t,;|]+/g," ").replace(/\s+/g," ").trim()}).filter(Boolean)[0]||"").slice(0,60);
  inp.value="";if(!t){say("檔案裡沒有可搜尋的文字");return}q.value=t;f.submit()};
 r.onerror=function(){say("無法讀取這個檔案")};r.readAsText(fl)})});
var SR=window.SpeechRecognition||window.webkitSpeechRecognition,mic=box.querySelector(".mic");
if(SR){mic.hidden=false;var rec=null;
 mic.onclick=function(){if(rec){rec.stop();return}
  rec=new SR();rec.lang="zh-TW";rec.interimResults=true;rec.maxAlternatives=1;var fin="";
  rec.onstart=function(){mic.classList.add("rec");say("請說話…")};
  rec.onresult=function(ev){var t="";for(var i=0;i<ev.results.length;i++){t+=ev.results[i][0].transcript;if(ev.results[i].isFinal)fin=t}q.value=t};
  rec.onerror=function(ev){say(ev.error=="not-allowed"||ev.error=="service-not-allowed"?"請允許瀏覽器使用麥克風":(ev.error=="no-speech"?"沒有聽到聲音，請再試一次":"語音辨識失敗，請再試一次"))};
  rec.onend=function(){mic.classList.remove("rec");rec=null;if((fin||q.value).trim()){say("");f.submit()}else if(msg.textContent=="請說話…")say("")};
  try{rec.start()}catch(x){rec=null;say("語音辨識無法啟動")}}}
f.addEventListener("submit",function(ev){if(!q.value.trim()){ev.preventDefault();q.focus()}});
})();
"""

SEARCH_PAGE_JS = r"""
(function(){var P=new URLSearchParams(location.search),q=(P.get("q")||"").trim(),out=document.getElementById("sres"),hd=document.getElementById("shd");
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function norm(s){return String(s||"").toLowerCase().normalize("NFKC")}
var g="https://www.google.com/search?q="+encodeURIComponent(q);
function gBtn(big){return '<a class="btn gbtn" href="'+g+'" target="_blank" rel="noopener">'+(big?"改用 Google 搜尋「"+esc(q)+"」":"在 Google 搜尋更多")+" →</a>"}
if(!q){hd.textContent="輸入關鍵字，搜尋本站的文章、排行榜與影音";return}
document.title="搜尋：「"+q+"」｜"+document.title.split("｜").pop();
hd.textContent="正在搜尋「"+q+"」…";
fetch("search.json").then(function(r){return r.json()}).then(function(idx){
 var terms=norm(q).split(/\s+/).filter(Boolean),hit=[];
 idx.forEach(function(x){var t=norm(x.t),s=norm(x.s)+" "+norm(x.c),sc=0;
  for(var i=0;i<terms.length;i++){var w=terms[i];if(t.indexOf(w)>=0)sc+=t.indexOf(w)==0?4:3;else if(s.indexOf(w)>=0)sc+=1;else return}
  hit.push([sc+(x.w||0),x])});
 hit.sort(function(a,b){return b[0]-a[0]});
 if(!hit.length){hd.innerHTML="本站找不到「"+esc(q)+"」的相關內容";out.innerHTML=gBtn(true);return}
 hd.textContent="本站找到 "+hit.length+" 筆「"+q+"」的結果";
 var re=new RegExp("("+terms.map(function(w){return w.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")}).join("|")+")","gi");
 function hl(s){return esc(s).replace(re,"<mark>$1</mark>")}
 var groups={},order=[];hit.slice(0,120).forEach(function(h){var c=h[1].c;if(!groups[c]){groups[c]=[];order.push(c)}groups[c].push(h[1])});
 var html=gBtn(true);
 order.forEach(function(c){html+="<h2>"+esc(c)+"（"+groups[c].length+"）</h2>";groups[c].forEach(function(x){
  var ext=/^https?:/.test(x.u),rel=ext?' target="_blank" rel="'+(x.sp?"sponsored nofollow ":"")+'noopener"':"";
  html+='<div class="card">'+(x.sp?'<span class="tag">贊助推薦</span> ':"")+'<a href="'+esc(x.u)+'"'+rel+">"+hl(x.t)+"</a>"+(x.s?'<div class="mini">'+hl(x.s)+"</div>":"")+"</div>"})});
 out.innerHTML=html+gBtn(false)})
.catch(function(){hd.textContent="搜尋資料載入失敗";out.innerHTML=gBtn(true)})})();
"""


def search_index(ctx, d, posts):
    """產生站內搜尋用的索引（search.json）。t=標題 u=連結 c=分類 s=說明 w=權重 sp=贊助"""
    idx = []

    def add(t, u, c, s="", w=0, sp=False):
        if t and u:
            x = {"t": t, "u": u, "c": c}
            if s:
                x["s"] = s
            if w:
                x["w"] = w
            if sp:
                x["sp"] = 1
            idx.append(x)

    for h, t in NAV:
        add(t, h, "本站頁面", w=2)
    add("關於與揭露", "about.html", "本站頁面")
    for p in posts:
        add(p["title"], "blog/%s.html" % p["slug"], "專欄文章", "%s · %s · %s" % (p.get("label", ""), p["date"], p.get("excerpt", "")), w=3)
    s = d.get("stocks") or {}
    for x in s.get("picks", []):
        add("%s %s" % (x["code"], x["name"]), kline_url(x["code"]), "潛力觀察股（K 線圖）", "殖利率 %.1f%% · 本益比 %.1f · 淨值比 %.2f" % (x["yield"], x["pe"], x["pb"]), w=1)
    t = d.get("etf") or {}
    seen = set()
    for key, lab in (("top_premium", "溢價"), ("top_discount", "折價"), ("inflow", "申購熱度")):
        for x in t.get(key, []):
            if x["code"] in seen:
                continue
            seen.add(x["code"])
            sub = "折溢價 %+.2f%%" % x["premium"] if x.get("premium") is not None else lab
            add("%s %s" % (x["code"], x.get("name") or ""), kline_url(x["code"]), "ETF（K 線圖）", sub, w=1)
    for x in (d.get("fx") or {}).get("rates", []):
        add("%s %s 匯率" % (x["name"], x["cur"]), "fx.html", "匯率", "1 %s ≈ %s 新台幣" % (x["cur"], x["twd_per"]))
    m = d.get("music") or {}
    for key, lab in (("zh", "華語榜"), ("en", "英文榜")):
        for x in m.get(key, []):
            add(x["name"], ctx.apple(x.get("url")), "音樂", "%s第 %d 名 · %s" % (lab, x["rank"], x.get("artist") or ""))
    for x in (d.get("books") or {}).get("items", []):
        add(x["name"], ctx.book(x["name"]) or ctx.apple(x.get("url")), "電子書", "第 %d 名 · %s" % (x["rank"], x.get("artist") or ""))
    for x in (d.get("movies") or {}).get("items", []):
        add(x["name"], ctx.apple(tv_movie_url(x.get("url"))), "電影", "第 %d 名 · %s" % (x["rank"], x.get("genre") or ""))
    a = d.get("apps") or {}
    for x in a.get("apps", []):
        add(x["name"], ctx.apple(x.get("url")), "App", "免費榜第 %d 名 · %s" % (x["rank"], x.get("genre") or ""))
    for x in a.get("podcasts", []):
        add(x["name"], ctx.apple(x.get("url")), "Podcast", "第 %d 名 · %s" % (x["rank"], x.get("artist") or ""))
    for k, t, ic, desc, items, sub in top10_sets(d):
        for x in items:
            add(x["name"], x["url"], t, "第 %d 名 · %s" % (x["rank"], sub(x)), w=1)
    for x in (d.get("spots") or {}).get("items", []):
        add(x["name"], x["url"], "熱門景點", "%s · 全年 %s 人次" % (x.get("city") or "", "{:,}".format(x["visitors"])), w=1)
    for k, lab in (("food", "美食影片"), ("sports", "運動影片"), ("travel", "旅遊影片")):
        for x in (d.get("lifestyle") or {}).get(k, []):
            add(x["name"], x["url"], lab, x.get("artist") or "")
    for x in ctx.health_links:
        add(x["title"], x["url"], "醫院衛教", "%s · %s" % (x.get("org") or "", x.get("desc") or ""), w=1)
    for x in ctx.anime:
        if x.get("title") and x.get("links"):
            add(x["title"], "top10.html#anime-%s" % x.get("kind", "jp"), "動漫推薦", "%s · %s" % (x.get("alt") or "", x.get("desc") or ""))
    for x in active_deals(ctx):
        add(x["title"], x["url"], "優惠活動", "%s · %s · %s" % (x.get("store") or "", dict((k, t) for k, t, _ in DEAL_CATS).get(x.get("cat"), ""), x.get("desc") or ""),
            w=2, sp=bool(x.get("affiliate")))
    tr = d.get("trends") or {}
    for x in tr.get("hot", []):
        add(x["q"], x["url"], "熱門話題（維基百科）", "%s · 單日 %s 次閱讀" % (x.get("desc") or "", "{:,}".format(x.get("views") or 0)))
    for x in tr.get("faq", []):
        add(x["q"], x["url"], "冷知識（維基百科）")
    for p in ctx.products:
        add(p["name"], p["url"], "推薦商品", p.get("desc", ""), sp=True)
    return idx


def search_page(ctx, d=None):
    tr = (d or {}).get("trends") or {}
    more = ('<div class="grid" style="margin-top:28px"><div class="card"><h3>🔥 熱門話題</h3>%s</div>'
            '<div class="card"><h3>💡 你知道嗎？冷知識</h3>%s</div></div>%s'
            % (hot_list(tr.get("hot", []), 10), faq_list(tr.get("faq", []), 6), WIKI_CC)) if tr else ""
    body = ('<style>%s</style><h1>搜尋</h1>%s<p class="sub" id="shd"></p><div class="sres" id="sres"></div>%s'
            '<noscript><p class="note">搜尋功能需要開啟 JavaScript。</p></noscript><script>%s%s</script>'
            % (SEARCH_CSS, search_bar(), more, SEARCH_BAR_JS, SEARCH_PAGE_JS))
    html = page(ctx, "search.html", "搜尋", body, "搜尋本站文章、排行榜與影音")
    return html.replace("<head><meta charset=\"utf-8\">", "<head><meta charset=\"utf-8\"><meta name=\"robots\" content=\"noindex,follow\">", 1)


def privacy_page(ctx):
    site = ctx.site
    extra = []
    if site.get("cf_beacon_token"):
        extra.append("<li>Cloudflare Web Analytics：統計各頁瀏覽次數、來源網站、國家與裝置類型等匯總數據。它不使用 Cookie 或瀏覽器儲存，也不會追蹤或辨識個人，詳見 <a href=\"https://www.cloudflare.com/privacypolicy/\" target=\"_blank\" rel=\"noopener\">Cloudflare 隱私權政策</a>。畫面右下角的「累計瀏覽人次」就是用這份匯總數字加總而來。</li>")
    if site.get("ga4_id"):
        extra.append("<li>Google Analytics：統計瀏覽量與點擊，會使用 Cookie。可參考 <a href=\"https://policies.google.com/technologies/partner-sites\" target=\"_blank\" rel=\"noopener\">Google 如何使用合作夥伴網站的資訊</a>。</li>")
    if site.get("adsense_client"):
        extra.append("<li>Google AdSense：顯示廣告，Google 與合作廠商可能使用 Cookie 依您的瀏覽紀錄投放廣告。您可在 <a href=\"https://adssettings.google.com\" target=\"_blank\" rel=\"noopener\">Google 廣告設定</a> 關閉個人化廣告。</li>")
    contact = ('<p>如有任何隱私問題，請來信 <a href="mailto:%s">%s</a>。</p>' % (e(site["contact_email"]), e(site["contact_email"]))) \
        if site.get("contact_email") else '<p>如有任何隱私問題，請透過<a href="about.html">關於頁</a>的聯絡方式與我們聯繫。</p>'
    body = """<h1>隱私權政策</h1><p class="sub">最後更新：%(d)s</p><div class="card"><article>
<p>%(name)s（以下稱本站）重視您的隱私。本站不需要註冊，也不會要求您提供姓名、電話等個人資料。</p>
<h2>本站蒐集的資訊</h2><ul>
<li>網站主機：本站由 GitHub Pages 提供主機服務，GitHub 可能為了安全與維運記錄連線的 IP 位址等技術資訊，詳見 <a href="https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement" target="_blank" rel="noopener">GitHub 隱私權聲明</a>。</li>
<li>瀏覽器本機儲存：本站可能在您的瀏覽器儲存少量偏好設定，不會傳送給本站。</li>%(extra)s</ul>
<h2>聯盟行銷連結</h2><p>本站部分連結為聯盟行銷連結。點擊後，購物平台或聯盟行銷平台（例如通路王、聯盟網、博客來）可能使用 Cookie 記錄這次點擊，以計算推薦佣金。這些資料由各平台依其隱私權政策處理。</p>
<h2>搜尋功能</h2><ul>
<li>站內搜尋在您的瀏覽器內完成，關鍵字不會傳送給本站。</li>
<li>語音搜尋使用瀏覽器內建的語音辨識，部分瀏覽器（例如 Chrome）會把語音送到其供應商的伺服器辨識。</li>
<li>選擇圖片後，只有在您按下「用 Google 智慧鏡頭搜尋」時，圖片才會傳送給 Google；文字檔只在您的瀏覽器內讀取。</li></ul>
<h2>第三方內容</h2><p>本站的排行榜使用 YouTube API 服務、Apple、Netflix 等平台的公開資料，點擊連結會前往這些平台，並適用其隱私權政策。使用 YouTube 相關內容即表示您同意 <a href="https://www.youtube.com/t/terms" target="_blank" rel="noopener">YouTube 服務條款</a>，Google 對資料的處理請見 <a href="https://policies.google.com/privacy" target="_blank" rel="noopener">Google 隱私權政策</a>。</p>
<h2>外語翻譯</h2><p>瀏覽器語言不是中文的訪客，畫面下方會出現翻譯提示。只有在您點選後，才會透過 Google 翻譯開啟本站的翻譯版本，此時頁面內容會經由 Google 翻譯處理，適用 <a href="https://policies.google.com/privacy" target="_blank" rel="noopener">Google 隱私權政策</a>；不點選則不會傳送任何資料。按 ✕ 關閉後，本站只會在您的瀏覽器記住「不再顯示」，不會收集任何個人資料。</p>
<h2>聯絡我們</h2>%(contact)s</article></div>""" % {"d": e(site.get("privacy_updated") or ctx.now.strftime("%Y-%m-%d")), "name": e(site["name"]), "extra": "".join(extra), "contact": contact}
    return page(ctx, "privacy.html", "隱私權政策", body, "%s的隱私權政策" % site["name"])


def share_page(ctx, posts):
    """站長用：今日社群貼文，一鍵複製或直接開 Threads 發文（不列入搜尋引擎）。"""
    cards = "".join(
        '<div class="card sp"><h3>%s</h3><pre>%s</pre><p class="mini">%d / 500 字</p>'
        '<button class="btn cp" type="button">複製</button> '
        '<a class="btn" href="https://www.threads.net/intent/post?text=%s" target="_blank" rel="noopener">開 Threads 發文 →</a></div>'
        % (e(p["title"]), e(p["text"]), len(p["text"]), quote(p["text"])) for p in posts) or '<p class="mini">今天沒有可用的排行資料。</p>'
    body = ('<style>.sp pre{white-space:pre-wrap;word-break:break-word;font:inherit;font-size:14px;background:var(--bg);padding:10px;border-radius:8px;margin:8px 0}'
            '.sp .btn{border:0;cursor:pointer}</style>'
            '<h1>今日社群貼文</h1><p class="sub">%s 自動整理，可直接貼到 Threads、Facebook、IG、LINE 社群。按「開 Threads 發文」會開啟 Threads 的發文畫面，確認後再按發佈。</p>'
            '<div class="grid">%s</div><p class="note">此頁僅供站長使用，不會出現在搜尋引擎。貼文內容取自本站排行，連結附 utm 參數，可在 GA4「流量獲取」看到從 Threads 來的讀者。</p>'
            '<script>document.querySelectorAll(".cp").forEach(function(b){b.onclick=function(){var t=b.parentNode.querySelector("pre").innerText;'
            '(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(function(){b.textContent="已複製 ✓"},function(){'
            'var r=document.createRange();r.selectNodeContents(b.parentNode.querySelector("pre"));var s=getSelection();s.removeAllRanges();s.addRange(r);b.textContent="已選取，請按複製"})}})</script>'
            % (ctx.now.strftime("%Y-%m-%d"), cards))
    html = page(ctx, "share.html", "今日社群貼文", body, "今日排行社群貼文")
    return html.replace("<head><meta charset=\"utf-8\">", "<head><meta charset=\"utf-8\"><meta name=\"robots\" content=\"noindex,nofollow\">", 1)
