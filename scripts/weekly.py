"""每週報表：連結巡檢＋網站成效，每週一寄給站長。

環境變數（GitHub Secrets）：
  SMTP_USER / SMTP_PASS / MAIL_TO   和每日報表共用
  GA4_PROPERTY_ID   （選填）GA4 資源編號，純數字，不是 G- 開頭的評估 ID
  GA4_SA_KEY        （選填）Google 服務帳號金鑰的完整 JSON，只需要 GA4「檢視者」權限
沒有設定 GA4 時，報表仍會寄出，只是沒有流量數字。

只讀取彙總數字，不含任何訪客個人資料。repo 是公開的、執行紀錄任何人都看得到，
所以流量數字只放在信裡，不會印到紀錄。
用法：python scripts/weekly.py [--dry-run]   # --dry-run 不寄信
"""
import glob
import json
import os
import sys
from datetime import datetime, time, timedelta, timezone
from html import escape as e

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import linkcheck  # noqa: E402
import report  # noqa: E402
from util import ROOT, TW, config  # noqa: E402

GA_SCOPE = "https://www.googleapis.com/auth/analytics.readonly"


def periods(today):
    """最近一個完整週（週一到週日）與再前一週。"""
    end = today - timedelta(days=today.weekday() + 1)
    start = end - timedelta(days=6)
    return (start, end), (start - timedelta(days=7), start - timedelta(days=1))


# ---------------------------------------------------------------- GA4 ----
def ga_client():
    prop, key = (os.environ.get("GA4_PROPERTY_ID") or "").strip(), os.environ.get("GA4_SA_KEY")
    if not (prop and key):
        return None
    if not prop.isdigit():
        raise ValueError("GA4_PROPERTY_ID 要填純數字的資源編號")
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    s = AuthorizedSession(service_account.Credentials.from_service_account_info(json.loads(key), scopes=[GA_SCOPE]))

    def call(body):
        r = s.post("https://analyticsdata.googleapis.com/v1beta/properties/%s:runReport" % prop, json=body, timeout=30)
        r.raise_for_status()
        return [([d["value"] for d in x.get("dimensionValues", [])], [int(float(m["value"])) for m in x["metricValues"]])
                for x in r.json().get("rows", [])]
    return call


def ga_stats(call, this, last):
    def rng(p):
        return [{"startDate": p[0].isoformat(), "endDate": p[1].isoformat()}]

    def by(p, dim, metric, event=None, limit=10):
        body = {"dateRanges": rng(p), "metrics": [{"name": metric}], "limit": limit,
                "orderBys": [{"metric": {"metricName": metric}, "desc": True}]}
        if dim:
            body["dimensions"] = [{"name": dim}]
        if event:
            body["dimensionFilter"] = {"filter": {"fieldName": "eventName", "stringFilter": {"value": event}}}
        return [(d[0] if d else "", m[0]) for d, m in call(body)]

    def totals(p):
        rows = call({"dateRanges": rng(p), "metrics": [{"name": "activeUsers"}, {"name": "sessions"}, {"name": "screenPageViews"}]})
        u, s, v = rows[0][1] if rows else (0, 0, 0)
        aff = by(p, None, "eventCount", "affiliate_click")
        return {"users": u, "sessions": s, "views": v, "aff": aff[0][1] if aff else 0}
    views = dict(by(this, "pagePath", "screenPageViews", limit=1000))
    return {"this": totals(this), "last": totals(last),
            "pages": sorted(views.items(), key=lambda x: -x[1])[:10], "views": views,
            "aff_pages": by(this, "pagePath", "eventCount", "affiliate_click"),
            "channels": by(this, "sessionDefaultChannelGroup", "sessions", limit=6)}


# ---------------------------------------------------------------- 網站更新 ----
def update_runs(this):
    tok, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (tok and repo):
        return None
    a = datetime.combine(this[0], time(0), TW).astimezone(timezone.utc)
    b = datetime.combine(this[1] + timedelta(days=1), time(0), TW).astimezone(timezone.utc) - timedelta(seconds=1)
    f = "%Y-%m-%dT%H:%M:%SZ"
    runs = []
    for page in range(1, 6):
        j = report._req("https://api.github.com/repos/%s/actions/workflows/update.yml/runs?per_page=100&page=%d&created=%s..%s"
                        % (repo, page, a.strftime(f), b.strftime(f)),
                        headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
        runs += j.get("workflow_runs", [])
        if len(j.get("workflow_runs", [])) < 100:
            break
    done = [r for r in runs if r.get("status") == "completed" and r.get("conclusion") not in ("skipped", "cancelled")]
    bad = [r for r in done if r["conclusion"] != "success"]
    return {"ok": len(done) - len(bad), "fails": [(r["created_at"], r["html_url"]) for r in bad]}


def new_articles(this):
    names = [os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "articles", "*.md"))]
    return sorted(n[:-3] for n in names if this[0].isoformat() <= n[:10] <= this[1].isoformat())


# ---------------------------------------------------------------- 報表 ----
def change(now, old):
    if not old:
        return "上週沒有資料" if now else "沒有變化"
    d = (now - old) * 100.0 / old
    return "%s%.0f%%" % ("▲ " if d > 0 else "▼ " if d < 0 else "", abs(d)) + ("（基數小，僅供參考）" if old < 30 else "")


def advice(links, ga, ga_err):
    out = []
    if links is None:
        out.append("連結巡檢沒有完成，請查看執行紀錄。")
    elif links["problems"]:
        out.append("先處理下方 %d 條有問題的連結。" % len(links["problems"]))
    if ga:
        clicked = {p for p, n in ga["aff_pages"] if n}
        aff_on = {linkcheck.urlsplit(p).path or "/" for x in (links or {}).get("affiliate", []) for p in x["pages"]}
        idle = sorted(((ga["views"].get(p, 0), p) for p in aff_on if p not in clicked), reverse=True)
        idle = [(n, p) for n, p in idle if n >= 50][:3]
        if idle and len(ga["aff_pages"]) < 10:  # 名單完整時才能判定某頁是 0 點擊
            out.append("這些頁面有人看、但沒有人點聯盟連結，可以調整商品或版位：%s。"
                       % "、".join("%s（%d 次瀏覽）" % (p, n) for n, p in idle))
        if ga["this"]["views"] < 0.8 * ga["last"]["views"] and ga["last"]["views"] >= 100:
            out.append("瀏覽次數比前一週少兩成以上，請到 Search Console 看是否有頁面被取消收錄。")
    elif ga_err:
        out.append("GA4 讀取失敗，請確認金鑰與檢視者權限。")
    return out or ["這週沒有需要處理的項目。"]


def _h(t):
    return "<h3 style='margin:20px 0 6px'>%s</h3>" % e(t)


def _links_html(links, base):
    if links is None:
        return "<p style='color:#b42318'>這週的巡檢沒有完成。</p>"

    def short(p):
        return p.replace(base, "") or "/"
    out = ["<p>檢查了 %d 頁、實際測試 %d 條連結：正常 %d 條，有問題 %d 條，無法自動確認 %d 條。</p>"
           % (links["pages"], links["checked"], links["ok"], len(links["problems"]), sum(n for _, _, n in links["unknown"]))]
    for p in links["problems"][:40]:
        out.append("<p style='margin:8px 0;padding:8px 10px;border-left:3px solid %s;background:#fafafa'><b>%s</b><br>%s<br>"
                   "<a href='%s' style='word-break:break-all'>%s</a><br><span style='color:#667085'>出現在：%s</span></p>"
                   % ("#b42318" if p["status"] == "broken" else "#b54708", e(p["text"] or "（沒有文字）"), e(p["why"]), e(p["url"], quote=True), e(p["url"][:120]),
                      e("、".join(short(x) for x in p["pages"][:3]) or "sitemap") + ("…" if len(p["pages"]) > 3 else "")))
    if len(links["problems"]) > 40:
        out.append("<p>另有 %d 條，完整清單請看執行紀錄。</p>" % (len(links["problems"]) - 40))
    # 聯盟連結故意只列名稱、不放可點的網址，避免在信裡誤點
    out.append("<p><b>聯盟追蹤連結 %d 條</b>：只檢查格式，程式不會去點，避免產生假點擊。是否仍有效請到聯盟後台確認。<br>"
               "<span style='color:#667085'>%s</span></p>"
               % (len(links["affiliate"]), e("、".join(x["text"] or linkcheck.urlsplit(x["url"]).netloc for x in links["affiliate"][:15]))))
    if links["unknown"]:
        out.append("<p style='color:#667085;font-size:13px'>無法自動確認（不代表失效）：%s</p>"
                   % e("；".join("%s %d 條，%s" % (h, n, w) for h, w, n in links["unknown"][:12])))
    out.append("<p style='color:#667085;font-size:13px'>本週沒查到的：%d 條留待之後幾週輪流檢查，%d 條是同類搜尋頁、只抽查一條。</p>"
               % (links["rotated"], links["search_skipped"]))
    return "".join(out)


def build(site, this, links, ga, ga_err, gh, arts):
    base = site["base_url"].rstrip("/")
    label = "%s～%s" % (this[0].strftime("%m/%d"), this[1].strftime("%m/%d"))
    n = "未完成" if links is None else "%d 條要處理" % len(links["problems"])
    subject = "【%s】每週報表 %s：連結 %s" % (site["name"], label, n)
    h = [_h("✅ 這週建議"), "<ul>%s</ul>" % "".join("<li>%s</li>" % e(x) for x in advice(links, ga, ga_err)), _h("📈 網站成效")]
    if ga:
        t, o = ga["this"], ga["last"]
        h.append("<table style='border-collapse:collapse'>%s</table>" % "".join(
            "<tr>%s</tr>" % "".join("<td style='padding:4px 14px 4px 0;border-bottom:1px solid #eee'>%s</td>" % e(c) for c in row)
            for row in [("項目", "這週", "前一週", "變化")] + [
                (k, "{:,}".format(t[f]), "{:,}".format(o[f]), change(t[f], o[f]))
                for k, f in (("使用者", "users"), ("工作階段", "sessions"), ("瀏覽次數", "views"), ("聯盟連結點擊", "aff"))]))
        h += [report._table("熱門頁面", ga["pages"], ("頁面", "瀏覽次數")),
              report._table("聯盟點擊來自哪些頁面", ga["aff_pages"], ("頁面", "點擊")),
              report._table("流量來源", ga["channels"], ("來源", "工作階段"))]
    elif ga_err:
        h.append("<p style='color:#b42318'>GA4 讀取失敗（%s）。</p>" % e(ga_err))
    else:
        h.append("<p>還沒連接 GA4，所以沒有流量數字。設定步驟見 repo 的 README「每週報表」。</p>")
    h += [_h("🔗 連結巡檢"), _links_html(links, base), _h("⚙️ 網站運作")]
    if gh:
        h.append("<p>自動更新：%d 次成功、%d 次失敗。%s</p>" % (gh["ok"], len(gh["fails"]), " ".join(
            "<a href='%s'>%s</a>" % (e(u, quote=True), e(t)) for t, u in gh["fails"][:10])))
    else:
        h.append("<p>自動更新紀錄未取得。</p>")
    todo = report.affiliate_status()["todo"]
    h.append("<p>新文章 %d 篇%s</p>" % (len(arts), ("：" + "、".join("<a href='%s/blog/%s.html'>%s</a>" % (base, e(a), e(a)) for a in arts)) if arts else "。"))
    if todo:
        h.append("<p>還沒填推廣連結的商品 %d 個：%s</p>" % (len(todo), e("、".join(todo))))
    html = ("<div style='font-family:-apple-system,\"Noto Sans TC\",\"Microsoft JhengHei\",sans-serif;color:#1d2433;max-width:680px'>"
            "<h2 style='color:#0f766e;margin:0'>%s 每週報表</h2><p style='color:#667085;margin:4px 0'>%s（週一到週日，台灣時間）</p>%s"
            "<p style='color:#667085;font-size:12px;margin-top:24px'>只含彙總數字，不含訪客個人資料。</p></div>"
            % (e(site["name"]), e(label), "".join(h)))
    text = "\n".join(["%s 每週報表 %s" % (site["name"], label), ""] + ["- " + x for x in advice(links, ga, ga_err)]
                     + ["", "完整內容請用支援 HTML 的信箱開啟。"])
    return subject, text, html


def log_links(links):
    print("[links] 頁面 %(pages)d、連結 %(links)d、測試 %(checked)d、正常 %(ok)d、輪流 %(rotated)d、搜尋頁略過 %(search_skipped)d" % links)
    print("[links] 聯盟追蹤連結 %d 條（未連線）" % len(links["affiliate"]))
    for p in links["problems"]:
        print("[links] %s %s %s ← %s" % (p["status"], p["why"], p["url"], " ".join(p["pages"][:3])))
    for h, w, n in links["unknown"]:
        print("[links] unknown %s ×%d %s" % (h, n, w))


def main():
    dry = "--dry-run" in sys.argv
    site, today = config("site.json"), datetime.now(TW).date()
    this, last = periods(today)
    links = ga = ga_err = gh = None
    failed = False
    try:
        links = linkcheck.run(site["base_url"], today.toordinal() // 7)
        log_links(links)
    except Exception as ex:  # noqa: BLE001
        print("[links] 巡檢失敗：", ex)
        failed = True
    try:
        call = ga_client()
        ga = ga_stats(call, this, last) if call else None
        print("[ga4]", "ok（數字只寄到信箱）" if ga else "未設定")
    except Exception as ex:  # noqa: BLE001
        code = getattr(getattr(ex, "response", None), "status_code", None)
        ga_err = "HTTP %s" % code if code else type(ex).__name__
        print("[ga4] 失敗：", ga_err)
    try:
        gh = update_runs(this)
    except Exception as ex:  # noqa: BLE001
        print("[github] 失敗：", ex)
    subject, text, html = build(site, this, links, ga, ga_err, gh, new_articles(this))
    print(subject)
    if not dry and not report.send_mail(subject, text, html):
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
