import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import calendar_auto as C
items=json.load(open(os.path.join(os.path.dirname(__file__),"..","config","sales_calendar.json"),encoding="utf-8"))["items"]
for x in items:
    if x.get("verify_url"):
        try:
            t=C.fetch_text(x["verify_url"])
            print("[link]", x["title"], "fetched" if t else "skipped(robots/blocked)", len(t or ""), "->", C.verify(x, 2026) if t else None)
            if t:
                i=t.find(x["keyword"]); print("[link]   ctx:", t[max(0,i-60):i+160] if i>=0 else "keyword not found")
        except Exception as ex: print("[link] ERR", x["title"], ex)
