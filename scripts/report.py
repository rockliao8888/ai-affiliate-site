"""每日流量與網站狀態報表：查 Cloudflare Web Analytics 與 GitHub Actions，寄 email 給站長。

環境變數（GitHub Secrets）：
  CF_API_TOKEN   Cloudflare API Token（權限：Account Analytics Read）
  CF_ACCOUNT_ID  Cloudflare 帳號 ID
  CF_SITE_TAG    （選填）Web Analytics 網站的 site tag；沒填會依網域自動尋找
  SMTP_USER      寄件的 Gmail 地址
  SMTP_PASS      Gmail 應用程式密碼（16 碼）
  MAIL_TO        （選填）收件人，預設同 SMTP_USER
  GITHUB_TOKEN / GITHUB_REPOSITORY  Actions 自動提供

只讀取匯總統計，不含任何訪客個人資料。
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
CF_GQL = "https://api.cloudflare.com/client/v4/graphql"


def _req(url, data=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers=dict({"Content-Type": "application/json"}, **(headers or {})),
                                 method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


# ------------------------------------------------------------ Cloudflare ----
def find_site_tag(token, account, host):
    j = _req("https://api.cloudflare.com/client/v4/accounts/%s/rum/site_info/list?per_page=100" % account,
             headers={"Authorization": "Bearer " + token})
    for s in j.get("result") or []:
        if (s.get("ruleset") or {}).get("zone_name") == host or s.get("host") == host:
            return s.get("site_tag")
    sites = j.get("result") or []
    return sites[0].get("site_tag") if len(sites) == 1 else None


Q = """query($acct: string!, $f: AccountRumPageloadEventsAdaptiveGroupsFilter_InputObject!,
          $w: AccountRumPageloadEventsAdaptiveGroupsFilter_InputObject!) {
  viewer { accounts(filter: {accountTag: $acct}) {
    total: rumPageloadEventsAdaptiveGroups(limit: 1, filter: $f) { count sum { visits } }
    paths: rumPageloadEventsAdaptiveGroups(limit: 10, filter: $f, orderBy: [count_DESC]) { count dimensions { requestPath } }
    refs: rumPageloadEventsAdaptiveGroups(limit: 8, filter: $f, orderBy: [count_DESC]) { count dimensions { refererHost } }
    countries: rumPageloadEventsAdaptiveGroups(limit: 6, filter: $f, orderBy: [count_DESC]) { count dimensions { countryName } }
    devices: rumPageloadEventsAdaptiveGroups(limit: 4, filter: $f, orderBy: [count_DESC]) { count dimensions { deviceType } }
    week: rumPageloadEventsAdaptiveGroups(limit: 8, filter: $w, orderBy: [date_ASC]) { count sum { visits } dimensions { date } }
  } } }"""


def cloudflare_stats(token, account, site_tag, start, end):
    utc = lambda d: d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    f = {"siteTag": site_tag, "datetime_geq": utc(start), "datetime_lt": utc(end)}
    w = dict(f, datetime_geq=utc(end - timedelta(days=7)))
    j = _req(CF_GQL, {"query": Q, "variables": {"acct": account, "f": f, "w": w}},
             headers={"Authorization": "Bearer " + token})
    if j.get("errors"):
        raise RuntimeError("; ".join(x.get("message", "") for x in j["errors"]))
    a = j["data"]["viewer"]["accounts"][0]
    tot = (a.get("total") or [{}])[0] if a.get("total") else {}

    def rows(key, dim):
        return [((x["dimensions"].get(dim) or "（直接進入）"), x["count"]) for x in a.get(key) or []]
    return {
        "pageviews": tot.get("count", 0), "visits": (tot.get("sum") or {}).get("visits", 0),
        "paths": rows("paths", "requestPath"), "refs": rows("refs", "refererHost"),
        "countries": rows("countries", "countryName"), "devices": rows("devices", "deviceType"),
        "week": [(x["dimensions"]["date"], x["count"], (x.get("sum") or {}).get("visits", 0)) for x in a.get("week") or []],
    }


# ---------------------------------------------------------------- GitHub ----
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
    log = load_json(os.path.join(ROOT, "data", "latest", "deals_log.json")) or {}
    act = [x for x in ds if (not x.get("start") or x["start"] <= today) and (not x.get("end") or x["end"] >= today)]
    return {"active": len(act), "soon": [x["title"] for x in act if x.get("end") and x["end"] < soon],
            "expired": [x["title"] for x in ds if x.get("end") == day],
            "removed": log.get("removed", []) if log.get("date") == today else [],
            "auto": sum(1 for x in act if x.get("auto")), "searched": log.get("searched") if log.get("date") == today else None}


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


def build_report(site, day_label, cf, cf_err, gh, content, aff, deals=None):
    base = site["base_url"].rstrip("/")
    text, html = [], []
    if cf:
        prev = cf["week"][-2][1] if len(cf["week"]) >= 2 else None
        diff = (" （前一天 %s）" % "{:,}".format(prev)) if prev is not None else ""
        text += ["瀏覽次數：%s%s" % ("{:,}".format(cf["pageviews"]), diff), "造訪次數：%s" % "{:,}".format(cf["visits"]), "",
                 "熱門頁面："] + ["  %s  %s" % (k, v) for k, v in cf["paths"]]
        html.append("<p style='font-size:16px'>瀏覽次數 <b style='font-size:26px'>%s</b>%s　造訪次數 <b style='font-size:26px'>%s</b></p>"
                    % ("{:,}".format(cf["pageviews"]), e(diff), "{:,}".format(cf["visits"])))
        html.append(_table("🔥 熱門頁面", [(base + k if k.startswith("/") else k, v) for k, v in cf["paths"]], ("頁面", "瀏覽")))
        html.append(_table("🔗 流量來源", cf["refs"], ("來源網站", "瀏覽")))
        html.append(_table("🌏 國家／地區", cf["countries"], ("國家", "瀏覽")))
        html.append(_table("📱 裝置", cf["devices"], ("裝置", "瀏覽")))
        html.append(_table("📈 近 7 天（UTC 日期）", [("%s　造訪 %s" % (d, "{:,}".format(v)), c) for d, c, v in cf["week"]], ("日期", "瀏覽")))
    else:
        msg = "流量統計尚未設定（需要 Cloudflare Web Analytics 與 CF_API_TOKEN、CF_ACCOUNT_ID）。" if not cf_err else "流量統計讀取失敗：%s" % cf_err
        text.append(msg)
        html.append("<p style='color:#b42318'>%s</p>" % e(msg))
    if gh:
        line = "自動更新：%d 次成功、%d 次失敗" % (gh["ok"], len(gh["fails"]))
        text += ["", line] + ["  失敗：%s %s" % f for f in gh["fails"]]
        html.append("<h3 style='margin:18px 0 6px'>⚙️ 網站自動更新</h3><p>%s</p>%s" % (e(line), "".join(
            "<p>❌ <a href='%s'>%s 的執行紀錄</a></p>" % (e(u), e(t)) for t, u in gh["fails"])))
    text += ["", "文章：共 %d 篇，昨天新增 %d 篇" % (content["posts"], content["new"]),
             "推薦商品：共 %d 個，還沒換成真實推廣連結 %d 個" % (aff["total"], len(aff["todo"]))]
    html.append("<h3 style='margin:18px 0 6px'>📝 內容與推薦商品</h3><p>文章共 %d 篇，昨天新增 %d 篇。<br>推薦商品共 %d 個，還沒換成真實推廣連結：%d 個%s</p>"
                % (content["posts"], content["new"], aff["total"], len(aff["todo"]),
                   ("（%s）" % e("、".join(aff["todo"][:6]) + ("…" if len(aff["todo"]) > 6 else ""))) if aff["todo"] else ""))
    if deals is not None:
        line = "優惠活動：進行中 %d 個（自動搜尋 %d 個），3 天內結束 %d 個" % (deals["active"], deals["auto"], len(deals["soon"]))
        if deals["searched"] is False:
            line += "；今天沒有執行自動搜尋（未設定 ANTHROPIC_API_KEY 或搜尋失敗）"
        text += [line]
        html.append("<h3 style='margin:18px 0 6px'>🎁 優惠活動</h3><p>%s%s%s</p>" % (e(line),
                    ("<br>即將結束：%s" % e("、".join(deals["soon"]))) if deals["soon"] else "",
                    ("<br>今天自動移除：%s" % e("、".join(deals["removed"]))) if deals["removed"] else ""))
    footer = ("<p style='color:#667085;font-size:12px;margin-top:24px'>統計期間：%s（台灣時間 00:00–24:00）。數據來自 Cloudflare Web Analytics，"
              "只含匯總數字，不含任何訪客個人資料。<br><a href='https://dash.cloudflare.com/?to=/:account/web-analytics'>到 Cloudflare 後台看完整統計</a>"
              "｜<a href='%s'>打開網站</a></p>" % (e(day_label), e(base)))
    subject = "【%s】%s 流量日報：%s" % (site["name"], day_label,
                                     "瀏覽 {:,} 次、造訪 {:,} 次".format(cf["pageviews"], cf["visits"]) if cf else "流量統計未取得")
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
    start, end = today - timedelta(days=1), today
    day_label = start.strftime("%Y-%m-%d")
    cf, cf_err = None, None
    tok, acct = os.environ.get("CF_API_TOKEN"), os.environ.get("CF_ACCOUNT_ID")
    if tok and acct:
        try:
            host = site.get("custom_domain") or site["base_url"].split("//")[-1].split("/")[0]
            tag = os.environ.get("CF_SITE_TAG") or find_site_tag(tok, acct, host)
            if not tag:
                raise RuntimeError("找不到 %s 的 Web Analytics 網站，請設定 CF_SITE_TAG" % host)
            cf = cloudflare_stats(tok, acct, tag, start, end)
        except Exception as ex:  # noqa: BLE001
            cf_err = str(ex)[:300]
            print("[report] Cloudflare 失敗：", cf_err)
    try:
        gh = github_runs(start)
    except Exception as ex:  # noqa: BLE001
        print("[report] GitHub 失敗：", ex)
        gh = None
    subject, text, html = build_report(site, day_label, cf, cf_err, gh, content_stats(day_label), affiliate_status(), deals_status(day_label))
    print(subject)
    print(text)
    if not dry:
        send_mail(subject, text, html)
    return html


if __name__ == "__main__":
    main()
