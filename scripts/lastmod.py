"""sitemap 的 lastmod：只有頁面主要內容真的改變時才更新日期。

每次建置取出 <main> 裡的文字與連結、去掉每次都會變的雜訊（廣告、贊助商品、即時新聞、更新時間、觀看次數等），
算出指紋後和 data/latest/lastmod.json 的上次紀錄比對；相同就沿用舊日期，不同才改成今天。
"""
import hashlib
import re
from html.parser import HTMLParser

VOID = {"img", "br", "hr", "input", "meta", "link", "source", "wbr", "area", "base", "col", "embed", "track"}
SKIP_TAGS = {"script", "style", "aside", "form", "button"}
# 廣告、贊助商品、即時新聞、輪播、收盤標籤：不算頁面本身的內容更新
SKIP_CLASSES = {"ad", "aff", "spc", "sup", "tick", "newsb", "cbadge", "car", "visits"}
NOISE = [
    re.compile(r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?"),  # 日期、更新時間
    re.compile(r"\d{1,2}/\d{1,2}(?:\s*[～~-]\s*\d{1,2}/\d{1,2})?"),  # 統計區間（每天往後移一天）
    re.compile(r"[\d.,]+\s*(?:億|萬)?\s*(?:次觀看|次查詢|人次)"),
    re.compile(r"觀看\s*[\d.,]+\s*萬?次|(?:還有|剩|倒數)\s*\d+\s*天"),
]


class _Main(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0  # 在 <main> 內的層數
        self.skip = 0   # 在略過區塊內的層數
        self.out = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        if not self.depth:
            if tag == "main":
                self.depth = 1
            return
        a = dict(attrs)
        self.depth += 1
        classes = set((a.get("class") or "").split())
        if self.skip or tag in SKIP_TAGS or classes & SKIP_CLASSES or (tag == "a" and "tile" in classes):
            self.skip += 1

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID or not self.depth:
            return
        self.depth -= 1
        if self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if self.depth and not self.skip:
            self.out.append(data)


def fingerprint(html):
    if "<main" not in html:  # 小遊戲、文章原始內容：直接比對全文
        return hashlib.sha1(html.encode("utf-8")).hexdigest()[:16]
    p = _Main()
    p.feed(html)
    text = " ".join("".join(x + " " for x in p.out).split())
    for r in NOISE:
        text = r.sub("", text)
    return hashlib.sha1(" ".join(text.split()).encode("utf-8")).hexdigest()[:16]


def update(records, pages, today, first_dates=None):
    """回傳新的紀錄 {路徑: {"hash", "date"}}。pages 是 {路徑: HTML}；first_dates 是第一次出現時的日期（例如文章發布日）。"""
    out = {}
    for path, html in pages.items():
        h, old = fingerprint(html), (records or {}).get(path) or {}
        if old.get("hash") == h and old.get("date"):
            date = old["date"]
        elif old:
            date = today
        else:
            date = min((first_dates or {}).get(path) or today, today)
        out[path] = {"hash": h, "date": date}
    return out
