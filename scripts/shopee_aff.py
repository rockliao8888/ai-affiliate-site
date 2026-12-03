"""蝦皮聯盟行銷 Open API：依 config/shopee_feed.json 的關鍵字，每天自動抓聯盟商品（名稱、圖片、價格、推廣連結）。

- 使用蝦皮官方 Affiliate Open API（GraphQL，https://open-api.affiliate.shopee.tw/graphql），不爬網頁。
- 需要 GitHub Secrets：SHOPEE_AFF_APP_ID、SHOPEE_AFF_SECRET（蝦皮聯盟後台 → Open API 取得）。沒設定就跳過。
- 結果存 data/latest/shopee_products.json；抓不到時沿用上次結果，不會讓網站變空。
- 商品圖片與推廣連結由蝦皮提供給推廣者使用；不收集任何讀者資料。
"""
import hashlib
import json
import os
import time
import urllib.request

from util import CONFIG_DIR, DATA_DIR, load_json, save_json

ENDPOINT = "https://open-api.affiliate.shopee.tw/graphql"
CACHE = os.path.join(DATA_DIR, "latest", "shopee_products.json")
FIELDS = "itemId productName imageUrl priceMin priceMax offerLink commissionRate sales ratingStar shopName"


def _call(app_id, secret, query, variables=None):
    payload = json.dumps({"query": query, "variables": variables or {}}, separators=(",", ":"), ensure_ascii=False)
    ts = str(int(time.time()))
    sig = hashlib.sha256((app_id + ts + payload + secret).encode("utf-8")).hexdigest()
    req = urllib.request.Request(ENDPOINT, data=payload.encode("utf-8"), headers={
        "Content-Type": "application/json",
        "Authorization": "SHA256 Credential=%s, Timestamp=%s, Signature=%s" % (app_id, ts, sig)})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.loads(r.read().decode("utf-8"))
    if out.get("errors"):
        raise RuntimeError(out["errors"][0].get("message") or out["errors"])
    return out["data"]


def search(app_id, secret, keyword, limit=6, sort=2):
    """sort：1 相關度、2 銷量、5 佣金率（蝦皮 API 的 sortType）。"""
    q = ("query($k:String,$s:Int,$l:Int){productOfferV2(keyword:$k,sortType:$s,page:1,limit:$l)"
         "{nodes{%s}}}" % FIELDS)
    return (_call(app_id, secret, q, {"k": keyword, "s": sort, "l": limit}).get("productOfferV2") or {}).get("nodes") or []


def _price(n):
    lo, hi = n.get("priceMin"), n.get("priceMax")
    try:
        lo, hi = float(lo), float(hi or lo)
    except (TypeError, ValueError):
        return ""
    s = "NT$%s" % "{:,.0f}".format(lo) if lo == hi else "NT$%s～%s" % ("{:,.0f}".format(lo), "{:,.0f}".format(hi))
    return s + "（以蝦皮頁面為準）"


def fetch():
    """回傳商品清單（與 affiliates.json 相同格式）；沒有金鑰或全部失敗時回傳上次結果。"""
    app_id, secret = os.environ.get("SHOPEE_AFF_APP_ID"), os.environ.get("SHOPEE_AFF_SECRET")
    old = (load_json(CACHE) or {}).get("products", [])
    if not (app_id and secret):
        return old
    feed = load_json(os.path.join(CONFIG_DIR, "shopee_feed.json")) or {}
    out, seen = [], set()
    for g in feed.get("groups", []):
        try:
            nodes = search(app_id, secret, g["keyword"], g.get("limit", 6), g.get("sort", 2))
        except Exception as ex:  # noqa: BLE001
            print("[shopee] %s 失敗：%s" % (g.get("keyword"), ex))
            continue
        for n in nodes:
            url = (n.get("offerLink") or "").strip()
            if not url.startswith("https://") or n.get("itemId") in seen or not n.get("productName"):
                continue
            seen.add(n.get("itemId"))
            img = (n.get("imageUrl") or "").strip()
            out.append({
                "id": "shopee-api-%s" % n.get("itemId"), "name": n["productName"][:60],
                "desc": "%s%s蝦皮聯盟推薦商品，價格與庫存以蝦皮頁面為準。" % (
                    ("%s・" % n["shopName"]) if n.get("shopName") else "",
                    ("已售 %s・" % n["sales"]) if n.get("sales") else ""),
                "url": url, "img": img if img.startswith("https://") else "", "price": _price(n),
                "tags": g.get("tags", []), "pages": g.get("pages", ["home"]), "cta": "到蝦皮看看", "auto": True,
                "group": g.get("title") or g["keyword"]})
        print("[shopee] %s：%d 個" % (g["keyword"], len(nodes)))
    if not out:
        return old
    save_json(CACHE, {"updated": time.strftime("%Y-%m-%d %H:%M"), "products": out})
    return out
