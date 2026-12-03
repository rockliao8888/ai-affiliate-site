"""每日網站狀態報表：網站自動更新狀態、各排行資料筆數、內容與推薦商品、優惠活動，寄 email 給站長。
流量統計請直接到 Google Analytics（GA4）查看，報表內附連結。

環境變數（GitHub Secrets）：
  SMTP_USER      寄件的 Gmail 地址
  SMTP_PASS      Gmail 應用程式密碼（16 碼）
  MAIL_TO        （選填）收件人，預設同 SMTP_USER
  GITHUB_TOKEN / GITHUB_REPOSITORY  Actions 自動提供

不含任何訪客個人資料。
用法：python scripts/report.py [--dry-run]   # --dry-run 只印出、不寄信
"""
import glob
import json
import os
import smtplib
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape as e

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from util import ROOT, config, load_json  # noqa: E402

TW = timezone(timedelta(hours=8))


def _req(url, data=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers=dict({"Content-Type": "application/json"}, **(headers or {})),
                                 method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def github_runs(start):
    tok, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (tok and repo):
        return None
    j = _req("https://api.github.com/repos/%s/actions/runs?per_page=50&created=%%3E%%3D%s"
             % (repo, start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
             headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
    runs = [r for r in j.get("workflow_runs", []) if r.get("name") == "Auto update site" and r.get("status") == "completed"]
    fails = [r for r in runs if r.get("conclusion") not in ("success", "skipped")]
    return {"total": len(runs), "ok": len(runs) - len(fails), "fails": [(r.get("created_at", ""), r.get("html_url", "")) for r in fails]}


def content_stats(day):
    posts = [load_json(p) for p in glob.glob(os.path.join(ROOT, "data", "posts", "*.json"))]
    md = glob.glob(os.path.join(ROOT, "articles", "*.md"))
    md = [p for p in md if os.path.basename(p).lower() != "readme.md"]
    new = sum(1 for p in posts if p and p.get("date") == day) + sum(1 for p in md if os.path.basename(p).startswith(day))
    return {"posts": len([p for p in posts if p]) + len(md), "new": new}


def deals_status(day):
    """day = 昨天（YYYY-MM-DD）。回傳進行中、3 天內結束、昨天到期的活動數。"""
    from datetime import date
    today = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    soon = (date.fromisoformat(day) + timedelta(days=4)).isoformat()
    ds = [x for x in (config("deals.json") or {}).get("deals", []) if x.get("title")]
    ds += (load_json(os.path.join(ROOT, "data", "latest", "deals_auto.json")) or {}).get("deals", [])
    try:  # 百貨週年慶、量販與電商檔期（含官網確認、每年推估、固定購物節）
        import calendar_auto
        ds += calendar_auto.build((config("sales_calendar.json") or {}).get("items", []), date.fromisoformat(today), do_network=False)
    except Exception as ex:  # noqa: BLE001
        print("[report] calendar 讀取失敗：", ex)
    log = load_json(os.path.join(ROOT, "data", "latest", "deals_log.json")) or {}
    act = [x for x in ds if (not x.get("start") or x["start"] <= today) and (not x.get("end") or x["end"] >= today)]
    return {"active": len(act), "soon": [x["title"] for x in act if x.get("end") and x["end"] < soon],
            "expired": [x["title"] for x in ds if x.get("end") == day],
            "removed": log.get("removed", []) if log.get("date") == today else [],
            "auto": sum(1 for x in act if x.get("auto")), "searched": log.get("searched") if log.get("date") == today else None}


# 匯率、ETF、新聞依來源條款不存進公開 repo，報表讀不到，所以不列（網站上照常顯示）
DATA_LABELS = [("stocks", "台股潛力觀察"), ("mops", "重大訊息（公司數）"), ("trends", "熱門話題"),
               ("youtube", "YouTube 熱門影片／音樂"), ("lifestyle", "美食／運動／旅遊影片"), ("music", "Apple 熱門音樂"),
               ("books", "Apple 熱門書籍"), ("movies", "熱門電影"), ("apps", "熱門 App"), ("drama", "Netflix 追劇"),
               ("spots", "熱門景點")]


def _count(v):
    if isinstance(v, list):
        return len(v)
    if isinstance(v, dict):
        return sum(_count(x) for x in v.values())
    return 0


def data_status():
    """各排行榜目前快照的資料筆數；0 代表該區塊沒有資料（網站會自動隱藏）。"""
    rows = []
    for key, label in DATA_LABELS:
        d = load_json(os.path.join(ROOT, "data", "latest", key + ".json"))
        n = (len(d.get("by_code") or {}) if key == "mops" and isinstance(d, dict) else _count(d)) if d else 0
        rows.append((label, n))
    return rows


def affiliate_status():
    prods = (config("affiliates.json") or {}).get("products", [])
    todo = [p["name"] for p in prods if "example.com" in (p.get("url") or "")]
    return {"total": len(prods), "todo": todo}


# ---------------------------------------------------------------- 報表 ----
def _table(title, rows, head=("項目", "瀏覽次數")):
    if not rows:
        return "<h3>%s</h3><p style='color:#667085'>沒有資料</p>" % e(title)
    tr = "".join("<tr><td style='padding:4px 8px;border-bottom:1px solid #eee'>%s</td>"
                 "<td style='padding:4px 8px;border-bottom:1px solid #eee;text-align:right'>%s</td></tr>"
                 % (e(str(k)), "{:,}".format(v)) for k, v in rows)
    return ("<h3 style='margin:18px 0 6px'>%s</h3><table style='border-collapse:collapse;min-width:320px'>"
            "<tr><th style='text-align:left;padding:4px 8px'>%s</th><th style='text-align:right;padding:4px 8px'>%s</th></tr>%s</table>"
            % (e(title), head[0], head[1], tr))


def build_report(site, day_label, gh, content, aff, deals=None, data=None, social=None):
    base = site["base_url"].rstrip("/")
    ga = "https://analytics.google.com/analytics/web/"
    text, html = ["流量統計請到 Google Analytics 查看：" + ga], []
    html.append("<p style='background:#f0fdfa;border:1px solid #99f6e4;border-radius:8px;padding:10px 12px'>📈 流量統計（瀏覽人數、熱門頁面、來源、連結點擊）請到 "
                "<a href='%s'><b>Google Analytics</b></a> 查看；搜尋關鍵字請到 "
                "<a href='https://search.google.com/search-console'>Search Console</a>。</p>" % ga)
    if gh:
        line = "自動更新：%d 次成功、%d 次失敗" % (gh["ok"], len(gh["fails"]))
        text += ["", line] + ["  失敗：%s %s" % f for f in gh["fails"]]
        html.append("<h3 style='margin:18px 0 6px'>⚙️ 網站自動更新</h3><p>%s</p>%s" % (e(line), "".join(
            "<p>❌ <a href='%s'>%s 的執行紀錄</a></p>" % (e(u), e(t)) for t, u in gh["fails"])))
    if data:
        empty = [k for k, v in data if not v]
        text += ["", "排行資料筆數："] + ["  %s  %s" % (k, v) for k, v in data]
        html.append(_table("📊 各排行資料筆數", data, ("區塊", "筆數")))
        if empty:
            html.append("<p style='color:#b42318'>目前沒有資料（網站會先隱藏）：%s</p>" % e("、".join(empty)))
    text += ["", "文章：共 %d 篇，今天新增 %d 篇" % (content["posts"], content["new"]),
             "推薦商品：共 %d 個，還沒換成真實推廣連結 %d 個" % (aff["total"], len(aff["todo"]))]
    html.append("<h3 style='margin:18px 0 6px'>📝 內容與推薦商品</h3><p>文章共 %d 篇，今天新增 %d 篇。<br>推薦商品共 %d 個，還沒換成真實推廣連結：%d 個%s</p>"
                % (content["posts"], content["new"], aff["total"], len(aff["todo"]),
                   ("（%s）" % e("、".join(aff["todo"][:6]) + ("…" if len(aff["todo"]) > 6 else ""))) if aff["todo"] else ""))
    if deals is not None:
        line = "優惠活動：進行中 %d 個（自動搜尋 %d 個），3 天內結束 %d 個" % (deals["active"], deals["auto"], len(deals["soon"]))
        if deals["searched"] is False:
            line += "（AI 自動搜尋未啟用，不影響週年慶與賣場檔期）"
        text += [line]
        html.append("<h3 style='margin:18px 0 6px'>🎁 優惠活動</h3><p>%s%s%s</p>" % (e(line),
                    ("<br>即將結束：%s" % e("、".join(deals["soon"]))) if deals["soon"] else "",
                    ("<br>今天自動移除：%s" % e("、".join(deals["removed"]))) if deals["removed"] else ""))
    if social:
        text += ["", "今日 Threads 貼文（%d 則）：%s/share.html" % (len(social), base)]
        html.append("<h3 style='margin:18px 0 6px'>📣 今日 Threads 貼文</h3><p>手機打開 <a href='%s/share.html'><b>今日社群貼文頁</b></a>，"
                    "每則都有「複製」和「開 Threads 發文」按鈕；也可以直接長按下面文字複製。</p>%s" % (e(base), "".join(
                        "<p style='margin:12px 0 4px'><b>%s</b></p><pre style='white-space:pre-wrap;font-family:inherit;background:#f6f7f9;"
                        "border-radius:8px;padding:10px;margin:0'>%s</pre>" % (e(x["title"]), e(x["text"])) for x in social)))
    footer = ("<p style='color:#667085;font-size:12px;margin-top:24px'>統計期間：%s 00:00 到寄出時（台灣時間）。本報表不含任何訪客個人資料。<br>"
              "<a href='%s'>Google Analytics</a>｜<a href='%s'>打開網站</a></p>" % (e(day_label), ga, e(base)))
    status = ("更新 %d 成功／%d 失敗" % (gh["ok"], len(gh["fails"]))) if gh else "更新狀態未取得"
    subject = "【%s】%s 網站日報：%s" % (site["name"], day_label, status)
    body_html = ("<div style='font-family:-apple-system,\"Noto Sans TC\",\"Microsoft JhengHei\",sans-serif;color:#1d2433;max-width:640px'>"
                 "<h2 style='color:#0f766e;margin:0 0 4px'>📊 %s 每日報表</h2><p style='color:#667085;margin:0 0 12px'>%s</p>%s%s</div>"
                 % (e(site["name"]), e(day_label), "".join(html), footer))
    return subject, "\n".join(["%s 每日報表 %s" % (site["name"], day_label), ""] + text), body_html


def send_mail(subject, text, html):
    user, pw = os.environ.get("SMTP_USER"), os.environ.get("SMTP_PASS")
    to = os.environ.get("MAIL_TO") or user
    if not (user and pw):
        print("[report] SMTP_USER / SMTP_PASS 未設定，只印出報表、不寄信")
        return False
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))
    with smtplib.SMTP_SSL(os.environ.get("SMTP_HOST", "smtp.gmail.com"), int(os.environ.get("SMTP_PORT", "465")), timeout=30) as s:
        s.login(user, pw)
        s.sendmail(user, [x.strip() for x in to.split(",")], msg.as_string())
    print("[report] 已寄出給", to)
    return True


def main():
    dry = "--dry-run" in sys.argv
    site = config("site.json")
    today = datetime.now(TW).replace(hour=0, minute=0, second=0, microsecond=0)
    start = today  # 每天傍晚寄出，統計今天 00:00 到寄出當下
    day_label = start.strftime("%Y-%m-%d")
    yday = (today - timedelta(days=1)).strftime("%Y-%m-%d")
    try:
        gh = github_runs(start)
    except Exception as ex:  # noqa: BLE001
        print("[report] GitHub 失敗：", ex)
        gh = None
    subject, text, html = build_report(site, day_label, gh, content_stats(day_label), affiliate_status(), deals_status(yday), data_status(),
                                             (load_json(os.path.join(ROOT, "data", "latest", "social.json")) or {}).get("posts"))
    print(subject)
    print(text)
    if not dry:
        send_mail(subject, text, html)
    return html


if __name__ == "__main__":
    main()
