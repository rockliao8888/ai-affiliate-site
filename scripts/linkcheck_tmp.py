import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
import fetchers as F
from util import http_json
r = http_json("https://www.tpex.org.tw/openapi/v1/tpex_exright_prepost")
print("[link] tpex prepost", len(r), r[:2])
e = F.fetch_etf()
print("[link] etf", e["date"], e["universe"])
for k in ("top_premium", "top_discount", "top_value"):
    for x in e[k][:6]:
        print("[link]", k, x["code"], x["name"], x["market"], x["close"], x["nav"], x["premium"], x["value_m"], x["div_last"], x["div_date"], x["yield_12m"], x["accounts"])
print("[link] divs", json.dumps(json.load(open(F.ETF_DIV)), ensure_ascii=False)[:600])
