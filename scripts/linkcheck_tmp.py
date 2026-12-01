import json, urllib.request, urllib.parse
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 yours-news-linkcheck"}), timeout=30)
    return r.status, r.read()
st, b = get("https://itunes.apple.com/tw/rss/topmovies/limit=25/json")
feed = json.loads(b)["feed"]
print("[link] feed updated", feed.get("updated", {}).get("label"))
ids = [e["id"]["attributes"]["im:id"] for e in feed["entry"]]
names = {e["id"]["attributes"]["im:id"]: e["im:name"]["label"] for e in feed["entry"]}
st, b = get("https://itunes.apple.com/lookup?country=tw&id=" + ",".join(ids))
res = {str(r.get("trackId")): r for r in json.loads(b)["results"]}
print("[link] lookup found %d / %d" % (len(res), len(ids)))
for i in ids:
    r = res.get(i)
    print("[link]", i, names[i], "->", (r.get("trackViewUrl"), r.get("releaseDate"), r.get("trackPrice"), r.get("trackRentalPrice")) if r else "NOT IN TW STORE")
# also try new-style RSS generator for movies
for u in ["https://rss.applemarketingtools.com/api/v2/tw/movies/top-movies/25/movies.json",
          "https://itunes.apple.com/tw/rss/topmovies/limit=5/genre=4401/json"]:
    try:
        st, b = get(u); print("[link] alt", u, st, b[:200])
    except Exception as ex:
        print("[link] alt", u, "ERR", ex)
