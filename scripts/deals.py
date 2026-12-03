"""優惠活動：每日自動搜尋、檢查連結、清除過期或失效的活動。

流程（每天只做一次，結果存在 data/latest/）：
1. 有 ANTHROPIC_API_KEY 時，用 Claude 的網路搜尋（只限 config/deals.json 的 sources 官方網域）
   找台灣進行中的優惠活動。網址必須真的出現在搜尋結果裡、而且屬於官方網域，才會收錄。
2. 檢查所有活動連結：遵守各網站 robots.txt；404／410、網域不存在、或被導回首頁算失效。
   連續 2 天失效就移除。403、逾時等無法判斷的情況不移除。
3. 已過期的活動從 config/deals.json 刪除（改動會留在 Git 紀錄，可以找回）。
"""
import json
import os
import re
import socket
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import date, timedelta
from urllib.parse import urlparse

from util import CONFIG_DIR, DATA_DIR, load_json, save_json

AUTO = os.path.join(DATA_DIR, "latest", "deals_auto.json")
CHECKS = os.path.join(DATA_DIR, "latest", "deal_checks.json")
LOG = os.path.join(DATA_DIR, "latest", "deals_log.json")
CFG = os.path.join(CONFIG_DIR, "deals.json")
CATS = {"food", "clothing", "home", "travel", "fun", "anniversary"}
UA = "DailyRankBot/1.0 (+https://www.yours-news.com/about.html)"


def _host_ok(url, sources):
    h = (urlparse(url).hostname or "").lower()
    return url.startswith("https://") and any(h == s or h.endswith("." + s) for s in sources)


# ---------------------------------------------------------------- 搜尋 ----
PROMPT = """今天是 {today}（台灣時間）。請用網路搜尋，找出台灣目前「進行中」或「7 天內即將開始」的官方優惠活動，
例如週年慶、雙 11／雙 12、季節特賣、會員日、外送或旅遊優惠。分類：
food（食：外送、餐飲、超市）、clothing（衣：服飾、鞋包、美妝）、home（住：家電、家具、住宿）、
travel（行：機票、交通、旅遊行程）、fun（娛樂：影音、遊戲、票券）、anniversary（週年慶／大型特惠）。

規則：
- 只能使用搜尋結果中「商家官方網站」的活動頁，網址必須原封不動取自搜尋結果。
- 活動名稱、折扣、日期都要是官方頁面寫明的；查不到明確結束日期的活動不要列出。
- 不要寫誇大或推測的內容，desc 用 30 字內客觀描述優惠內容。
- 每個分類最多 3 個，總共最多 12 個；找不到就少列，不要湊數。

最後只輸出一個 JSON 陣列，不要其他文字：
[{{"title":"活動名稱","store":"商家","cat":"分類代碼","start":"YYYY-MM-DD 或空字串","end":"YYYY-MM-DD","url":"https://...","desc":"優惠內容","code":"優惠碼或空字串"}}]"""


def discover(today, sources, model):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        return None
    try:
        resp = anthropic.Anthropic(max_retries=2).messages.create(
            model=model, max_tokens=6000,
            messages=[{"role": "user", "content": PROMPT.format(today=today)}],
            tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 8, "allowed_domains": sources,
                    "user_location": {"type": "approximate", "country": "TW", "timezone": "Asia/Taipei"}}])
    except Exception as ex:  # noqa: BLE001
        print("[deals] search failed:", type(ex).__name__, ex)
        return None
    seen_urls = set()
    for b in resp.content:  # 只收搜尋結果裡真的出現過的網址，避免 AI 自己編網址
        if getattr(b, "type", "") == "web_search_tool_result" and isinstance(getattr(b, "content", None), list):
            seen_urls.update(getattr(r, "url", "") for r in b.content)
    text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")
    m = re.search(r"\[.*\]", text, re.S)
    try:
        items = json.loads(m.group(0)) if m else []
    except ValueError:
        print("[deals] invalid JSON from search")
        return None
    out = []
    for x in items if isinstance(items, list) else []:
        url = str(x.get("url", "")).strip()
        end, start = str(x.get("end", "")), str(x.get("start", "") or "")
        if url not in seen_urls or not _host_ok(url, sources) or x.get("cat") not in CATS:
            continue
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", end) or end < today or (start and (start > end or not re.match(r"^\d{4}-\d{2}-\d{2}$", start))):
            continue
        out.append({"title": str(x.get("title", ""))[:60], "store": str(x.get("store", ""))[:30], "cat": x["cat"],
                    "start": start, "end": end, "url": url, "desc": str(x.get("desc", ""))[:80],
                    "code": str(x.get("code", ""))[:30], "auto": True})
    print("[deals] auto found %d (kept %d)" % (len(items) if isinstance(items, list) else 0, len(out)))
    return [x for x in out if x["title"]]


# ---------------------------------------------------------------- 檢查 ----
_robots = {}


def check(url):
    """回傳 ok / dead / unknown。"""
    p = urlparse(url)
    base = "%s://%s" % (p.scheme, p.netloc)
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser(base + "/robots.txt")
        try:
            rp.read()
        except Exception:  # noqa: BLE001
            rp = None
        _robots[base] = rp
    rp = _robots[base]
    if rp is not None and not rp.can_fetch(UA, url):
        return "unknown"  # 網站不允許程式存取：不檢查、不移除
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-TW"})
        with urllib.request.urlopen(req, timeout=15) as r:
            final = urlparse(r.geturl())
            r.read(2048)
        if p.path.strip("/") and not final.path.strip("/") and final.netloc.endswith(p.netloc.split(".", 1)[-1]):
            return "dead"  # 活動頁被導回首頁：通常代表活動已結束
        return "ok"
    except urllib.error.HTTPError as ex:
        return "dead" if ex.code in (404, 410) else "unknown"
    except urllib.error.URLError as ex:
        return "dead" if isinstance(ex.reason, socket.gaierror) else "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


# ---------------------------------------------------------------- 主流程 ----
def refresh(site, today_dt, model, do_network=True):
    """回傳要顯示的活動（手動＋自動，已排除過期與失效）。"""
    today = today_dt.strftime("%Y-%m-%d")
    cfg = load_json(CFG) or {"deals": []}
    manual = cfg.get("deals", [])
    sources = cfg.get("sources") or sorted({s["domain"] for s in site.get("shortcuts", []) if s.get("domain")})
    log = load_json(LOG) or {}
    auto_doc = load_json(AUTO) or {}
    auto = auto_doc.get("deals", [])
    if not do_network or log.get("date") == today:  # 今天已處理過
        return [x for x in manual + auto if not x.get("end") or x["end"] >= today]

    found = discover(today, sources, model)
    if found is not None:
        auto = found
    checks = load_json(CHECKS) or {}
    removed, kept_manual, kept_auto, new_checks = [], [], [], {}
    for is_manual, x in [(True, x) for x in manual] + [(False, x) for x in auto]:
        if x.get("end") and x["end"] < today:
            removed.append("%s（已過期）" % x.get("title"))
            continue
        if x.get("start") and x["start"] > (today_dt.date() + timedelta(days=60)).isoformat():
            (kept_manual if is_manual else kept_auto).append(x)
            continue
        st = check(x.get("url", ""))
        fails = (checks.get(x.get("url"), 0) + 1) if st == "dead" else 0
        new_checks[x.get("url")] = fails
        if fails >= 2:
            removed.append("%s（連結失效）" % x.get("title"))
            continue
        (kept_manual if is_manual else kept_auto).append(x)
    if kept_manual != manual:
        cfg["deals"] = kept_manual
        with open(CFG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
            f.write("\n")
    save_json(AUTO, {"date": today, "deals": kept_auto})
    save_json(CHECKS, new_checks)
    save_json(LOG, {"date": today, "removed": removed, "auto": len(kept_auto), "manual": len(kept_manual),
                    "searched": found is not None})
    for r in removed:
        print("[deals] removed:", r)
    return kept_manual + kept_auto


def _selftest():
    assert _host_ok("https://www.momoshop.com.tw/x", ["momoshop.com.tw"])
    assert not _host_ok("http://www.momoshop.com.tw/x", ["momoshop.com.tw"])
    assert not _host_ok("https://evil-momoshop.com.tw/x", ["momoshop.com.tw"])
    assert date.fromisoformat("2026-12-01")


if __name__ == "__main__":
    _selftest()
    print("ok")


# ------------------------------------------------- 健康衛教連結：每日檢查 ----
HCHECKS = os.path.join(DATA_DIR, "latest", "health_link_checks.json")


def health_links(today_dt, do_network=True):
    """回傳要顯示的衛教連結：每天檢查一次，連續 2 天失效先隱藏（不刪除設定檔，恢復後自動再顯示）。"""
    items = [x for x in ((load_json(os.path.join(CONFIG_DIR, "health_links.json")) or {}).get("items", []))
             if str(x.get("url", "")).startswith("https://") and x.get("title")]
    today = today_dt.strftime("%Y-%m-%d")
    st = load_json(HCHECKS) or {}
    if do_network and st.get("date") != today:
        fails = st.get("fails", {})
        new = {}
        for x in items:
            r = check(x["url"])
            new[x["url"]] = (fails.get(x["url"], 0) + 1) if r == "dead" else 0
            if new[x["url"]] >= 2:
                print("[health] hidden (link dead 2 days):", x["title"], x["url"])
        st = {"date": today, "fails": new}
        save_json(HCHECKS, st)
    return [x for x in items if st.get("fails", {}).get(x["url"], 0) < 2]
